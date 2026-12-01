//! Exact maximum clique, independent set and vertex cover; all logic lives in the library so it can run against injected writers.

use std::io::{self, Write};

use clique::cli::run;
use clique::interrupt::{INTERRUPTED, arm};
use clique::parallel::build_pool;

/// Excluded from coverage: a thin wrapper over `clique::cli::run`, which holds the tested logic.
#[cfg(not(tarpaulin_include))]
fn main() {
    let (mut out, mut err) = (io::stdout(), io::stderr());
    let code = run(std::env::args_os(), &mut out, &mut err, build_pool, arm, None);
    // A failed flush of stdout has nowhere left to be reported; `run` already flushed on the normal path.
    let _ = out.flush();
    if code == INTERRUPTED {
        // End by the signal, so a shell loop or `timeout` sees an interrupted child and stops; `exit(130)` would
        // look like an ordinary failure. For SIGINT this does not return: if the signal cannot be raised it aborts.
        let _ = signal_hook::low_level::emulate_default_handler(signal_hook::consts::SIGINT);
    }
    // Every code but INTERRUPTED ends here.
    std::process::exit(code);
}
