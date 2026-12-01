# clique

Find a maximum clique, a maximum independent set or a minimum vertex cover of a graph exactly, in parallel.

A clique is a set of vertices that are all joined to each other. The search is a bitset branch and bound with a greedy colouring bound, run on a rayon pool. Sparse graphs are the easy case; dense graphs are the hard case, because the colouring bound cuts the tree least there, and a dense graph of a few hundred vertices may not finish inside the time limit (see "What the result means").

An independent set is a set of vertices no two of which are joined, and a vertex cover is a set that touches every edge. A maximum independent set is a maximum clique of the complement graph, and a minimum vertex cover is every vertex outside a maximum independent set. For those two problems the graph is first simplified by three reduction rules (a vertex of degree 0, 1 or 2 is decided locally) and split into connected components. A small sparse component is solved by a folding search that uses only those rules and branches on a vertex; any other component goes to the colouring search on its complement. ADR-0051 has the routing limits.

`--svg PATH` also writes a drawing of the graph and the printed set (see "SVG drawing").

## Usage

Build and install it first: `make install` in `clique/clique-rs` (see Build).

```bash
clique graph.clq                  # DIMACS file, text or binary
clique graph.clq --threads 4      # search on 4 threads
clique --random 150 --density 90  # a seeded random graph instead of a file
clique graph.clq --time-limit 0   # no time limit
clique graph.clq --problem independent-set  # a maximum independent set
clique graph.clq --problem vertex-cover     # a minimum vertex cover
clique graph.clq --svg graph.svg            # also write a drawing
```

Exactly one of `FILE` and `--random <N>` is required.

| Option                   | Meaning                                                                                    | Default                   |
| ------------------------ | ------------------------------------------------------------------------------------------ | ------------------------- |
| `--random <N>`           | Search a random graph of N vertices (1 to 4096) instead of a file                          | none                      |
| `--density <DENSITY>`    | Edge percentage of the random graph, 0 to 100; only with `--random`                        | 50                        |
| `--seed <SEED>`          | Seed of the random graph; only with `--random`                                             | 1                         |
| `--threads <THREADS>`    | Threads to search on, 1 to 1024                                                            | the available parallelism |
| `--time-limit <SECONDS>` | Seconds before the search stops with the best set found; 0 means no limit, at most 1000000 | 60                        |
| `--problem <PROBLEM>`    | What to find: `clique`, `independent-set` or `vertex-cover`                                | `clique`                  |
| `--svg <PATH>`           | Write an SVG drawing of the graph and the printed set to PATH                              | none                      |

`--density` and `--seed` with a file are refused (exit 2), and so is a `--problem` value other than the three names (exit 2, empty stdout). A random graph is the same on every platform for the same `N`, density and seed.

Ctrl-C keeps the set. The first one stops the search as the time limit does: the best set found is made maximal, checked and printed (and the `--svg` file is written), and the program then ends by SIGINT, so a shell reports 130 and a `for` loop stops. A second Ctrl-C ends the program at once, without a set. See "Stopping a search".

## Input

Both forms of DIMACS graph are read, and the reader tells them apart by the first line.

- **Text:** `c` comment lines, one `p edge <n> <m>` (or `p col <n> <m>`) line, then one `e <u> <v>` line per edge, vertices numbered from 1. A repeated edge is allowed and counts once. A self-loop, a vertex outside `1..n`, an unknown line type or a second `p` line is an error.
- **Binary:** the format of the official DIMACS challenge files. The first line is the byte length of a text preamble (digits only), the preamble holds the `p` line, and the body is the lower triangle of the adjacency matrix. Row `i` takes floor((i + 8) / 8) bytes (row 0 has 1 byte, row 8 has 2); bit `j` of the row is the most significant bit first, and a set bit is an edge between `i` and `j` for `j < i`. Bits for `j >= i` must be zero. A short or long body, or a bit on or above the diagonal, is an error. A text file whose first line is only digits is not valid text, so the two forms cannot be confused.
- **Limit:** at most 4096 vertices. A `p` line above that is an error naming the limit. A binary preamble is capped at 1048576 bytes.
- **Edge-count warning:** the `m` of the `p` line is not trusted. If it equals neither the number of `e` lines read nor the number of distinct edges, stderr gets `Warning: header says <m> edges, read <distinct>` and the search carries on with the edges actually read. A file that repeats edges but states its `e` line count, or states its distinct count, is silent.

