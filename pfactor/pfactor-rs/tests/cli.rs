use std::process::Command;

#[test]
fn scaffold_binary_prints_nothing_and_exits_zero() {
    let out =
        Command::new(env!("CARGO_BIN_EXE_pfactor")).output().expect("the pfactor binary runs");
    assert!(out.status.success());
    assert!(out.stdout.is_empty());
}
