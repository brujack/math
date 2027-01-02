"""Run the shared CLI contract matrix against one program.

Usage: cli_contract.py <module.py>
       cli_contract.py --rust <crate-dir>

A Python module must define SMOKE_SIZE (int) and LARGE_RUN_THRESHOLD (int or
None), or, for a closed-form program with no size, CONTRACT_ARGS (non-empty list
of str) and CONTRACT_EXPECT (non-empty str) instead. Declaring both kinds,
neither, or half of one is a usage error. The module is imported with its own
folder first on the module search path, so it can import a file beside it.

With --rust the same constants are read from <crate-dir>/src/lib.rs, each one
unindented line with nothing after the semicolon (the threshold may be None):

    pub const SMOKE_SIZE: u64 = 1_000;
    pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(5_000);
    pub const CONTRACT_ARGS: &[&str] = &["-a", "3"];
    pub const CONTRACT_EXPECT: &str = "6.0000";

Then `cargo build` runs in the crate, and the cases run the executable it
reports for the bin target named after <crate-dir> without -rs. Constants inside
a comment or a string literal do not count.

A program with a size gets case 7 (failed write) after the others when it saves
through the shared code: save_file.py beside the module, src/save.rs in a crate.
The file that case 1 saved is put back with known text, and the smoke size runs
with a file size limit of 1 byte. The program must exit 1 with
`cannot write <name>` on stderr, keep the known text and leave no other file.

Each case runs the program as a subprocess in a fresh temporary directory with
an open, never-closed stdin pipe, so a program that reads stdin blocks and fails
on the timeout instead of reading end of input as "no". Cases 8 to 11 run the
program with no arguments and another standard input:

8. closed: file number 0 is not open. Exit 2.
9. a terminal where the end of the input is typed (a size only): a prompt on
   stdout, then exit 1 with `no input; pass` on stderr.
10. a terminal where bytes that are no text are typed (a size only): exit 1. The
    input is decoded as strict UTF-8.
11. as 10, but the end of the input cuts a character off (a size only): exit 1. A
    program that asks again here never gets an answer.

None of the four may show a crash on stderr, and 9 to 11 write no file.

Exit 0: every case passes; one line goes to stdout.
Exit 1: at least one case fails; each failure is printed, naming its case.
Exit 2: usage error (wrong arguments, a missing file or directory, constants
        that cannot be read, a failing cargo build, no executable reported or a
        program that cannot be started).
"""

import concurrent.futures
import contextlib
import dataclasses
import importlib.util
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile
import termios
import types
from collections.abc import Callable, Iterator

# Module-level so tests can lower them; a silent stdin reader fails only by timeout.
CASE_TIMEOUT: float = 60
REFUSAL_TIMEOUT: float = 5

# The contract forbids a "?" anywhere on stdout, not only in a trailing prompt:
# a stub that asks a question is indistinguishable from one that reads an answer.
_PROMPT_MARKERS = ("?", "(y/n)")

# Module-level so tests can substitute a fake cargo and a short build timeout.
CARGO = "cargo"
# A cold build compiles GMP from source, which takes minutes.
BUILD_TIMEOUT: float = 1200
# Enough of a failed build to include the diagnostic, not the whole compile log.
_STDERR_TAIL_LINES = 30

# Seconds to wait for the pipes to drain after the process group is killed.
_DRAIN_TIMEOUT = 5

# The shared code that a Python program saves its result with, save_file.py.
_SAVE_MODULE = "save_file"


class ContractConfigError(Exception):
    """The program under test cannot be loaded or lacks the contract constants."""


@dataclasses.dataclass
class CaseResult:
    returncode: int | None
    stdout: str
    stderr: str
    files: dict[str, str]
    timed_out: bool


