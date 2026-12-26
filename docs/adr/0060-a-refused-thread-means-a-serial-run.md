# ADR-0060: A Rust program whose threads are refused runs serially

**Date:** 2026-12-25
**Status:** Accepted

## Context

A system can refuse a program its threads: a container with a low process limit, or `ulimit -u`. descartes, clique and zeta build their own rayon pool and go on serially then. The other five programs that use rayon did not. Measured on 2026-12-25 under a limit of 4 processes, e, factorial, pi and prime panicked with exit 101, and pfactor printed `Error: Resource temporarily unavailable` and exited 1, even for the number 12.

e, factorial, pi and prime used rayon's global pool. Rayon starts it on first use, panics when it cannot, and never tries again. `thread::spawn`, which e, pi and prime used for their progress lines, panics too.

## Decision

- **Every program that uses rayon builds its own pool.** e, factorial, pi and prime build it in `main` and run the whole program inside it. pfactor already passed its pool along.
- **A refused pool becomes a pool of the current thread alone** (`num_threads(1)` with `use_current_thread()`), which starts no thread. The program says `Parallel mode unavailable (<reason>); falling back to serial.` on stderr and gives the same result.
- **`pool_or_serial` is copied into the five programs.** The crates share no library. `tests/test_crate_uniformity.py` keeps the copies equal, fails for a crate that uses rayon without a fallback, and refuses `thread::spawn(` outside tests.
- **A refused progress thread costs only the progress line.**
- **pfactor installs its Ctrl-C handler only when a thread can start.** It starts one and waits for it to end. If that is refused, Ctrl-C keeps its default action, which also stops the run; installing the handler without its thread would swallow Ctrl-C. If it worked, the handler is tried for up to about 0.1 s, because the system counts an ended thread for a moment longer. Without the retry, 2 to 10 % of runs failed under a limit of exactly 2.

## Consequences

- All five give the results of a normal run under every limit tried, from 1 process to 200. A run is as slow as one core makes it.
- Speed with threads is unchanged: within 4 % on five whole runs, one per program.
- With threads, e, factorial, pi and prime now run on a pool thread and not on the main thread, so the stack is rayon's 2 MiB and not 8 MiB. The binary splitting already ran on pool threads. pfactor and serial runs stay on the main thread.
- There is nothing between all threads and one. A limit that allows some of them still gives a serial run.

## Rejected alternatives

- **Build the global pool in `main` and handle its error.** After a failed attempt rayon refuses a second one, so the serial pool could not take its place.
- **Try a pool, drop it, then use the global one.** The first pool's threads may still be ending when the second starts, so a tight limit can pass the trial and fail the run.
- **Start as many threads as the limit allows.** It needs a search at every start and helps only programs under an odd limit. `RAYON_NUM_THREADS` already lets the user choose a number that fits.

## Related

- [ADR-0005](0005-rayon-for-shared-memory-parallelism.md): rayon for all parallel work in Rust.
- [ADR-0021](0021-processpool-serial-fallback.md): the same rule for the Python programs.
- [ADR-0045](0045-descartes-rs-explicit-rayon-pool-with-serial-fallback.md): descartes, the first program to do this.
