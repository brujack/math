"""Save a result file so that a run which fails or is stopped never costs a good one.

The result is written to a working file in the same folder (primes_1e9.tmp.txt for
primes_1e9.txt), which gets the final name only when it is complete (ADR-0068).
src/save.rs of the Rust programs follows the same rules, so runs of both can share a
folder. Every project that saves a result has this same file: edit
scripts/crate_templates/python/save_file.py and run scripts/render_crate_files.py --write.
"""

import contextlib
import fcntl
import os
import stat
from collections.abc import Iterator
from typing import TextIO

# How many working names are tried. Without a limit, a fault in the search would fill the
# disk with empty files.
WORKING_NAMES = 99


class CannotWrite(OSError):
    """The result was not saved; the text names the file and the reason."""


@contextlib.contextmanager
def whole_file(path: str, buffering: int = -1) -> Iterator[TextIO]:
    """Open the file for a result; it gets the name path when the body has ended.

    When the body raises, Ctrl-C included, the working file is removed, and a file that
    had the name keeps its content. An OSError of the body becomes CannotWrite, so the
    body should do nothing but calculate and write.
    """
    try:
        file, working = _open_output(path, buffering)
    except OSError as error:
        raise _cannot_write(path, error) from error
    try:
        yield file
        file.flush()
    except BaseException as error:
        _discard(file, working)
        if isinstance(error, OSError):
            raise _cannot_write(path, error) from error
        raise
    try:
        # Renamed before it is closed: closing gives up the lock, and another run could
        # then take the name.
        try:
            if working is not None:
                _rename(file, working, path)
        finally:
            file.close()
    except OSError as error:
        raise _cannot_write(path, error) from error


def _cannot_write(path: str, error: OSError) -> CannotWrite:
    # strerror, not the whole error: after an open it names the file again.
    reason = error.strerror or error
    return CannotWrite(f"cannot write {os.path.basename(path)}: {reason}")


def _open_output(path: str, buffering: int) -> tuple[TextIO, str | None]:
    """Return the open file and its working name, None when it is the final file."""
    try:
        mode = os.lstat(path).st_mode
    except OSError:
        mode = None
    if mode is not None:
        if not stat.S_ISREG(mode):
            # A rename would replace a link or a device, not write to it.
            return open(path, "w", buffering=buffering), None
        # A rename would also replace a file that the user may not write to.
        os.close(os.open(path, os.O_WRONLY))
    for number in range(1, WORKING_NAMES + 1):
        working = _working_path(path, number)
        fd = _take(working)
        if fd is not None:
            return open(fd, "w", buffering=buffering), working
    last = os.path.basename(_working_path(path, WORKING_NAMES))
    raise OSError(f"no free working file up to {last}; delete the old ones")


def _working_path(path: str, number: int) -> str:
    """primes_1e9.tmp.txt, then primes_1e9.tmp.2.txt and so on."""
    stem, extension = os.path.splitext(path)
    return (
        f"{stem}.tmp{extension}" if number == 1 else f"{stem}.tmp.{number}{extension}"
    )


def _take(working: str) -> int | None:
    """Return the empty, locked file, or None when this run must not use that name."""
    created = True
    try:
        fd = os.open(working, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    except FileExistsError:
        created = False
        fd = _left_over(working)
        if fd is None:
            return None
    # Another run can rename or remove the file before the lock is ours, so look again.
    if not _lock(fd, created) or not _leads_to(working, fd):
        os.close(fd)
        return None
    os.ftruncate(fd, 0)
    return fd


def _left_over(working: str) -> int | None:
    """Open the file that a stopped run left, with its content.

    None when something else has that name: a link, a folder, a pipe, a file with a
    second name or one that may not be written to.
    """
    try:
        found = os.lstat(working)
        if not stat.S_ISREG(found.st_mode) or found.st_nlink != 1:
            return None
        return os.open(working, os.O_WRONLY)
    except OSError:
        return None


def _lock(fd: int, created: bool) -> bool:
    """Ask for the lock; the answer is whether this run may use the file.

    Some network folders have no locks. There only a file that this run created is known
    to be free.
    """
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    except OSError:
        return created
    return True


def _leads_to(path: str, fd: int) -> bool:
    """Whether the name path, itself and not what it links to, is still the open file."""
    try:
        return os.path.samestat(os.lstat(path), os.fstat(fd))
    except OSError:
        return False


def _rename(file: TextIO, working: str, path: str) -> None:
    name = os.path.basename(working)
    gone = f"{name} was removed or replaced during the run"
    if not _leads_to(working, file.fileno()):
        raise OSError(gone)
    try:
        os.replace(working, path)
    except FileNotFoundError as error:
        raise OSError(gone) from error
    except OSError as error:
        raise OSError(
            f"{error.strerror}; the complete result is in {name}, "
            "rename it before the next run"
        ) from error


def _discard(file: TextIO, working: str | None) -> None:
    """Remove the working file, unless the name is another run's by now, and close it."""
    with contextlib.suppress(OSError):
        if working is not None and _leads_to(working, file.fileno()):
            os.remove(working)
    # Closing writes what is left in the buffer, which can fail again.
    with contextlib.suppress(OSError):
        file.close()