The whole file is read into memory before it is parsed.

## Output

stdout carries the result and nothing else (with `--svg`, also the two lines under [SVG drawing](#svg-drawing)):

```text
Graph: 125 vertices, 6963 edges
Problem: maximum clique
Size: 34 (proven optimal)
Vertices: 5 7 9 11 13 19 25 29 34 40 44 49 52 55 66 67 68 70 77 79 80 82 91 93 96 98 103 104 110 111 114 117 122 125
```

For `--problem independent-set` and `--problem vertex-cover` the second line is `Problem: maximum independent set` or `Problem: minimum vertex cover`. The 5-cycle `c5.clq` (`p edge 5 5` and the edges `e 1 2`, `e 2 3`, `e 3 4`, `e 4 5`, `e 5 1`) gives, for `clique c5.clq --problem independent-set --threads 1` and `--problem vertex-cover`:

```text
Graph: 5 vertices, 5 edges
Problem: maximum independent set
Size: 2 (proven optimal)
Vertices: 1 3
```

```text
Graph: 5 vertices, 5 edges
Problem: minimum vertex cover
Size: 3 (proven optimal)
Vertices: 2 4 5
```

The vertices are the file's own numbers (from 1), ascending, or `none` for a graph with no vertices. The set is checked against the graph's edges by code that shares nothing with the search before it is printed; a failed check prints `Error: internal check failed: result is not a valid clique` (`independent set` or `vertex cover` for the other problems) on stderr and exits 1.

stderr carries progress and diagnostics: `Random graph: n=<n> density=<d> seed=<s>` (with `--random`), `Warning: ...` (see above), `Threads: <k>`, one `Best so far: <size> at <seconds>s` line for the greedy start and for every improvement (for the two new problems, the whole-graph size at that moment: once after every component's start is made, then on each improvement; it only grows for an independent set and only shrinks for a vertex cover), `Search nodes: <count>` (for the two new problems, the sum over both engines; 0 when reduction and the starts settle everything) and `Elapsed: <seconds>s`. In a stopped run the last `Best so far` line is the size printed on stdout; a set made maximal after the stop is reported as one more improvement. A result that is not proven then gets one more line after `Elapsed`, saying why the search stopped: `Stopped at the <N>s time limit; a larger --time-limit searches longer (0: no limit).` or `Interrupted; the set is the best found so far.` A proven result prints neither. If the pool cannot be built (for example under `ulimit -u`), the search runs on one thread and stderr says `Parallel mode unavailable (<reason>); falling back to serial.` followed by `Raise the process or thread limit (ulimit -u, a container pids limit) to re-enable parallel mode.`

### Exit codes

| Code | Meaning                                                                                                     |
| ---- | ----------------------------------------------------------------------------------------------------------- |
| 0    | The result is proven optimal                                                                                |
| 1    | An input or output error (unreadable file, bad DIMACS, a failed write to stdout, an unusable or failed `--svg` path) or a failed internal check |
| 2    | A usage error (missing or conflicting arguments, a value out of range); `--help` and `--version` exit 0     |
| 3    | The time limit stopped the search: the set is the best found, not proven                                    |
| 130  | Ctrl-C stopped the search: the set is the best found, not proven; the process ends by SIGINT, not by `exit` |

## SVG drawing

`--svg PATH` writes a 1000 by 1000 drawing of the graph with the printed set highlighted. For `c5.clq` above, `clique c5.clq --threads 1 --svg c5.svg` prints:

```text
Graph: 5 vertices, 5 edges
Problem: maximum clique
Size: 2 (proven optimal)
Vertices: 4 5
Saved SVG to c5.svg
Edges drawn: 5 of 5
```

- **Layout:** the vertices sit on a ring, the printed set first starting at the top and going clockwise, then every other vertex in ascending order. Each vertex is a circle holding a `<title>` with its number from 1. Red (`#d62728`) circles are the printed set, grey the rest. A line of text at the foot of the drawing repeats the `Edges drawn` figure.
- **Colours:** for a clique, edges with both ends in the set are red and every other edge is light grey. For an independent set or a vertex cover the set marks vertices only and every edge is light grey.
- **Limit:** each colour group draws at most 2000 edges. A larger group is drawn as an even sample of its edges, so `Edges drawn: 2435 of 4473` for `clique --random 100 --density 90 --threads 1 --svg big.svg` (2000 grey, the 435 edges of the 30-clique red). Below the limit the two numbers are equal.
- **Order:** the result is printed first, then the file is written, then the two `Saved SVG` lines are printed, so they never describe a file that is not there.
- **Replacing files:** an existing file at PATH is replaced without asking, the graph file itself included (`clique c5.clq --svg c5.clq` overwrites `c5.clq` with the drawing). The drawing is written straight to PATH with no temporary file, so a write that fails part way can leave a partial file. PATH is opened like any file, so `--svg /dev/stdout` with stdout redirected to a file leaves neither intact: the drawing replaces the result lines and the `Saved SVG` lines are then written into it.
- **Errors:** only two cases are refused before the search, with nothing read and nothing created, exit 1 and empty stdout. A directory:

  ```text
  Error: cannot write SVG 'dir': it is a directory
  ```

  and a PATH whose directory does not exist, which is also what a parent that is a file, or that cannot be looked up for lack of permission, is called:

  ```text
  Error: cannot write SVG 'nodir/x.svg': directory 'nodir' does not exist
  ```

  A write failure the check did not see is found when the file is written, after the result has been printed: `Error: cannot write SVG 'ro/x.svg': Permission denied (os error 13)` on stderr. That is exit 1 even when the result was proven, and stdout still holds the result without the `Saved SVG` lines.

## What the result means

`Size: 34 (proven optimal)` means the search finished, or the best size reached the root bound. There is no machine-checkable certificate of optimality: the check proves only that the printed set is a clique of the printed size. Optimality rests on the search code and its tests against brute force and known graph families.

`Size: 45 (best found, at most 114)` means the time limit or Ctrl-C stopped the search. The set is a real clique of that size; a larger one may exist, and none is larger than the bound. For a clique the bound is the greedy colouring of the whole graph taken at the start. It is not updated as the search goes, so it does not improve with time and can stay far above the best found on a dense graph that is not finished. Exit code 3 for the time limit; for Ctrl-C the process ends by SIGINT (130 in a shell).

A stopped search prints the set it stopped on, made maximal: it adds every vertex that fits, once, in ascending order (for a clique, a vertex joined to every member; for an independent set, one joined to none; a cover is made from the independent set), so the printed set has no vertex left to add. For an independent set or a cover, each component's peeling start is extended the same way before the search begins. Nothing else changes the set: there is no local search.

The time limit counts from the start of the search, after the graph is read, the greedy start is made and the root is coloured. The limit is checked once per branch, so a run can overrun it by about one node per thread. If the greedy start already meets the bound, no search runs and the clock never starts.

### Stopping a search

A search ends early for two reasons, and stderr says which, after `Elapsed`:

```text
Stopped at the 1s time limit; a larger --time-limit searches longer (0: no limit).
Interrupted; the set is the best found so far.
```

The first is the time limit and exits 3. The second is Ctrl-C (SIGINT): the first one stops the search, the result is printed as above, and the program then ends by SIGINT, so a shell reports 130 and a loop stops. Exit 3 is the time limit alone. A second Ctrl-C ends the program at once by the same signal, with no set. `--time-limit 0` can be interrupted too, and a run that is already proven when it is stopped prints neither line and exits 0.

Five limits:

- The search checks for Ctrl-C as it goes, so the reductions, the greedy start and the colouring of the root do not stop early; a Ctrl-C there waits until the search first checks.
- In a pipeline or a command substitution Ctrl-C reaches every program and the shell. `clique ... | tee log` and `x=$(clique ...)` lose the set; `tee -i log` or `clique ... > file` keeps it. With `--svg` the file may or may not be written.
- `timeout -s INT` can signal the program twice and lose the set; `timeout --foreground -s INT` keeps it. A plain `timeout` sends SIGTERM, which is not handled.
- `clique` replaces an inherited "ignore SIGINT" (a background job in a script), so such a job is stopped by Ctrl-C too.
- After the search has ended, one Ctrl-C changes nothing and a second one ends the program, so a drawing being written can be cut short.

### Independent set and vertex cover

An independent set that is not proven reads `Size: <k> (best found, at most <bound>)`, as a clique does. A vertex cover that is not proven reads `Size: <k> (best found, at least <bound>)`: the cover cannot be smaller than the bound, which is the vertex count minus the independent set's bound. Both exit 3 at the time limit; after Ctrl-C the process ends by SIGINT (130 in a shell). The bound adds up three things: the vertices reduction settled, each proven component's size, and each unproven component's root colouring bound. For example, on a graph that does not finish:

```text
clique --random 300 --density 3 --threads 4 --time-limit 2 --problem independent-set
Size: 99 (best found, at most 149)         (exit 3)
clique --random 300 --density 3 --threads 4 --time-limit 2 --problem vertex-cover
Size: 201 (best found, at least 151)       (exit 3)
```

Components are settled in ascending vertex count, so a stop keeps every component settled before it as proven and leaves unproven the component it reached and every later one whose start does not meet its bound. The clock starts once, after reduction and the starts, and only if some component still needs an engine; if reduction and the peeling starts settle every component, no clock starts and `Search nodes` is 0.

### Ties

With more than one thread, the size of a proven answer is the same on every run, but which maximum clique is printed may differ, and so may `Search nodes`. `--threads 1` prints the same set on every run when the search finishes inside the limit; its stdout is then the same byte for byte.

For an independent set or a cover, a component settled by reduction or by folding gives the same set and the same node count at every thread count. Only a component that goes to the colouring search can differ between runs above one thread, as above.

## Benchmarks

Two sources of standard test graphs:

- Binary DIMACS clique files: `https://archive.dimacs.rutgers.edu/pub/challenge/graph/benchmarks/clique/`
- `C125.9` as text: `https://raw.githubusercontent.com/dynaroars/npbench/master/instances/clique/Additional_cliques/C125.9.clq`

`C125.9` (125 vertices, 6963 edges) is proven optimal at size 34 in well under a second on 4 threads. A 300-vertex random graph at 90% density (`clique --random 300 --density 90 --threads 4 --time-limit 2`) is not finished in that time and exits 3 with `best found`.

### Independent set and vertex cover

Measured on `claude` (48 threads unless stated, release build of this PR, load average 1.4 before the first run, one run each except the 300-vertex cubic row):

| Graph | Result | Time |
| ----- | ------ | ---- |
| `--random 300 --density 2` | 124, proven | 0.46 s |
| 17x17 torus | 136, proven | 0.02 s |
| random cubic, 200 vertices | 90, proven | 0.01 s |
| random cubic, 350 vertices | 156, proven | 1.77 s |
| `--random 300 --density 3` | 100, at most 149, not proven in 60 s (exit 3) | 60 s |
| random cubic, 300 vertices, 48 threads | 134, proven | 0.27 to 0.29 s (three runs) |
| random cubic, 300 vertices, 1 thread | 134, proven | 3.12 to 3.15 s (three runs) |

48 threads are about 11 times as fast as one on the cubic graph of 300 vertices. The torus graph is a 17 by 17 grid with wraparound.

The random cubic graphs are built from a seeded SplitMix64 stream with seed 1: three stubs per vertex, in vertex order, shuffled by Fisher-Yates from the last index down with `j` equal to the next output modulo `(i + 1)`, then paired in order; a pairing with a loop or a repeated edge is redrawn from the same stream. No such graph is stored in the repository.

A graph of 300 vertices with average degree between about 6.5 and 60 is expected to stay unproven within the default limit, as the `--density 3` row does.

`cargo bench` in `clique-rs/` runs the Criterion benchmark of the search.

## Build

```bash
cd clique-rs
make clique   # cargo build --release (binary in target/release/clique)
make install  # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/clique
make lint     # cargo fmt --check + clippy
make test     # lint + cargo test
```

See `clique-rs/CLAUDE.md` for the module layout and the rules an edit must keep, [ADR-0050](../docs/adr/0050-clique-bitset-branch-and-bound.md) for why the colouring search is built this way, and [ADR-0051](../docs/adr/0051-clique-folding-for-sparse-components.md) for the reduction and folding engine.
