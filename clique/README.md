# clique

Find a maximum clique of a graph exactly, in parallel.

A clique is a set of vertices that are all joined to each other. The search is a bitset branch and bound with a greedy colouring bound, run on a rayon pool. Sparse graphs are the easy case; dense graphs are the hard case, because the colouring bound cuts the tree least there, and a dense graph of a few hundred vertices may not finish inside the time limit (see "What the result means").

Only the maximum clique problem is available. Independent set, vertex cover, input folding and SVG output are planned in `docs/superpowers/specs/2026-11-30-clique-design.md` and are not part of this build.

## Usage

Build and install it first: `make install` in `clique/clique-rs` (see Build).

```bash
clique graph.clq                  # DIMACS file, text or binary
clique graph.clq --threads 4      # search on 4 threads
clique --random 150 --density 90  # a seeded random graph instead of a file
clique graph.clq --time-limit 0   # no time limit
```

Exactly one of `FILE` and `--random <N>` is required.

| Option                   | Meaning                                                                                    | Default                   |
| ------------------------ | ------------------------------------------------------------------------------------------ | ------------------------- |
| `--random <N>`           | Search a random graph of N vertices (1 to 4096) instead of a file                          | none                      |
| `--density <DENSITY>`    | Edge percentage of the random graph, 0 to 100; only with `--random`                        | 50                        |
| `--seed <SEED>`          | Seed of the random graph; only with `--random`                                             | 1                         |
| `--threads <THREADS>`    | Threads to search on, 1 to 1024                                                            | the available parallelism |
| `--time-limit <SECONDS>` | Seconds before the search stops with the best set found; 0 means no limit, at most 1000000 | 60                        |

`--density` and `--seed` with a file are refused (exit 2). A random graph is the same on every platform for the same `N`, density and seed.

Ctrl-C loses the set: nothing is printed. Use `--time-limit` to stop a search and keep the best set found.

## Input

Both forms of DIMACS graph are read, and the reader tells them apart by the first line.

- **Text:** `c` comment lines, one `p edge <n> <m>` (or `p col <n> <m>`) line, then one `e <u> <v>` line per edge, vertices numbered from 1. A repeated edge is allowed and counts once. A self-loop, a vertex outside `1..n`, an unknown line type or a second `p` line is an error.
- **Binary:** the format of the official DIMACS challenge files. The first line is the byte length of a text preamble (digits only), the preamble holds the `p` line, and the body is the lower triangle of the adjacency matrix. Row `i` takes floor((i + 8) / 8) bytes (row 0 has 1 byte, row 8 has 2); bit `j` of the row is the most significant bit first, and a set bit is an edge between `i` and `j` for `j < i`. Bits for `j >= i` must be zero. A short or long body, or a bit on or above the diagonal, is an error. A text file whose first line is only digits is not valid text, so the two forms cannot be confused.
- **Limit:** at most 4096 vertices. A `p` line above that is an error naming the limit. A binary preamble is capped at 1048576 bytes.
- **Edge-count warning:** the `m` of the `p` line is not trusted. If it equals neither the number of `e` lines read nor the number of distinct edges, stderr gets `Warning: header says <m> edges, read <distinct>` and the search carries on with the edges actually read. A file that repeats edges but states its `e` line count, or states its distinct count, is silent.

The whole file is read into memory before it is parsed.

## Output

stdout carries the result and nothing else:

```text
Graph: 125 vertices, 6963 edges
Problem: maximum clique
Size: 34 (proven optimal)
Vertices: 5 7 9 11 13 19 25 29 34 40 44 49 52 55 66 67 68 70 77 79 80 82 91 93 96 98 103 104 110 111 114 117 122 125
```

The vertices are the file's own numbers (from 1), ascending, or `none` for a graph with no vertices. The set is checked against the graph's edges by code that shares nothing with the search before it is printed; a failed check prints `Error: internal check failed: result is not a valid clique` on stderr and exits 1.

stderr carries progress and diagnostics: `Random graph: n=<n> density=<d> seed=<s>` (with `--random`), `Warning: ...` (see above), `Threads: <k>`, one `Best so far: <size> at <seconds>s` line for the greedy start and for every improvement, `Search nodes: <count>` and `Elapsed: <seconds>s`. If the pool cannot be built (for example under `ulimit -u`), the search runs on one thread and stderr says `Parallel mode unavailable (<reason>); falling back to serial.` followed by `Raise the process or thread limit (ulimit -u, a container pids limit) to re-enable parallel mode.`

### Exit codes

| Code | Meaning                                                                                                     |
| ---- | ----------------------------------------------------------------------------------------------------------- |
| 0    | The result is proven optimal                                                                                |
| 1    | An input or output error (unreadable file, bad DIMACS, a failed write to stdout) or a failed internal check |
| 2    | A usage error (missing or conflicting arguments, a value out of range); `--help` and `--version` exit 0     |
| 3    | The time limit stopped the search: the set is the best found, not proven                                    |

## What the result means

`Size: 34 (proven optimal)` means the search finished, or the best size reached the root bound. There is no machine-checkable certificate of optimality: the check proves only that the printed set is a clique of the printed size. Optimality rests on the search code and its tests against brute force and known graph families.

`Size: 45 (best found, at most 114)` means the time limit stopped the search. The set is a real clique of that size; a larger one may exist, and none is larger than the bound. The bound is the greedy colouring of the whole graph taken at the start. It is not updated as the search goes, so it does not improve with time and can stay far above the best found on a dense graph that is not finished. Exit code 3.

The time limit counts from the start of the search, after the graph is read, the greedy start is made and the root is coloured. The limit is checked once per branch, so a run can overrun it by about one node per thread. If the greedy start already meets the bound, no search runs and the clock never starts.

### Ties

With more than one thread, the size of a proven answer is the same on every run, but which maximum clique is printed may differ, and so may `Search nodes`. `--threads 1` prints the same set on every run when the search finishes inside the limit; its stdout is then the same byte for byte.

## Benchmarks

Two sources of standard test graphs:

- Binary DIMACS clique files: `https://archive.dimacs.rutgers.edu/pub/challenge/graph/benchmarks/clique/`
- `C125.9` as text: `https://raw.githubusercontent.com/dynaroars/npbench/master/instances/clique/Additional_cliques/C125.9.clq`

`C125.9` (125 vertices, 6963 edges) is proven optimal at size 34 in well under a second on 4 threads. A 300-vertex random graph at 90% density (`clique --random 300 --density 90 --threads 4 --time-limit 2`) is not finished in that time and exits 3 with `best found`.

`cargo bench` in `clique-rs/` runs the Criterion benchmark of the search.

## Build

```bash
cd clique-rs
make clique   # cargo build --release (binary in target/release/clique)
make install  # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/clique
make lint     # cargo fmt --check + clippy
make test     # lint + cargo test
```

See `clique-rs/CLAUDE.md` for the module layout and the rules an edit must keep, and [ADR-0050](../docs/adr/0050-clique-bitset-branch-and-bound.md) for why the search is built this way.