def import_program(path: pathlib.Path) -> types.ModuleType:
    """Import the module at path, which can import a file beside it.

    Afterwards the search path is as before and save_file is forgotten: every
    project has a file of that name, and each program must get its own.
    """
    spec = importlib.util.spec_from_file_location("cli_contract_target", path)
    if spec is None or spec.loader is None:
        raise ContractConfigError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    search_path = list(sys.path)
    sys.path.insert(0, str(path.resolve().parent))
    sys.modules.pop(_SAVE_MODULE, None)
    try:
        spec.loader.exec_module(module)
    except Exception as error:
        raise ContractConfigError(
            f"{path.name}: importing to read SMOKE_SIZE/LARGE_RUN_THRESHOLD "
            f"failed: {error!r}"
        ) from error
    finally:
        sys.path[:] = search_path
        sys.modules.pop(_SAVE_MODULE, None)
    return module


def _size_constants(
    path: pathlib.Path, module: types.ModuleType
) -> tuple[int, int | None]:
    smoke = getattr(module, "SMOKE_SIZE", None)
    if not isinstance(smoke, int) or isinstance(smoke, bool):
        raise ContractConfigError(f"{path.name}: SMOKE_SIZE must be an int")
    if not hasattr(module, "LARGE_RUN_THRESHOLD"):
        raise ContractConfigError(f"{path.name}: LARGE_RUN_THRESHOLD is not defined")
    threshold = module.LARGE_RUN_THRESHOLD
    if threshold is not None and (
        not isinstance(threshold, int) or isinstance(threshold, bool)
    ):
        raise ContractConfigError(
            f"{path.name}: LARGE_RUN_THRESHOLD must be an int or None"
        )
    return smoke, threshold


def load_constants(path: pathlib.Path) -> tuple[int, int | None]:
    """Import the program and return (SMOKE_SIZE, LARGE_RUN_THRESHOLD)."""
    return _size_constants(path, import_program(path))


@dataclasses.dataclass(frozen=True)
class SizeContract:
    smoke: int
    threshold: int | None


@dataclasses.dataclass(frozen=True)
class ClosedFormContract:
    args: list[str]
    expect: str


def load_contract(path: pathlib.Path) -> SizeContract | ClosedFormContract:
    """Import the program and return whichever contract kind it declares."""
    module = import_program(path)
    size_declared = any(
        hasattr(module, name) for name in ("SMOKE_SIZE", "LARGE_RUN_THRESHOLD")
    )
    closed_declared = any(
        hasattr(module, name) for name in ("CONTRACT_ARGS", "CONTRACT_EXPECT")
    )
    if size_declared and closed_declared:
        raise _both_kinds_error(path.name)
    if closed_declared:
        return _closed_form_contract(path, module)
    smoke, threshold = _size_constants(path, module)
    return SizeContract(smoke, threshold)


def _both_kinds_error(source: str) -> ContractConfigError:
    return ContractConfigError(
        f"{source}: declares both the size kind (SMOKE_SIZE/"
        "LARGE_RUN_THRESHOLD) and the closed-form kind "
        "(CONTRACT_ARGS/CONTRACT_EXPECT); declare one"
    )


def _half_pair_error(source: str) -> ContractConfigError:
    return ContractConfigError(
        f"{source}: CONTRACT_ARGS and CONTRACT_EXPECT must be declared together"
    )


def _closed_form_contract(
    path: pathlib.Path, module: types.ModuleType
) -> ClosedFormContract:
    if not (hasattr(module, "CONTRACT_ARGS") and hasattr(module, "CONTRACT_EXPECT")):
        raise _half_pair_error(path.name)
    return _checked_closed_form(path.name, module.CONTRACT_ARGS, module.CONTRACT_EXPECT)


def _checked_closed_form(
    source: str, args: object, expect: object
) -> ClosedFormContract:
    if (
        not isinstance(args, list)
        or not args
        or not all(isinstance(item, str) for item in args)
    ):
        raise ContractConfigError(
            f"{source}: CONTRACT_ARGS must be a non-empty list of str"
        )
    if not isinstance(expect, str) or not expect:
        raise ContractConfigError(f"{source}: CONTRACT_EXPECT must be a non-empty str")
    return ClosedFormContract(list(args), expect)


