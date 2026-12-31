"""Measure the ways to find a largest clique. Evidence for clique/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 clique.py > clique.txt, on a quiet machine. Short run: --quick.

The ways are plain Python in one thread, so their times compare with each other.
They do not compare with the times of clique-rs, which is compiled Rust and uses
all the threads of the machine.

All ways hold a set of vertices as the bits of one whole number. All start with
no clique known. A way that takes too long is stopped. It then gives the largest
clique that it found, and nothing is proven.

The ways:
  every group       look at all 2^n groups of the n vertices.
  Bron-Kerbosch     grow a clique by one vertex that is joined to all of it,
                    and remember the vertices that were tried. No pivot vertex.
  B-K with a bound  the same, but stop if size + candidates <= best.
  colours           colour the candidates greedily. A clique takes at most one
                    vertex of each colour. Stop if size + colour <= best.
"""

import argparse
import datetime
import json
import os
import platform
import random
import resource
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from itertools import combinations
from pathlib import Path
from typing import NamedTuple

PROGRAM = (
    Path(__file__).resolve().parents[4]
    / "clique"
    / "clique-rs"
    / "target"
    / "release"
    / "clique"
)
MAX_LOAD = 4.0
# On many machines /tmp is memory, and a file must be read from a real disk.
ON_DISK = Path("/var/tmp")
# The file that the program reads, in the folder that it starts in.
GRAPH_FILE = "graph.clq"
# Keller's dice: the largest clique for n letters. These are known values.
KELLER = {2: 2, 3: 5, 4: 12, 5: 28, 6: 60}
SEEDS = [1, 2, 3]
# The sizes of the random graphs. A way goes to the next size only if the last
# one took at most STEP_SECONDS.
SIZES = {
    50: [16, 20, 22, 50, 100, 150, 200, 300],
    90: [16, 20, 22, 30, 40, 60, 80, 100, 125, 150],
}
QUICK_SIZES = {50: [16, 50, 100], 90: [16, 30, 60]}
# Every group is not tried above this number of vertices.
MOST_FOR_EVERY_GROUP = 22
STEP_SECONDS = 0.5
QUICK_STEP_SECONDS = 0.2
# A run on a random graph is stopped after this time.
RUN_LIMIT = 5
QUICK_RUN_LIMIT = 2
# A run on a graph of Keller's dice is stopped after this time.
KELLER_LIMIT = 20
# A run that takes longer than this is made once, not three times.
ONCE_ABOVE = 2.0
# The time limit of clique-rs, in seconds, for each number of letters.
PROGRAM_LIMITS = {4: 60, 5: 10, 6: 60}
QUICK_PROGRAM_LIMIT = 5

Graph = list[int]


# The graphs. A graph is one whole number for each vertex: bit u of graph[v] is
# set if u and v are joined.


def random_graph(n: int, density: int, seed: int) -> Graph:
    """Each pair is joined with a probability of density percent."""
    rng = random.Random(f"{n},{density},{seed}")
    graph = [0] * n
    for u, v in combinations(range(n), 2):
        if rng.random() * 100 < density:
            graph[u] |= 1 << v
            graph[v] |= 1 << u
    return graph


