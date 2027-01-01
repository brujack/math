//! Saves a result file so that a run which fails or is stopped never costs a good one.
//!
//! The result is written to a working file in the same folder (`primes_1e9.tmp.txt` for
//! `primes_1e9.txt`), which gets the final name only when it is complete (ADR-0068).
//! 14 crates have this same file (`zeta` saves its results its own way). Edit
//! `scripts/crate_templates/save.rs.tmpl` and run `scripts/render_crate_files.py --write`.

use std::fs::{self, File, OpenOptions, TryLockError};
use std::io::{self, ErrorKind};
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};

/// How many working names are tried. Without a limit, a fault in the search would fill the
/// disk with empty files.
const WORKING_NAMES: u32 = 99;

/// An open result file. `finish` gives it its final name; dropped before that, its working file
/// is removed.
#[derive(Debug)]
pub struct Output {
    file: File,
    path: PathBuf,
    /// The working file, until it is renamed or removed. None when `file` is the final file.
    working: Option<PathBuf>,
}

impl Output {
    /// Opens the output for `path`. An ordinary file that is there keeps its content until
    /// `finish`; a link or a device is written directly.
    pub fn open(path: &Path) -> io::Result<Output> {
        let path = path.to_path_buf();
        if let Ok(found) = fs::symlink_metadata(&path) {
            if !found.is_file() {
                // A rename would replace a link or a device, not write to it.
                let file = File::create(&path)?;
                return Ok(Output { file, path, working: None });
            }
            // A rename would also replace a file that the user may not write to.
            OpenOptions::new().write(true).open(&path)?;
        }
        let (file, working) = working_file(&path)?;
        Ok(Output { file, path, working: Some(working) })
    }

    /// The file to write to.
    pub fn file(&self) -> &File {
        &self.file
    }

    /// Gives the complete file its final name. Flush every writer first.
    pub fn finish(mut self) -> io::Result<()> {
        let Some(working) = self.working.take() else { return Ok(()) };
        if !leads_to(&working, &self.file) {
            return Err(rename_error(ErrorKind::NotFound.into(), &working));
        }
        // `self.file` is still open here, so its lock keeps other runs away from the name.
        fs::rename(&working, &self.path).map_err(|e| rename_error(e, &working))
    }
}

impl Drop for Output {
    fn drop(&mut self) {
        // `file` is closed after this, so its lock keeps other runs away from the name.
        if let Some(working) = self.working.take()
            && leads_to(&working, &self.file)
        {
            let _ = fs::remove_file(working);
        }
    }
}

/// Opens the first working file for `path` that no other run is using.
fn working_file(path: &Path) -> io::Result<(File, PathBuf)> {
    for number in 1..=WORKING_NAMES {
        let working = working_path(path, number);
        if let Some(file) = take(&working, File::try_lock)? {
            return Ok((file, working));
        }
    }
    let last = name_of(&working_path(path, WORKING_NAMES));
    Err(io::Error::other(format!("no free working file up to {last}; delete the old ones")))
}

/// `primes_1e9.tmp.txt`, then `primes_1e9.tmp.2.txt` and so on. Every result file is a `.txt`.
fn working_path(path: &Path, number: u32) -> PathBuf {
    match number {
        1 => path.with_extension("tmp.txt"),
        _ => path.with_extension(format!("tmp.{number}.txt")),
    }
}

/// The empty, locked file at `working`, or None when this run must not use that name. `lock` is
/// `File::try_lock`; a test puts a folder without locks in its place.
fn take(working: &Path, lock: fn(&File) -> Result<(), TryLockError>) -> io::Result<Option<File>> {
    let (file, created) = match OpenOptions::new().write(true).create_new(true).open(working) {
        Ok(file) => (file, true),
        Err(e) if e.kind() == ErrorKind::AlreadyExists => match left_over(working) {
            Some(file) => (file, false),
            None => return Ok(None),
        },
        Err(e) => return Err(e),
    };
    // Another run can rename or remove the file before the lock is ours, so look again.
    if !may_use(lock(&file), created) || !leads_to(working, &file) {
        return Ok(None);
    }
    file.set_len(0)?;
    Ok(Some(file))
}

/// Opens the file that a stopped run left at `working`, with its content. None when something
/// else has that name: a link, a folder, a file with a second name or one not to be written.
fn left_over(working: &Path) -> Option<File> {
    let found = fs::symlink_metadata(working).ok()?;
    if !found.is_file() || found.nlink() != 1 {
        return None;
    }
    OpenOptions::new().write(true).open(working).ok()
}

