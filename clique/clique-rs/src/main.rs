//! Placeholder: the real arguments arrive in a later task.

use clap::Parser;

#[derive(Parser, Debug)]
#[command(version, about = "Find a maximum clique of a graph exactly")]
struct Cli {}

fn main() {
    let _cli = Cli::parse();
}