def keller_graph(letters: int) -> Graph:
    """Words of letters 0..3. Two words are joined if they differ in two places
    or more, and in one place or more the difference is 2 modulo 4."""
    n = 4**letters

    def joined(difference: int) -> bool:
        # The difference of two words, letter by letter, modulo 4.
        digits = [(difference >> (2 * i)) & 3 for i in range(letters)]
        return sum(d != 0 for d in digits) >= 2 and 2 in digits

    # The neighbours of the word 0...0. The neighbours of any other word are the
    # same words with that word added to each, letter by letter.
    graph = [sum(1 << d for d in range(n) if joined(d))]
    for i in range(letters):
        step = 4**i
        # The words whose letter i is 3.
        threes = sum(1 << w for w in range(n) if (w // step) % 4 == 3)
        rest = (1 << n) - 1 ^ threes
        # Add 1 to letter i of every neighbour: 3 becomes 0, the others go up.
        for _ in range(3 * step):
            row = graph[-step]
            graph.append((row & rest) << step | (row & threes) >> (3 * step))
    return graph


def make_graph(kind: str, n: int, density: int, seed: int) -> Graph:
    return keller_graph(n) if kind == "keller" else random_graph(n, density, seed)


def edges(graph: Graph) -> int:
    return sum(row.bit_count() for row in graph) // 2


def members(group: int) -> list[int]:
    return [v for v, bit in enumerate(reversed(bin(group)[2:])) if bit == "1"]


def is_clique(graph: Graph, vertices: list[int]) -> bool:
    return all(graph[u] >> v & 1 for u, v in combinations(vertices, 2))


# The ways.


class Stopped(Exception):
    pass


class Search:
    """What a way has found so far, and what it has done."""

    def __init__(self, graph: Graph, limit: float) -> None:
        self.graph = graph
        self.deadline = time.perf_counter() + limit
        self.best = 0
        self.size = 0
        self.groups = 0

    def look(self) -> None:
        """Count one group. Read the clock only now and then."""
        self.groups += 1
        if not self.groups & 1023 and time.perf_counter() > self.deadline:
            raise Stopped

    def found(self, group: int, size: int) -> None:
        if size > self.size:
            self.best, self.size = group, size


def every_group(search: Search) -> None:
    graph = search.graph
    for group in range(1 << len(graph)):
        search.look()
        size = group.bit_count()
        if size <= search.size:
            continue
        rest = group
        while rest:
            low = rest & -rest
            if group & ~graph[low.bit_length() - 1] != low:
                break
            rest ^= low
        else:
            search.found(group, size)


def bron_kerbosch(search: Search, bound: bool) -> None:
    graph = search.graph

    def grow(clique: int, size: int, candidates: int, tried: int) -> None:
        search.look()
        if not candidates and not tried:
            search.found(clique, size)
        while candidates:
            if bound and size + candidates.bit_count() <= search.size:
                return
            low = candidates & -candidates
            row = graph[low.bit_length() - 1]
            grow(clique | low, size + 1, candidates & row, tried & row)
            candidates ^= low
            tried |= low

    grow(0, 0, (1 << len(graph)) - 1, 0)


def plain(search: Search) -> None:
    bron_kerbosch(search, bound=False)


def bounded(search: Search) -> None:
    bron_kerbosch(search, bound=True)


def colour(graph: Graph, candidates: int) -> list[tuple[int, int]]:
    """(vertex, colour), one colour class after the other."""
    order = []
    number = 0
    while candidates:
        number += 1
        free = candidates
        while free:
            low = free & -free
            v = low.bit_length() - 1
            order.append((v, number))
            candidates ^= low
            free &= ~graph[v] & ~low
    return order


def colours(search: Search) -> None:
    graph = search.graph

    def grow(clique: int, size: int, candidates: int) -> None:
        search.look()
        if not candidates:
            search.found(clique, size)
            return
        for v, number in reversed(colour(graph, candidates)):
            if size + number <= search.size:
                return
            grow(clique | 1 << v, size + 1, candidates & graph[v])
            candidates &= ~(1 << v)

    grow(0, 0, (1 << len(graph)) - 1)


WAYS: dict[str, Callable[[Search], None]] = {
    "every group": every_group,
    "Bron-Kerbosch": plain,
    "B-K with a bound": bounded,
    "colours": colours,
}

# The setting: in which order the vertices are numbered.
ORDERS = ["as given", "core first"]
# The order that each way uses. The order does not matter to "every group"; the
# others all get the same one, so that their counts can be compared.
ORDER_OF = {
    "every group": "as given",
    "Bron-Kerbosch": "core first",
    "B-K with a bound": "core first",
    "colours": "core first",
}


def core_first(graph: Graph) -> list[int]:
    """Remove a vertex of least degree, again and again. The last one removed
    gets number 0. This is the order of clique-rs (M7 in clique/REFERENCE.md)."""
    degree = {v: row.bit_count() for v, row in enumerate(graph)}
    removed = []
    while degree:
        v = min(degree, key=lambda u: (degree[u], u))
        removed.append(v)
        del degree[v]
        for u in members(graph[v]):
            if u in degree:
                degree[u] -= 1
    return removed[::-1]


def renumber(graph: Graph, old: list[int]) -> Graph:
    """Vertex i of the result is vertex old[i] of the graph."""
    new = {v: i for i, v in enumerate(old)}
    return [sum(1 << new[u] for u in members(graph[v])) for v in old]


# One timed run. It has a process to itself.


def peak_mib() -> float:
    """Peak memory of this process, Python itself included."""
    status = Path("/proc/self/status")
    if status.exists():
        # ru_maxrss on Linux can carry the parent's peak into the child.
        for line in status.read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) / 1024
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024 if sys.platform == "darwin" else 1024)