# One whole line per constant. A #[cfg(test)] module cannot match: rustfmt
# indents its items, and every pattern is anchored at column 0.
_RUST_PATTERNS = {
    "SMOKE_SIZE": r"^pub const SMOKE_SIZE: u64 = ([0-9_]+);$",
    "LARGE_RUN_THRESHOLD": (
        r"^pub const LARGE_RUN_THRESHOLD: Option<u64> = (None|Some\(([0-9_]+)\));$"
    ),
    "CONTRACT_ARGS": r"^pub const CONTRACT_ARGS: &\[&str\] = &(\[.*\]);$",
    "CONTRACT_EXPECT": r'^pub const CONTRACT_EXPECT: &str = (".*");$',
}


def _unreadable(lib_rs: pathlib.Path, name: str) -> ContractConfigError:
    return ContractConfigError(
        f"{lib_rs}: {name} cannot be read; it must be one line matching "
        f"{_RUST_PATTERNS[name]}"
    )


# Everything whose text is not code. One left-to-right scan, so whichever opens
# first wins: a "//" inside a string is text, and so is a quote inside a comment.
# A lifetime ('a) matches nothing, because no quote closes it one character on.
_RUST_NOT_CODE = re.compile(
    r"//[^\n]*"
    r"|/\*"
    r'|(?<!\w)[bc]?r(#*)".*?"\1'
    r'|"(?:\\.|[^"\\])*"'
    r"|'(?:\\.[^'\n]*|[^\\'\n])'",
    re.DOTALL,
)


def _block_comment_end(source: str, start: int) -> int:
    """Return where the comment opened just before start closes; Rust nests them."""
    depth = 1
    for edge in re.compile(r"/\*|\*/").finditer(source, start):
        depth += 1 if edge.group() == "/*" else -1
        if depth == 0:
            return edge.end()
    return len(source)


def _not_code_spans(source: str) -> Iterator[tuple[int, int]]:
    position = 0
    while token := _RUST_NOT_CODE.search(source, position):
        position = token.end()
        if token.group() == "/*":
            position = _block_comment_end(source, position)
        yield token.start(), position


def _rust_declarations(source: str) -> list[tuple[str, int]]:
    """Return (name, offset) of each unindented `pub const` that is really code."""
    spans = list(_not_code_spans(source))
    return [
        (found.group(1), found.start())
        for found in re.finditer(r"^pub const (\w+):", source, re.MULTILINE)
        if not any(start < found.start() < end for start, end in spans)
    ]


def _rust_match(lib_rs: pathlib.Path, source: str, name: str) -> re.Match[str]:
    # Declarations are counted apart from the value pattern, so that a wrapped or
    # oddly written constant reports as unreadable rather than as missing.
    offsets = [at for found, at in _rust_declarations(source) if found == name]
    if not offsets:
        raise ContractConfigError(f"{lib_rs}: {name} is not declared")
    if len(offsets) > 1:
        raise ContractConfigError(f"{lib_rs}: {name} is declared {len(offsets)} times")
    pattern = re.compile(_RUST_PATTERNS[name], re.MULTILINE)
    match = pattern.match(source, offsets[0])
    if match is None:
        raise _unreadable(lib_rs, name)
    return match


def _rust_int(lib_rs: pathlib.Path, name: str, literal: str) -> int:
    digits = literal.replace("_", "")
    if not digits:
        raise _unreadable(lib_rs, name)
    return int(digits)


def _rust_json(lib_rs: pathlib.Path, source: str, name: str) -> object:
    literal = _rust_match(lib_rs, source, name).group(1)
    try:
        return json.loads(literal)
    except json.JSONDecodeError as error:
        raise _unreadable(lib_rs, name) from error


def load_rust_contract(lib_rs: pathlib.Path) -> SizeContract | ClosedFormContract:
    """Read lib.rs as text and return whichever contract kind it declares."""
    try:
        source = lib_rs.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ContractConfigError(f"{lib_rs}: cannot be read: {error}") from error
    declared = {name for name, _ in _rust_declarations(source)}
    closed = declared & {"CONTRACT_ARGS", "CONTRACT_EXPECT"}
    if closed and declared & {"SMOKE_SIZE", "LARGE_RUN_THRESHOLD"}:
        raise _both_kinds_error(str(lib_rs))
    if closed:
        if len(closed) == 1:
            raise _half_pair_error(str(lib_rs))
        return _checked_closed_form(
            str(lib_rs),
            _rust_json(lib_rs, source, "CONTRACT_ARGS"),
            _rust_json(lib_rs, source, "CONTRACT_EXPECT"),
        )
    smoke = _rust_match(lib_rs, source, "SMOKE_SIZE").group(1)
    threshold = _rust_match(lib_rs, source, "LARGE_RUN_THRESHOLD").group(2)
    return SizeContract(
        _rust_int(lib_rs, "SMOKE_SIZE", smoke),
        None
        if threshold is None
        else _rust_int(lib_rs, "LARGE_RUN_THRESHOLD", threshold),
    )


