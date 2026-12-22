//! `pfactor` command line: argument parsing and output live in the library's `run`.

use std::io;
use std::process;

/// Exit code for a run stopped by Ctrl-C (128 + SIGINT).
const EXIT_SIGINT: i32 = 130;

#[cfg(not(tarpaulin_include))]
fn main() {
    // Each completed line was flushed, so exiting here leaves only whole lines on stdout.
    if let Err(e) = ctrlc::set_handler(|| process::exit(EXIT_SIGINT)) {
        eprintln!("Error: cannot install the Ctrl-C handler: {e}");
        process::exit(1);
    }
    // Unlocked handles: no lock is held while factoring.
    let code = pfactor::run(std::env::args_os(), &mut io::stdout(), &mut io::stderr());
    process::exit(code);
}
