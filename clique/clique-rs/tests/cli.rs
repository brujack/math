use std::process::Command;

#[test]
fn binary_prints_nothing_and_exits_zero() {
    let out = Command::new(env!("CARGO_BIN_EXE_clique")).output().unwrap();
    assert!(out.status.success());
    assert!(out.stdout.is_empty());
    assert!(out.stderr.is_empty());
}