def _binary_name(crate_dir: pathlib.Path) -> str:
    # Resolved first: the crate dir may be ".", which has no name of its own.
    return crate_dir.resolve().name.removesuffix("-rs")


def _bin_executable(line: str, name: str) -> str | None:
    """The executable this line of cargo's JSON reports for the bin target name."""
    try:
        message = json.loads(line)
        target = message["target"]
        if message["reason"] == "compiler-artifact" and "bin" in target["kind"]:
            return message["executable"] if target["name"] == name else None
    except (json.JSONDecodeError, KeyError, TypeError):
        # Not an artifact message: other reasons carry other fields, and a
        # build script or proc macro may print plain text.
        return None
    return None


def build_rust_binary(crate_dir: pathlib.Path) -> pathlib.Path:
    """Build the crate and return the binary cargo says it built.

    No path under target/ is guessed: a configured build target moves the output
    and leaves a stale binary where the default one was.
    """
    failed = f"{crate_dir.resolve()}: cargo build"
    try:
        done = subprocess.run(
            # render-diagnostics puts compiler errors on stderr, not in the JSON.
            [CARGO, "build", "--message-format=json-render-diagnostics"],
            cwd=crate_dir,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=BUILD_TIMEOUT,
            check=True,
        )
    except subprocess.CalledProcessError as error:
        tail = "\n".join(error.stderr.splitlines()[-_STDERR_TAIL_LINES:])
        raise ContractConfigError(f"{failed} failed:\n{tail}") from error
    except subprocess.TimeoutExpired as error:
        raise ContractConfigError(f"{failed} timed out: {error}") from error
    except OSError as error:
        raise ContractConfigError(f"{failed} could not run: {error}") from error
    name = _binary_name(crate_dir)
    for line in done.stdout.splitlines():
        executable = _bin_executable(line, name)
        if executable is not None:
            return pathlib.Path(executable)
    raise ContractConfigError(f"{failed} reported no executable for bin {name}")


def _read_files(directory: pathlib.Path) -> dict[str, str]:
    return {
        str(item.relative_to(directory)): item.read_text(errors="replace")
        for item in sorted(directory.rglob("*"))
        if item.is_file()
    }


