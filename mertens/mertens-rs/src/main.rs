use clap::Parser;

/// Add up the Möbius function, M(x), and find the extremes of its walk.
#[derive(Debug, Parser)]
#[command(version)]
struct Args {}

fn main() {
    Args::parse();
}