def one_run(way: str, order: str, graph: Graph, limit: float) -> dict:
    """Time the numbering and the search. The graph is made before."""
    start = time.perf_counter()
    old = core_first(graph) if order == "core first" else list(range(len(graph)))
    search = Search(
        renumber(graph, old) if order == "core first" else graph,
        limit,
    )
    stopped = False
    try:
        WAYS[way](search)
    except Stopped:
        stopped = True
    seconds = time.perf_counter() - start
    return {
        "seconds": seconds,
        "peak": peak_mib(),
        "clique": sorted(old[v] for v in members(search.best)),
        "stopped": stopped,
        "groups": search.groups,
    }


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


class Answers:
    """The largest clique of each graph, as all runs must agree on it."""

    def __init__(self) -> None:
        self.proven: dict[str, int] = {f"keller {n}": w for n, w in KELLER.items()}
        self.seen: dict[str, int] = {}
        self.cliques = 0

    def take(
        self,
        name: str,
        graph: Graph,
        clique: list[int],
        stopped: bool,
    ) -> None:
        check(len(set(clique)) == len(clique), f"{name}: a vertex twice")
        check(is_clique(graph, clique), f"{name}: {clique} is not a clique")
        self.cliques += 1
        size = len(clique)
        self.seen[name] = max(size, self.seen.get(name, 0))
        if not stopped:
            right = self.proven.setdefault(name, size)
            check(size == right, f"{name}: a clique of {size}, not {right}")
        if name in self.proven:
            check(
                self.seen[name] <= self.proven[name],
                f"{name}: a clique of {self.seen[name]}, over {self.proven[name]}",
            )


# The measurement.


class Wanted(NamedTuple):
    """Which graph `make_graph` makes. The last two matter for random graphs only."""

    kind: str
    n: int
    density: int = 0
    seed: int = 0


def fresh_run(way: str, order: str, wanted: Wanted, limit: int) -> dict:
    program = str(Path(__file__).resolve())
    command = [sys.executable, program, "--run", way, order]
    command += [str(value) for value in (*wanted, limit)]
    child = subprocess.run(command, check=False, capture_output=True, text=True)
    check(child.returncode == 0, f"run {way} {wanted} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timed_runs(
    way: str, order: str, wanted: Wanted, limit: int, answers: Answers
) -> dict:
    """Three runs, but only one if it is stopped or slow. Gives the median."""
    kind, n, density, seed = wanted
    name = f"keller {n}" if kind == "keller" else f"random {n} {density} {seed}"
    graph = make_graph(*wanted)
    runs = [fresh_run(way, order, wanted, limit)]
    if not runs[0]["stopped"] and runs[0]["seconds"] <= ONCE_ABOVE:
        runs += [fresh_run(way, order, wanted, limit) for _ in range(2)]
    for run in runs:
        answers.take(name, graph, run["clique"], run["stopped"])
    return {
        "seconds": statistics.median(run["seconds"] for run in runs),
        "peak": statistics.median(run["peak"] for run in runs),
        "groups": int(statistics.median(run["groups"] for run in runs)),
        "size": len(runs[0]["clique"]),
        "stopped": any(run["stopped"] for run in runs),
    }


RANDOM_ROW = "{:<8}{:<7}{:<20}{:<13}{:>16}{:>12}{:>10}  {}"


def random_row(
    way: str, n: int, density: int, limit: int, answers: Answers
) -> tuple[float, bool]:
    """Print the median over the seeds. Say how long it took."""
    results = [
        timed_runs(
            way, ORDER_OF[way], Wanted("random", n, density, seed), limit, answers
        )
        for seed in SEEDS
    ]
    seconds = statistics.median(r["seconds"] for r in results)
    stopped = sum(r["stopped"] for r in results)
    print(
        RANDOM_ROW.format(
            f"{density}",
            n,
            way,
            "/".join(str(r["size"]) for r in results),
            f"{int(statistics.median(r['groups'] for r in results)):,}",
            f"{seconds:.6f}",
            f"{statistics.median(r['peak'] for r in results):.1f}",
            f"{stopped} of {len(results)} stopped" if stopped else "proven",
        ),
        flush=True,
    )
    return seconds, stopped > 0