/// Whether the answer to a request for the lock allows this run to use the file. Some network
/// folders have no locks; there only a file that this run created is known to be free.
fn may_use(lock: Result<(), TryLockError>, created: bool) -> bool {
    match lock {
        Ok(()) => true,
        Err(TryLockError::WouldBlock) => false,
        Err(TryLockError::Error(_)) => created,
    }
}

/// Whether the name `path`, itself and not what it links to, is still the open `file`.
fn leads_to(path: &Path, file: &File) -> bool {
    let (Ok(named), Ok(open)) = (fs::symlink_metadata(path), file.metadata()) else {
        return false;
    };
    (named.dev(), named.ino()) == (open.dev(), open.ino())
}

/// Says what became of a complete result that did not get its final name.
fn rename_error(e: io::Error, working: &Path) -> io::Error {
    let name = name_of(working);
    let text = match e.kind() {
        ErrorKind::NotFound => format!("{name} was removed or replaced during the run"),
        _ => format!("{e}; the complete result is in {name}, rename it before the next run"),
    };
    io::Error::new(e.kind(), text)
}

/// The file name of `path`, without its folder.
fn name_of(path: &Path) -> String {
    path.file_name().unwrap_or(path.as_os_str()).to_string_lossy().into_owned()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    use std::os::unix::fs::{PermissionsExt, symlink};
    use tempfile::{TempDir, tempdir};

    /// A folder with a good `out.txt` from an earlier run.
    fn folder() -> (TempDir, PathBuf) {
        let dir = tempdir().unwrap();
        let path = dir.path().join("out.txt");
        fs::write(&path, "earlier").unwrap();
        (dir, path)
    }

    /// The names in `dir`, sorted.
    fn names(dir: &TempDir) -> Vec<String> {
        let mut names: Vec<String> =
            fs::read_dir(dir.path()).unwrap().map(|e| name_of(&e.unwrap().path())).collect();
        names.sort();
        names
    }

    fn save(path: &Path, text: &str) -> io::Result<()> {
        let output = Output::open(path)?;
        output.file().write_all(text.as_bytes())?;
        output.finish()
    }

    fn read(path: &Path) -> String {
        fs::read_to_string(path).unwrap()
    }

    /// Saves over `out.txt` while something already has the first working name.
    fn save_past(dir: &TempDir, path: &Path) {
        let output = Output::open(path).unwrap();
        assert!(dir.path().join("out.tmp.2.txt").exists());
        output.file().write_all(b"new").unwrap();
        output.finish().unwrap();
        assert_eq!(read(path), "new");
        assert!(!dir.path().join("out.tmp.2.txt").exists());
    }

    #[test]
    fn a_new_file_gets_its_name_when_it_is_finished() {
        let dir = tempdir().unwrap();
        let path = dir.path().join("out.txt");
        let output = Output::open(&path).unwrap();
        output.file().write_all(b"new").unwrap();
        assert_eq!(names(&dir), ["out.tmp.txt"]);
        output.finish().unwrap();
        assert_eq!(names(&dir), ["out.txt"]);
        assert_eq!(read(&path), "new");
    }

    #[test]
    fn an_earlier_file_stays_until_the_new_one_is_finished() {
        let (dir, path) = folder();
        let output = Output::open(&path).unwrap();
        output.file().write_all(b"new").unwrap();
        assert_eq!(read(&path), "earlier");
        output.finish().unwrap();
        assert_eq!(read(&path), "new");
        assert_eq!(names(&dir), ["out.txt"]);
    }

    #[test]
    fn an_output_that_is_not_finished_is_removed() {
        let (dir, path) = folder();
        let output = Output::open(&path).unwrap();
        output.file().write_all(b"ne").unwrap();
        drop(output);
        assert_eq!(names(&dir), ["out.txt"]);
        assert_eq!(read(&path), "earlier");
    }

    #[test]
    fn a_panic_removes_the_working_file() {
        let (dir, path) = folder();
        let result = std::panic::catch_unwind(|| {
            let _output = Output::open(&path).unwrap();
            panic!("the calculation failed");
        });
        assert!(result.is_err());
        assert_eq!(names(&dir), ["out.txt"]);
        assert_eq!(read(&path), "earlier");
    }

    #[test]
    fn a_longer_left_over_working_file_is_emptied_and_used() {
        let (dir, path) = folder();
        fs::write(dir.path().join("out.tmp.txt"), "left by a stopped run").unwrap();
        save(&path, "new").unwrap();
        assert_eq!(read(&path), "new");
        assert_eq!(names(&dir), ["out.txt"]);
    }

    #[test]
    fn two_runs_at_once_both_finish() {
        let (dir, path) = folder();
        let first = Output::open(&path).unwrap();
        first.file().write_all(b"first").unwrap();
        save_past(&dir, &path);
        assert_eq!(read(&dir.path().join("out.tmp.txt")), "first");
        first.finish().unwrap();
        assert_eq!(read(&path), "first");
        assert_eq!(names(&dir), ["out.txt"]);
    }

    /// Fails when a run uses a file whose name is gone, or closes the file, and with it gives up
    /// the lock, before it renames or removes it.
    #[test]
    fn many_runs_at_once_never_harm_each_other() {
        let (dir, path) = folder();
        std::thread::scope(|scope| {
            for run in 0..8 {
                let path = &path;
                scope.spawn(move || {
                    for turn in 0..500 {
                        let output = Output::open(path).unwrap();
                        output.file().write_all(b"ne").unwrap();
                        output.file().write_all(b"w").unwrap();
                        if (run + turn) % 2 == 0 {
                            output.finish().unwrap();
                            assert_eq!(read(path), "new");
                        }
                    }
                });
            }
        });
        assert_eq!(names(&dir), ["out.txt"]);
    }

    #[test]
    fn a_link_at_the_working_name_is_left_alone() {
        let (dir, path) = folder();
        let other = dir.path().join("other");
        fs::write(&other, "other").unwrap();
        symlink(&other, dir.path().join("out.tmp.txt")).unwrap();
        save_past(&dir, &path);
        assert_eq!(read(&other), "other");
    }

    #[test]
    fn a_working_file_with_a_second_name_is_left_alone() {
        let (dir, path) = folder();
        let other = dir.path().join("other");
        fs::write(&other, "other").unwrap();
        fs::hard_link(&other, dir.path().join("out.tmp.txt")).unwrap();
        save_past(&dir, &path);
        assert_eq!(read(&other), "other");
    }

    #[test]
    fn a_folder_at_the_working_name_is_left_alone() {
        let (dir, path) = folder();
        fs::create_dir(dir.path().join("out.tmp.txt")).unwrap();
        save_past(&dir, &path);
        assert!(dir.path().join("out.tmp.txt").is_dir());
    }

    /// Without a reader, a run that opened the pipe to write would wait for ever. This test has
    /// one, so that such a fault fails at once.
    #[test]
    fn a_pipe_at_the_working_name_is_left_alone() {
        let (dir, path) = folder();
        let pipe = dir.path().join("out.tmp.txt");
        assert!(std::process::Command::new("mkfifo").arg(&pipe).status().unwrap().success());
        let _reader = OpenOptions::new().read(true).write(true).open(&pipe).unwrap();
        save_past(&dir, &path);
        assert!(pipe.exists());
    }

    #[test]
    fn a_working_file_that_may_not_be_written_is_left_alone() {
        let (dir, path) = folder();
        let working = dir.path().join("out.tmp.txt");
        fs::write(&working, "kept").unwrap();
        fs::set_permissions(&working, fs::Permissions::from_mode(0o444)).unwrap();
        save_past(&dir, &path);
        assert_eq!(read(&working), "kept");
    }

    #[test]
    fn the_answer_about_the_lock_decides() {
        let unsupported = || Err(TryLockError::Error(ErrorKind::Unsupported.into()));
        assert!(may_use(Ok(()), true));
        assert!(may_use(Ok(()), false));
        assert!(!may_use(Err(TryLockError::WouldBlock), true));
        assert!(!may_use(Err(TryLockError::WouldBlock), false));
        assert!(may_use(unsupported(), true));
        assert!(!may_use(unsupported(), false));
    }

    #[test]
    fn without_locks_only_a_new_working_file_is_used() {
        let (dir, _) = folder();
        let working = dir.path().join("out.tmp.txt");
        let no_locks = |_: &File| Err(TryLockError::Error(ErrorKind::Unsupported.into()));
        assert!(take(&working, no_locks).unwrap().is_some());
        fs::write(&working, "kept").unwrap();
        assert!(take(&working, no_locks).unwrap().is_none());
        assert_eq!(read(&working), "kept");
    }

    #[test]
    fn a_name_leads_only_to_its_own_file() {
        let (dir, path) = folder();
        let file = File::open(&path).unwrap();
        assert!(leads_to(&path, &file));
        let other = dir.path().join("other");
        assert!(!leads_to(&other, &file));
        symlink(&path, &other).unwrap();
        assert!(!leads_to(&other, &file));
        fs::remove_file(&other).unwrap();
        fs::write(&other, "earlier").unwrap();
        assert!(!leads_to(&other, &file));
    }

    #[test]
    fn a_working_file_that_was_replaced_is_neither_renamed_nor_removed() {
        for finish in [true, false] {
            let (dir, path) = folder();
            let working = dir.path().join("out.tmp.txt");
            let output = Output::open(&path).unwrap();
            fs::remove_file(&working).unwrap();
            fs::write(&working, "of another run").unwrap();
            if finish {
                let e = output.finish().unwrap_err();
                assert_eq!(e.to_string(), "out.tmp.txt was removed or replaced during the run");
            } else {
                drop(output);
            }
            assert_eq!(read(&working), "of another run");
            assert_eq!(read(&path), "earlier");
        }
    }

    #[test]
    fn a_working_file_that_is_gone_is_reported() {
        let (dir, path) = folder();
        let output = Output::open(&path).unwrap();
        fs::remove_file(dir.path().join("out.tmp.txt")).unwrap();
        let e = output.finish().unwrap_err();
        assert_eq!(e.to_string(), "out.tmp.txt was removed or replaced during the run");
        assert_eq!(e.kind(), ErrorKind::NotFound);
        assert_eq!(read(&path), "earlier");
    }

    #[test]
    fn a_rename_that_fails_keeps_the_result_and_names_it() {
        let (dir, path) = folder();
        let output = Output::open(&path).unwrap();
        output.file().write_all(b"new").unwrap();
        fs::remove_file(&path).unwrap();
        fs::create_dir(&path).unwrap();
        let text = output.finish().unwrap_err().to_string();
        let end = "; the complete result is in out.tmp.txt, rename it before the next run";
        assert!(text.ends_with(end), "{text}");
        assert!(text.len() > end.len(), "{text}");
        assert_eq!(read(&dir.path().join("out.tmp.txt")), "new");
    }

    #[test]
    fn the_search_ends_after_99_names() {
        let (dir, path) = folder();
        fs::create_dir(dir.path().join("out.tmp.txt")).unwrap();
        for number in 2..=98 {
            fs::create_dir(dir.path().join(format!("out.tmp.{number}.txt"))).unwrap();
        }
        let last = dir.path().join("out.tmp.99.txt");
        let output = Output::open(&path).unwrap();
        assert!(last.exists());
        let e = Output::open(&path).unwrap_err();
        assert_eq!(e.to_string(), "no free working file up to out.tmp.99.txt; delete the old ones");
        drop(output);
        assert!(!last.exists());
    }

    #[test]
    fn a_folder_without_write_permission_is_reported() {
        let dir = tempdir().unwrap();
        fs::set_permissions(dir.path(), fs::Permissions::from_mode(0o555)).unwrap();
        let e = Output::open(&dir.path().join("out.txt")).unwrap_err();
        fs::set_permissions(dir.path(), fs::Permissions::from_mode(0o755)).unwrap();
        assert_eq!(e.kind(), ErrorKind::PermissionDenied);
    }

    #[test]
    fn a_final_file_that_may_not_be_written_is_refused() {
        let (dir, path) = folder();
        fs::set_permissions(&path, fs::Permissions::from_mode(0o444)).unwrap();
        let e = Output::open(&path).unwrap_err();
        assert_eq!(e.kind(), ErrorKind::PermissionDenied);
        assert_eq!(names(&dir), ["out.txt"]);
        assert_eq!(read(&path), "earlier");
    }

    #[test]
    fn a_link_at_the_final_name_is_written_through() {
        let (dir, path) = folder();
        let link = dir.path().join("link.txt");
        symlink(&path, &link).unwrap();
        let output = Output::open(&link).unwrap();
        output.file().write_all(b"new").unwrap();
        assert_eq!(names(&dir), ["link.txt", "out.txt"]);
        output.finish().unwrap();
        assert!(fs::symlink_metadata(&link).unwrap().is_symlink());
        assert_eq!(read(&path), "new");
    }

    #[test]
    fn a_folder_at_the_final_name_is_refused() {
        let dir = tempdir().unwrap();
        let path = dir.path().join("out.txt");
        fs::create_dir(&path).unwrap();
        assert_eq!(Output::open(&path).unwrap_err().kind(), ErrorKind::IsADirectory);
        assert_eq!(names(&dir), ["out.txt"]);
    }

    /// The system refuses to write past the limit on the size of a file.
    #[cfg(target_os = "linux")]
    #[test]
    fn a_write_that_fails_leaves_the_earlier_file() {
        let (dir, path) = folder();
        let output = Output::open(&path).unwrap();
        // No file may be this long, so the write fails as on a full disk.
        let result = std::os::unix::fs::FileExt::write_at(output.file(), b"x", i64::MAX as u64);
        assert!(result.is_err());
        drop(output);
        assert_eq!(names(&dir), ["out.txt"]);
        assert_eq!(read(&path), "earlier");
    }
}
