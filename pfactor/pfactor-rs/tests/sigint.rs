//! R23: SIGINT to the process group exits 130, leaves only completed lines on stdout and prints
//! no panic. The test waits for the first ECM progress line before signalling, so it never
//! sleeps on a guess, and every wait shares one 30 s deadline so a mutant that drops the
//! progress line or the termination fails instead of hanging.

use std::io::{BufRead, BufReader, Read};
use std::os::unix::process::CommandExt;
use std::process::{Child, Command, Stdio};
use std::sync::mpsc::{self, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

/// Two 31-digit primes (10^30+57 and 10^30+1000003): rho cannot split it and ECM stays busy for far longer than the test.
const C: &str = "1000000000000000000000001000060000000000000000000000057000171";

const DEADLINE: Duration = Duration::from_secs(30);

fn signal_group(signal: &str, pgid: u32) {
    let status =
        Command::new("kill").args([signal, "--", &format!("-{pgid}")]).status().expect("kill runs");
    assert!(status.success(), "kill {signal} -{pgid} failed");
}

/// Kills the group on drop so a failed assertion never leaks a running factorization.
struct Group {
    child: Child,
    /// Set once `try_wait` has reaped the child: its pid may then belong to someone else, so
    /// the group is no longer signalled.
    reaped: bool,
}

impl Drop for Group {
    fn drop(&mut self) {
        if self.reaped {
            return;
        }
        // Cleanup only: the group may already be gone, so neither result carries information.
        let pgid = self.child.id();
        let _ = Command::new("kill")
            .args(["-KILL", "--", &format!("-{pgid}")])
            .stderr(Stdio::null())
            .status();
        let _ = self.child.wait();
    }
}

#[test]
fn sigint_exits_130_with_only_completed_lines() {
    let mut child = Command::new(env!("CARGO_BIN_EXE_pfactor"))
        .args(["360", C])
        .process_group(0)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("pfactor starts");
    let pgid = child.id();
    let stderr = child.stderr.take().expect("stderr is piped");
    let mut stdout = child.stdout.take().expect("stdout is piped");
    let mut group = Group { child, reaped: false };
    let start = Instant::now();

    let (lines, receiver) = mpsc::channel();
    let reader = thread::spawn(move || {
        for line in BufReader::new(stderr).lines() {
            let Ok(line) = line else { break };
            if lines.send(line).is_err() {
                break;
            }
        }
    });

    let mut stderr_text = String::new();
    loop {
        let left = DEADLINE.saturating_sub(start.elapsed());
        match receiver.recv_timeout(left) {
            Ok(line) => {
                stderr_text.push_str(&line);
                stderr_text.push('\n');
                if line.starts_with("pfactor: ECM level") {
                    break;
                }
            }
            Err(RecvTimeoutError::Timeout) => {
                panic!("no ECM progress line within 30 s; stderr so far: {stderr_text:?}")
            }
            Err(RecvTimeoutError::Disconnected) => {
                panic!("pfactor ended before any ECM progress line; stderr: {stderr_text:?}")
            }
        }
    }

    signal_group("-INT", pgid);

    let status = loop {
        if let Some(status) = group.child.try_wait().expect("try_wait works") {
            group.reaped = true;
            break status;
        }
        assert!(start.elapsed() < DEADLINE, "pfactor still running 30 s after SIGINT");
        thread::sleep(Duration::from_millis(20));
    };
    // The child is gone, so its end of both pipes is closed and these reads finish.
    reader.join().expect("the stderr reader finishes");
    stderr_text.extend(receiver.try_iter().map(|line| line + "\n"));
    let mut out = String::new();
    stdout.read_to_string(&mut out).expect("stdout is UTF-8");

    assert_eq!(status.code(), Some(130), "stderr: {stderr_text:?}");
    assert_eq!(
        out,
        "360 = 2^3 × 3^2 × 5\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n"
    );
    assert!(!stderr_text.contains("panicked"), "{stderr_text:?}");
    assert!(!stderr_text.contains("backtrace"), "{stderr_text:?}");
}