def _kill_group(proc: subprocess.Popen[str]) -> None:
    """SIGKILL the child's whole process group (it leads its own session)."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else value.decode(errors="replace")


def python_argv(path: pathlib.Path) -> list[str]:
    """The argv prefix that runs a Python module from any working directory."""
    return [sys.executable, str(path.resolve())]


@dataclasses.dataclass(frozen=True)
class Terminal:
    """Standard input that is a terminal where typed is typed."""

    typed: bytes


@contextlib.contextmanager
def _pipe_input(data: bytes) -> Iterator[int]:
    """The read end of a pipe that holds data and stays open."""
    read_end, write_end = os.pipe()
    try:
        # The write end stays open until the process is done: closing it would
        # hand a stdin reader end of input, which is the defect being detected.
        os.write(write_end, data)
        yield read_end
    finally:
        os.close(read_end)
        os.close(write_end)


@contextlib.contextmanager
def _terminal_input(typed: bytes) -> Iterator[int]:
    """The slave side of a pty at which typed is typed."""
    master, slave = os.openpty()
    try:
        # Without echo the terminal queues no output. Nothing reads the master, and
        # macOS lets the last close of a terminal wait until its output is read.
        attributes = termios.tcgetattr(slave)
        attributes[3] &= ~termios.ECHO
        termios.tcsetattr(slave, termios.TCSANOW, attributes)
        os.write(master, typed)
        yield slave
    finally:
        # The master stays open until the program has ended: closing it earlier
        # would hang the terminal up, and every later read would see the end.
        os.close(master)
        os.close(slave)


def _standard_input(
    stdin_text: str | Terminal,
) -> contextlib.AbstractContextManager[int]:
    if isinstance(stdin_text, Terminal):
        return _terminal_input(stdin_text.typed)
    return _pipe_input(stdin_text.encode())


def _start(argv: list[str], stdin: int, cwd: str) -> subprocess.Popen[str]:
    # Own session: workers the program spawns inherit its pipes, so a timeout must
    # kill the group or the drain in _finish waits forever.
    return subprocess.Popen(
        argv,
        stdin=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=cwd,
        text=True,
        errors="replace",
        start_new_session=True,
    )


def _finish(proc: subprocess.Popen[str], limit: float) -> tuple[str, str, bool]:
    """Wait at most limit seconds; return stdout, stderr and whether it timed out."""
    # start_new_session means Ctrl-C does not reach the children, and in
    # _run_contract only the main thread sees KeyboardInterrupt, so a
    # shutdown can take up to CASE_TIMEOUT before the children die.
    try:
        try:
            stdout, stderr = proc.communicate(timeout=limit)
            # Reap stragglers of a passing run (workers, trackers).
            _kill_group(proc)
            return stdout, stderr, False
        except subprocess.TimeoutExpired:
            _kill_group(proc)
        try:
            return *proc.communicate(timeout=_DRAIN_TIMEOUT), True
        except subprocess.TimeoutExpired as drain:
            # A grandchild left the group and still holds the pipes.
            stdout, stderr = _text(drain.stdout), _text(drain.stderr)
            proc.kill()  # killpg may not have reached it
            proc.wait()
            for stream in (proc.stdout, proc.stderr):
                if stream is not None:
                    stream.close()
            return stdout, stderr, True
    except BaseException:
        _kill_group(proc)
        proc.wait()
        raise


def run_case(
    program: list[str],
    args: list[str],
    stdin_text: str | Terminal = "",
    timeout: float | None = None,
    files: dict[str, str] | None = None,
) -> CaseResult:
    """Run the program once in a fresh directory.

    program is the argv prefix; its paths must be absolute. files maps a name to
    the text that it has in that directory before the program starts.

    Standard input is a pipe that stays open, holding stdin_text, or a terminal.
    The text must stay under the pipe buffer (4096 bytes is always safe): it is
    written before the process starts, so a larger text would block here.
    """
    limit = CASE_TIMEOUT if timeout is None else timeout
    with _standard_input(stdin_text) as stdin, tempfile.TemporaryDirectory() as tmp:
        for name, text in (files or {}).items():
            pathlib.Path(tmp, name).write_text(text)
        try:
            proc = _start([*program, *args], stdin, tmp)
        except OSError as error:
            raise ContractConfigError(
                f"{program[-1]}: cannot be started: {error}"
            ) from error
        stdout, stderr, timed_out = _finish(proc, limit)
        return CaseResult(
            returncode=None if timed_out else proc.returncode,
            stdout=stdout or "",
            stderr=stderr or "",
            files=_read_files(pathlib.Path(tmp)),
            timed_out=timed_out,
        )


def _longest_line(files: dict[str, str]) -> str:
    lines = [line.strip() for text in files.values() for line in text.splitlines()]
    return max((line for line in lines if line), key=len, default="")


def _stdout_lines(result: CaseResult) -> list[str]:
    return [line.strip() for line in result.stdout.splitlines()]


def _common_problems(result: CaseResult) -> list[str]:
    """Checks shared by every case that runs the program at a valid size."""
    if result.timed_out:
        return ["timed out (a program reading stdin blocks on the open pipe)"]
    problems: list[str] = []
    if result.returncode != 0:
        problems.append(f"exit {result.returncode}, expected 0")
    longest = _longest_line(result.files)
    if not longest:
        problems.append("wrote no non-empty output file")
    for line in _stdout_lines(result):
        if any(marker in line for marker in _PROMPT_MARKERS):
            problems.append(f"stdout line looks like a prompt: {line!r}")
    if longest and longest in _stdout_lines(result):
        problems.append("stdout echoes the longest result line without --show")
    return problems


def _check_quiet(result: CaseResult) -> list[str]:
    return _common_problems(result)


def _check_show(result: CaseResult) -> list[str]:
    if result.timed_out:
        return ["timed out (a program reading stdin blocks on the open pipe)"]
    problems: list[str] = []
    if result.returncode != 0:
        problems.append(f"exit {result.returncode}, expected 0")
    longest = _longest_line(result.files)
    if not longest:
        problems.append("wrote no non-empty output file")
    elif longest not in _stdout_lines(result):
        problems.append("--show did not print the longest result line")
    return problems


def _check_refusal(result: CaseResult) -> list[str]:
    if result.timed_out:
        return ["timed out instead of refusing"]
    problems: list[str] = []
    if result.returncode != 1:
        problems.append(f"exit {result.returncode}, expected 1")
    if "--yes" not in result.stdout + result.stderr:
        problems.append("refusal does not name --yes")
    if result.files:
        problems.append(f"wrote files before confirmation: {sorted(result.files)}")
    return problems


def _check_usage(result: CaseResult) -> list[str]:
    if result.timed_out:
        return ["timed out with no arguments (it must exit 2, not wait on stdin)"]
    if result.returncode != 2:
        return [f"exit {result.returncode}, expected 2"]
    return []


def _crash_problems(result: CaseResult) -> list[str]:
    return [f"{mark!r} on stderr" for mark in _CRASH_MARKS if mark in result.stderr]


def _decoding_problems(result: CaseResult) -> list[str]:
    if _DECODING_ERROR in result.stdout + result.stderr:
        return ["shows Python's decoding error"]
    return []


def _check_closed_stdin(result: CaseResult) -> list[str]:
    return _check_usage(result) + _crash_problems(result)


def _check_not_text(result: CaseResult) -> list[str]:
    """What holds for every answer at the terminal that gives no size."""
    if result.timed_out:
        return ["timed out at the terminal"]
    problems: list[str] = []
    if result.returncode != 1:
        problems.append(f"exit {result.returncode}, expected 1")
    problems += _crash_problems(result) or _decoding_problems(result)
    if result.files:
        problems.append(f"wrote files: {sorted(result.files)}")
    return problems


def _check_no_answer(result: CaseResult) -> list[str]:
    problems = _check_not_text(result)
    if result.timed_out:
        return problems
    if not result.stdout.strip():
        problems.append("no prompt on stdout")
    if _NO_INPUT not in result.stderr:
        problems.append(f"stderr lacks {_NO_INPUT!r}")
    return problems


def _closed_form_problems(result: CaseResult, expect: str) -> list[str]:
    """Checks for a closed-form case: it must solve, print the answer, write nothing."""
    if result.timed_out:
        return ["timed out (a program reading stdin blocks on the open pipe)"]
    problems: list[str] = []
    if result.returncode != 0:
        problems.append(f"exit {result.returncode}, expected 0")
    if "?" in result.stdout:
        problems.append("stdout contains a '?', which looks like a prompt")
    # Whole numeric token: "6.0000" must not match inside "36.0000" or "16.00001".
    pattern = r"(?<![\d.])" + re.escape(expect) + r"(?![\d.])"
    if not re.search(pattern, result.stdout):
        problems.append(f"stdout does not contain {expect!r} as a whole number")
    if result.files:
        problems.append(f"wrote files: {sorted(result.files)}")
    return problems


@dataclasses.dataclass
class _Case:
    number: int
    label: str
    args: list[str]
    stdin_text: str | Terminal
    timeout: float
    check: Callable[[CaseResult], list[str]]
    # A command that runs in front of the program and then becomes it.
    prefix: tuple[str, ...] = ()


def _closed_stdin_case() -> _Case:
    prefix = (sys.executable, "-c", _CLOSED_STDIN)
    return _Case(
        8, "closed stdin", [], "", CASE_TIMEOUT, _check_closed_stdin, prefix=prefix
    )


def _terminal_cases() -> list[_Case]:
    # \x04 is the end of the input. It follows the bytes that are no text too, so
    # that a program that asks again gets an end.
    no_answer = Terminal(b"\x04")
    # Python 3.15 decodes leniently by default, which would hide the fault.
    strict = ("/usr/bin/env", "PYTHONIOENCODING=utf-8:strict")
    not_text = Terminal(b"\xff\xfe\n\x04")
    # The first end of the input cuts a character off. Strict decoding keeps that half
    # and refuses every later answer, so a program that asks again gets no size ever.
    cut_off = Terminal(b"\xc3\x04\x04\x04")
    return [
        _Case(9, "terminal, no answer", [], no_answer, CASE_TIMEOUT, _check_no_answer),
        _Case(
            10,
            "terminal, not text",
            [],
            not_text,
            CASE_TIMEOUT,
            _check_not_text,
            prefix=strict,
        ),
        _Case(
            11,
            "terminal, cut-off character",
            [],
            cut_off,
            CASE_TIMEOUT,
            _check_not_text,
            prefix=strict,
        ),
    ]


def _build_cases(smoke: int, threshold: int | None) -> list[_Case]:
    size = str(smoke)
    cases = [
        _Case(1, "SIZE", [size], "", CASE_TIMEOUT, _check_quiet),
        _Case(2, "SIZE --show", [size, "--show"], "", CASE_TIMEOUT, _check_show),
        _Case(3, "--smoke", ["--smoke"], "", CASE_TIMEOUT, _check_quiet),
        _Case(4, "y on stdin", [size], "y\n", CASE_TIMEOUT, _check_quiet),
    ]
    if threshold is not None:
        cases.append(
            _Case(
                5,
                "THRESHOLD without --yes",
                [str(threshold)],
                "",
                REFUSAL_TIMEOUT,
                _check_refusal,
            )
        )
    else:
        cases.append(
            _Case(5, "SIZE --yes", [size, "--yes"], "", CASE_TIMEOUT, _check_quiet)
        )
    cases.append(_Case(6, "no arguments", [], "", CASE_TIMEOUT, _check_usage))
    return [*cases, _closed_stdin_case(), *_terminal_cases()]


def _build_closed_form_cases(args: list[str], expect: str = "") -> list[_Case]:
    def check(result: CaseResult) -> list[str]:
        return _closed_form_problems(result, expect)

    return [
        _Case(1, "CONTRACT_ARGS", list(args), "", CASE_TIMEOUT, check),
        _Case(2, "--smoke", ["--smoke"], "", CASE_TIMEOUT, check),
        _Case(3, "no arguments", [], "", CASE_TIMEOUT, _check_usage),
        _closed_stdin_case(),
    ]


# What a program writes to stderr when it ends by a fault of its own: Python, Rust.
# The text of UnicodeDecodeError, which tells a user nothing.
_DECODING_ERROR = "codec can't decode"
_CRASH_MARKS = ("Traceback", "panicked")
# What a program says when the input ends at its prompt.
_NO_INPUT = "no input; pass"

# Runs as a small process that closes standard input and then becomes the program:
# subprocess has no way to start a program without file number 0.
_CLOSED_STDIN = """\
import os, sys
os.close(0)
os.execv(sys.argv[1], sys.argv[1:])
"""

# What stood under the final name before the run whose write fails.
_EARLIER = "a good result of an earlier run\n"

# Runs as a small process that then becomes the program: the harness runs its cases in
# threads, where a limit would hold for all of them. The system sends SIGXFSZ for a write
# past the limit; ignored, the write fails with an error, as on a full disk.
_ONE_BYTE_FILES = """\
import os, resource, signal, sys
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
resource.setrlimit(resource.RLIMIT_FSIZE, (1, 1))
os.execv(sys.argv[1], sys.argv[1:])
"""


def _failed_write_problems(result: CaseResult, name: str) -> list[str]:
    if result.timed_out:
        return ["timed out"]
    problems = []
    if result.returncode != 1:
        problems.append(f"exit {result.returncode}, expected 1")
    if f"cannot write {name}" not in result.stderr:
        end = result.stderr.strip()[-200:]
        problems.append(f"stderr lacks 'cannot write {name}', it ends with {end!r}")
    if name not in result.files:
        problems.append(f"the earlier {name} is gone")
    elif result.files[name] != _EARLIER:
        problems.append(f"the earlier {name} was changed")
    others = sorted(set(result.files) - {name})
    if others:
        problems.append(f"left other files: {others}")
    return problems


def _check_failed_write(
    program: list[str], size: str, saved: dict[str, str]
) -> list[str]:
    """Run size with an earlier result in place and every write failing.

    saved is what case 1 left behind; its one name is the file under test.
    """
    if len(saved) != 1:
        return [f"case 1 saved {sorted(saved)}, expected one file"]
    (name,) = saved
    limited = [sys.executable, "-c", _ONE_BYTE_FILES, *program]
    result = run_case(limited, [size], files={name: _EARLIER})
    return _failed_write_problems(result, name)


def run_matrix(path: pathlib.Path) -> list[str]:
    """Run every case of the declared kind; return failures (empty when conforming)."""
    contract = load_contract(path)
    saves = (path.parent / f"{_SAVE_MODULE}.py").is_file()
    return _run_cases(python_argv(path), contract, saves)


def run_rust_matrix(crate_dir: pathlib.Path) -> list[str]:
    """run_matrix for a crate: constants from src/lib.rs, cases on its debug binary."""
    # Constants first: a crate that declares none needs no build to say so.
    contract = load_rust_contract(crate_dir.resolve() / "src" / "lib.rs")
    program = [str(build_rust_binary(crate_dir))]
    saves = (crate_dir / "src" / "save.rs").is_file()
    return _run_cases(program, contract, saves)


def _run_cases(
    program: list[str], contract: SizeContract | ClosedFormContract, saves: bool
) -> list[str]:
    """The matrix, then case 7 for a program with a size that uses the saving code."""
    failures, saved = _run_contract(program, contract)
    if saves and isinstance(contract, SizeContract):
        problems = _check_failed_write(program, str(contract.smoke), saved)
        failures += [f"case 7 (failed write): {problem}" for problem in problems]
    return failures


def _run_contract(
    program: list[str], contract: SizeContract | ClosedFormContract
) -> tuple[list[str], dict[str, str]]:
    """Run the matrix; return its failures and the files that case 1 saved."""
    if isinstance(contract, ClosedFormContract):
        cases = _build_closed_form_cases(contract.args, contract.expect)
    else:
        cases = _build_cases(contract.smoke, contract.threshold)

    def execute(case: _Case) -> CaseResult:
        argv = [*case.prefix, *program]
        return run_case(argv, case.args, case.stdin_text, case.timeout)

    # Cases are independent subprocesses; running them together keeps a program
    # that times out on every case from costing one timeout per case in a row.
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(cases)) as pool:
        results = list(pool.map(execute, cases))
    failures = [
        f"case {case.number} ({case.label}): {problem}"
        for case, result in zip(cases, results, strict=True)
        for problem in case.check(result)
    ]
    return failures, results[0].files


def _report(name: str, run: Callable[[], list[str]]) -> int:
    try:
        failures = run()
    except ContractConfigError as error:
        print(f"cli_contract: {error}", file=sys.stderr)
        return 2
    if failures:
        for failure in failures:
            print(f"cli_contract: {name}: {failure}")
        return 1
    print(f"cli_contract: {name}: all cases pass")
    return 0


def _missing(path: pathlib.Path, kind: str) -> int:
    print(f"cli_contract: {path}: no such {kind}", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    match sys.argv[1:] if argv is None else argv:
        case ["--rust", target]:
            crate_dir = pathlib.Path(target)
            if not crate_dir.is_dir():
                return _missing(crate_dir, "directory")
            return _report(_binary_name(crate_dir), lambda: run_rust_matrix(crate_dir))
        case [target] if target != "--rust":
            path = pathlib.Path(target)
            if not path.is_file():
                return _missing(path, "file")
            return _report(path.name, lambda: run_matrix(path))
        case _:
            print(
                "usage: cli_contract.py <module.py> | --rust <crate-dir>",
                file=sys.stderr,
            )
            return 2


if __name__ == "__main__":
    sys.exit(main())