def measure_random(quick: bool, answers: Answers) -> None:
    sizes = QUICK_SIZES if quick else SIZES
    step = QUICK_STEP_SECONDS if quick else STEP_SECONDS
    limit = QUICK_RUN_LIMIT if quick else RUN_LIMIT
    print("Random graphs. Each pair is joined with the probability 'density'.")
    print(f"Seeds {SEEDS}: the same three graphs for all ways. Medians of the seeds.")
    print("'groups' counts the groups that the way looked at.")
    print(f"A way goes to the next size only if this one took at most {step} s.")
    print(f"A run is stopped after {limit} s. Then its clique is not proven.")
    print()
    print(
        RANDOM_ROW.format(
            "density",
            "n",
            "way",
            "clique",
            "groups",
            "median s",
            "peak MiB",
            "result",
        )
    )
    largest = {}
    for density, ladder in sizes.items():
        going = list(WAYS)
        for n in ladder:
            for way in list(going):
                if way == "every group" and n > MOST_FOR_EVERY_GROUP:
                    going.remove(way)
                    continue
                seconds, stopped = random_row(way, n, density, limit, answers)
                if not stopped:
                    largest[density, way] = n, seconds
                if stopped or seconds > step:
                    going.remove(way)
    print()
    print("The largest size that each way proved here:")
    for (density, way), (n, seconds) in sorted(largest.items()):
        print(f"  density {density}, {way:<18} n = {n:<4} in {seconds:.3f} s")
    print()


def measure_setting(quick: bool, answers: Answers) -> None:
    graphs = (
        [(50, 60), (90, 40)] if quick else [(50, 150), (90, 60), (50, 200), (90, 80)]
    )
    limit = QUICK_RUN_LIMIT if quick else RUN_LIMIT
    print("The setting: the order of the vertices. 'core first' is the order of")
    print("clique-rs: it removes a vertex of least degree, again and again, and")
    print("numbers the last one removed first. Seed 1. The time includes the order.")
    print()
    row = "{:<8}{:<7}{:<20}{:<13}{:>16}{:>12}  {}"
    print(row.format("density", "n", "way", "order", "groups", "median s", "result"))
    for index, (density, n) in enumerate(graphs):
        # The slower way is compared on the two small graphs only.
        for way in ["B-K with a bound", "colours"] if index < 2 else ["colours"]:
            for order in ORDERS:
                wanted = Wanted("random", n, density, seed=1)
                r = timed_runs(way, order, wanted, limit, answers)
                print(
                    row.format(
                        density,
                        n,
                        way,
                        order,
                        f"{r['groups']:,}",
                        f"{r['seconds']:.6f}",
                        "stopped" if r["stopped"] else "proven",
                    ),
                    flush=True,
                )
    print("Used in the tables: " + ", ".join(f"{w}: {o}" for w, o in ORDER_OF.items()))
    print()


def measure_keller(quick: bool, answers: Answers) -> None:
    limit = QUICK_RUN_LIMIT if quick else KELLER_LIMIT
    print("The graphs of Keller's dice: the words of n letters 0..3. Two words are")
    print("joined if they differ in two places or more, and in one place or more")
    print(f"the difference is 2 modulo 4. A run is stopped after {limit} s.")
    print()
    for n in (2, 3, 4, 5):
        graph = keller_graph(n)
        print(
            f"  n = {n}: {len(graph)} vertices, {edges(graph):,} edges, "
            f"each vertex has {graph[0].bit_count()} neighbours, "
            f"known largest clique {KELLER[n]}"
        )
    print()
    row = "{:<4}{:<20}{:>8}{:>18}{:>12}{:>10}  {}"
    print(row.format("n", "way", "clique", "groups", "median s", "peak MiB", "result"))
    for n in (2, 3, 4) if quick else (2, 3, 4, 5):
        for way in WAYS:
            if way == "every group" and 4**n > MOST_FOR_EVERY_GROUP:
                continue
            r = timed_runs(way, ORDER_OF[way], Wanted("keller", n), limit, answers)
            print(
                row.format(
                    n,
                    way,
                    r["size"],
                    f"{r['groups']:,}",
                    f"{r['seconds']:.6f}",
                    f"{r['peak']:.1f}",
                    "stopped, best found" if r["stopped"] else "proven",
                ),
                flush=True,
            )
    print("Every group is not tried for n = 3 and more: 4^3 = 64 vertices give 2^64")
    print("groups.")
    print()


# The project's own program.


def write_dimacs(graph: Graph, path: Path) -> None:
    """One 'p edge <n> <m>' line, then one 'e <u> <v>' line for each edge.
    Vertices are numbered from 1."""
    with path.open("w") as out:
        out.write(f"p edge {len(graph)} {edges(graph)}\n")
        for u, row in enumerate(graph):
            out.writelines(f"e {u + 1} {v + 1}\n" for v in members(row) if v > u)


def field(text: str, name: str) -> str:
    for line in text.splitlines():
        if line.startswith(f"{name}:"):
            return line.split(":", 1)[1].strip()
    raise CheckFailed(f"clique-rs printed no '{name}:' line:\n{text}")


def program_run(folder: Path, limit: int) -> dict:
    command = [str(PROGRAM), GRAPH_FILE, "--time-limit", str(limit)]
    start = time.perf_counter()
    child = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        cwd=folder,
        stdin=subprocess.DEVNULL,
    )
    seconds = time.perf_counter() - start
    # Exit 3: the time limit stopped the search.
    check(child.returncode in (0, 3), f"clique-rs failed:\n{child.stderr}")
    size = field(child.stdout, "Size")
    return {
        "seconds": seconds,
        "size": size,
        "clique": [int(v) - 1 for v in field(child.stdout, "Vertices").split()],
        "stopped": child.returncode == 3,
        "threads": field(child.stderr, "Threads"),
    }


def measure_one_file(
    name: str, graph: Graph, folder: Path, limit: int, answers: Answers
) -> None:
    write_dimacs(graph, folder / GRAPH_FILE)
    runs = [program_run(folder, limit)]
    if not runs[0]["stopped"] and runs[0]["seconds"] <= ONCE_ABOVE:
        runs += [program_run(folder, limit) for _ in range(2)]
    for run in runs:
        answers.take(name, graph, run["clique"], run["stopped"])
        check(
            run["size"].split()[0] == str(len(run["clique"])),
            f"{name}: clique-rs says {run['size']} and prints {len(run['clique'])}",
        )
    size = (folder / GRAPH_FILE).stat().st_size
    print(
        f"  {name:<18}{len(graph):>6} vertices  file {size / 1e6:>7.2f} MB  "
        f"threads {runs[0]['threads']}  "
        f"median {statistics.median(r['seconds'] for r in runs):.3f} s of "
        f"{len(runs)} run(s)  Size: {runs[0]['size']}",
        flush=True,
    )


def measure_program(quick: bool, answers: Answers) -> None:
    print("The project's program, clique-rs, on the same graphs as DIMACS files:")
    print("a line 'p edge <n> <m>', then a line 'e <u> <v>' for each edge, from 1.")
    if not PROGRAM.exists():
        print("THIS CHECK DID NOT RUN: there is no binary of clique-rs.")
        print("Build it: make clique, in clique/clique-rs.")
        print()
        return
    limits = {n: QUICK_PROGRAM_LIMIT if quick else t for n, t in PROGRAM_LIMITS.items()}
    print(f"Time limits for n = 4, 5, 6: {list(limits.values())} s. The time is that")
    print("of the whole process, with the reading of the file.")
    with tempfile.TemporaryDirectory(dir=ON_DISK) as name:
        folder = Path(name)
        density, n = (90, 60) if quick else (90, 100)
        graph = random_graph(n, density, 1)
        measure_one_file(f"random {n} {density} 1", graph, folder, limits[4], answers)
        for letters in (4,) if quick else (4, 5, 6):
            measure_one_file(
                f"keller {letters}",
                keller_graph(letters),
                folder,
                limits[letters],
                answers,
            )
    print(f"Known largest cliques of Keller's graphs for n = 6: {KELLER[6]} (from")
    print("the literature, not proven here).")
    print()


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to find a largest clique" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")
    print("The ways are plain Python in one thread. Their times compare with each")
    print("other, not with clique-rs, which is Rust and uses many threads.")
    print("Each timed run has its own process. A time is the median of three runs,")
    print(f"or of one run if it is stopped or takes over {ONCE_ABOVE:.0f} s.")
    print()


def child_run(args: list[str]) -> None:
    way, order, kind, n, density, seed, limit = args
    graph = make_graph(kind, int(n), int(density), int(seed))
    print(json.dumps(one_run(way, order, graph, int(limit))))


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to find a clique.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=7, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.run:
        child_run(args.run)
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    answers = Answers()
    try:
        measure_setting(args.quick, answers)
        measure_random(args.quick, answers)
        measure_keller(args.quick, answers)
        measure_program(args.quick, answers)
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print(f"Checked: {answers.cliques:,} answers. In each, all pairs of the printed")
    print("vertices are joined. All proven answers for one graph have one size, no")
    print("stopped run is above it, and the Keller graphs for n = 2 to 5 agree with")
    print("the known values 2, 5, 12, 28 where proven.")
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
