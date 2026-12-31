# clique

[![clique-rs](https://github.com/brujack/math/actions/workflows/clique-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/clique-rs.yml)
![rust](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/clique/rust.json)

Cover a floor with square tiles, all of one size, without gaps. You may shift the rows as you like. Try to do it so that no two tiles share a whole side.

You cannot. Shift this row and that one, and somewhere two tiles stand side by side, edge to edge.

Now fill a room with equal cube-shaped boxes. Again there will be two that share a whole face. In 1930 Ott-Heinrich Keller made the guess that it is always so: in the plane, in space, and in every dimension beyond, where nobody can picture a box any more [[1](#references), [2](#references)].

In 1940 Oskar Perron proved it up to dimension 6 [[3](#references), [4](#references)]. And there it stopped. What happens in dimension 7? For almost 80 years nobody knew. How do you look for boxes in a room that you cannot enter?

In 1990 two mathematicians, Corrádi and Szabó, found a way in [[5](#references)]. They turned the room into a game that one can play with dice.

**What you need:** no formulas; patience and a pencil, about grade 9. The proofs of the rules are folded or in the reference.

It is part of the [math repository](../README.md). If you only want to run the program, go to [How to run it](#how-to-run-it).

## What it computes

Give the program a list of who goes with whom, and it finds the largest group in which everybody goes with everybody. It says `proven optimal` when there is surely no larger one, and `best found, at most ...` when its time is over before it knows. This is the question behind the dice. (It answers [two related questions](REFERENCE.md#usage) too.)

## How it works

### The dice

In the game, a die has as many coloured spots as there are dimensions; [Marijn Heule's page](https://www.cs.cmu.edu/~mheule/Keller/) shows them. So for the plane a die shows two spots, a first one and a second one. Each spot has one of four colours, and the colours come in two pairs of opposites: red and green, black and white. Two dice go together when they differ in at least two spots, and if also in at least one spot their colours are opposites.

```text
die 1:  (red)   (black)
die 2:  (green) (white)
die 3:  (green) (black)
```

**Try it first:** do die 1 and die 2 go together? And die 1 and die 3?

<details>
<summary>The answer</summary>

Die 1 and die 2 go together: they differ in both spots, and red is the opposite of green. Die 1 and die 3 do not: they differ in one spot only.

</details>

There are 4 · 4 = 16 such dice for the plane, 64 for space, and 16,384 for dimension 7. And now comes the clever step of Corrádi and Szabó, which you must take here on their word: if you can find 2^n dice in dimension n that all go together, every one with every other, then there is a way to fill the space without two boxes sharing a face. For the plane you need 4 such dice. For space 8. For dimension 7 you need 128. 

It works the other way round too, but there is a catch. The game may be played with more colours, always in pairs of opposites. Four colours may be enough to find such dice, and then Keller is wrong. To show that he is right, you must also rule them out with more colours.

So nobody had to enter the room any more. One only had to find 128 dice. Or to be sure that there are none.

### Everybody knows everybody

Draw a dot for each die, and a line between any two that go together. You may also think of a party: the dots are guests, and a line means that two of them know each other. Then the question is: what is the largest group in which everybody knows everybody? It is called the largest clique, and it is the question of our program.

**Try it first:** seven guests are at a party. Find the largest group.

| Guest | knows      |
| ----- | ---------- |
| A     | B, C, D, F |
| B     | A, D, E, G |
| C     | A, E, F    |
| D     | A, B, E, G |
| E     | B, C, D, G |
| F     | A, C, G    |
| G     | B, D, E, F |

<details>
<summary>The answer</summary>

B, D, E and G: each of them knows the other three. No five guests all know each other. A knows four people, and yet A sits in no group larger than three.

</details>

## Ways to solve it

### Try every group

Each die is in the group or not. So for the plane 16 dice make 2 · 2 · … · 2 = 65,536 groups. That is quickly done, and the largest group has 2 dice, and you need 4. With these dice, Keller stands. For space there are 64 dice, and the number of groups has twenty digits. Our small program needs about a second to try every group of 22 guests, and each further guest doubles the work. That door is shut.

### Let the group grow

So do not take groups as they come. Begin with one die. Only those that go with it may join. Take one of them: now only those that go with both. The circle of candidates gets smaller with every step, and when it is empty, the group is complete.

**Try it first:** your best group so far has 8. You have a group of 4, and only 3 candidates are left. Do you go on?

<details>
<summary>The answer</summary>

No. 4 + 3 = 7, and you already have 8.

</details>

For the dice of space, this way looks at 14,833 groups, and at 5,390 with that bit of counting. Then comes dimension 4, with 256 dice. After 20 seconds and more than 29 million groups it has still not finished, with the counting or without.

### Paint the guests

Suppose that 20 candidates are left and you need 5 more. You cannot give up: 20 is far more than 5. But look at them again.

**Try it first:** five guests sit in a ring, and each knows only the two neighbours. Paint them, so that two who know each other never get the same colour. How many colours do you need? And what does that say about the largest group?

<details>
<summary>The answer</summary>

Three: guests 1 and 3 get the first colour, 2 and 4 the second, 5 the third. In a group everybody knows everybody, so no two in it have the same colour. So no group is larger than 3. (In truth the largest has 2. The colours give a limit, not the answer.)

</details>

Paint the 20 candidates in the same way. This paint has nothing to do with the spots on the dice. If you get by with three colours, you can stop at once: at most three more can come in, and not five.

You have not tried a single one of the 20. You know that it is hopeless, and you know why.

<details>
<summary>The two rules behind it (M3 and M5)</summary>

[M3](REFERENCE.md#identities-the-program-rests-on): if the candidates can be painted with k colours so that no two of one colour know each other, then at most k of them can be in one group.

[M5](REFERENCE.md#identities-the-program-rests-on): paint the candidates one colour after the other and list them in that order. Take the size of your group and add the colour number of a candidate. If that is not more than your best, leave out this candidate and all before it in the list, whose numbers are not larger.

</details>

This is the way of our program [[7](#references)]. The older way of growing groups is that of Bron and Kerbosch [[6](#references)]. Look at how many groups each way had to touch.

| Dice for    | Dice | Every group | Let the group grow | Grow and count heads |    Paint them |
| ----------- | ---: | ----------: | -----------------: | -------------------: | ------------: |
| the plane   |   16 |      65,536 |                 57 |                   40 |            10 |
| space       |   64 |   not tried |             14,833 |                5,390 |           335 |
| dimension 4 |  256 |   not tried |         unfinished |           unfinished |       748,344 |

Small Python programs, stopped after 20 seconds; [Our results](#how-the-ways-were-measured) has the rest.

### The dice, dimension by dimension

Now our program takes the dice. In dimensions 2, 3 and 4 it proves it: 2 of the 4 that you need, 5 of the 8, 12 of the 16. In dimension 5 it finds 28 of the 32. After 10 seconds it can only say that there are `at most 256`, and that settles nothing; others have proven that 28 is all [[8](#references)].

Dimension 6 has 4,096 dice, and that is exactly as many as our program takes. After 60 seconds it has 51 and cannot say whether there are more. There are: 60 of the 64 [[8](#references)]. Dimension 7, with its 16,384 dice, is out of its reach.

Always a few are missing. It looks as if Keller was right.

Then, in 1992, Jeffrey Lagarias and Peter Shor laid 1,024 dice on the table, in dimension 10, and every one went with every other [[2](#references)]. There is a way to fill ten-dimensional space without two boxes sharing a whole face. Keller's guess was false.

And where it is false once, it is false in every dimension above [[3](#references)]. So how far down does it go? Ten years later the answer came down to dimension 8: in 2002 John Mackey found all 256 [[9](#references)].

Up to 6 Keller is right, from 8 on he is wrong. Only the 7 was left.

### What do you show?

You can show somebody 256 dice. You can lay them on the table. But if there are no 128 dice, what do you show?

In 2019 Joshua Brakensiek, Marijn Heule, John Mackey and David Narváez let computers search dimension 7, with dice of up to twelve colours, which is known to be enough, and the computers came back with nothing [[3](#references)]. That is not worth much by itself: maybe they had looked badly. So they had written down, for every place where they did not look, why nothing can be there. That list is the proof. For the twelve colours it takes 224 gigabytes. Other programs checked it, the main part with one that was itself proved correct, and found no gap.

There are no 128 dice. In dimension 7 Keller was right.

Nobody has ever stood in that room. But wherever the computers did not look, a reason is written down.

## How this program does it

The program keeps, for every guest, one row of bits: whom that guest knows. "The candidates who also know this one" is then a single sweep over two rows. It first puts the guests in order, finds one large group quickly, and grows groups with the colour rule, on all processor cores. A time limit or Ctrl-C stops it with the best group found. Before it prints a group, a separate piece of code checks that everybody in it knows everybody.

For the two related questions (the largest group of strangers, and the fewest guests who are part of every acquaintance) it first removes the easy guests, those with at most two acquaintances, by rules that lose nothing ([the rules](REFERENCE.md#identities-the-program-rests-on)).

### From math to code

The table shows where each step of the mathematics stands in the program, with paths relative to this directory. The rules M1 to M9 are in [the mathematics in full](REFERENCE.md#the-mathematics-in-full).

<details>
<summary>The table, for readers of code</summary>

| Step | Mathematics | Rust |
| ---- | ----------- | ---- |
| Graph as adjacency bit rows | N(v) as W words per vertex | `clique-rs/src/graph.rs:Graph` |
| Complement | Ḡ, M1 | `clique-rs/src/graph.rs:Graph::complement` |
| Seeded random graph | each pair an edge with probability density/100 | `clique-rs/src/random.rs:random_graph` |
| Random stream | SplitMix64 (Steele, Lea and Flood) | `clique-rs/src/random.rs:SplitMix64::next_u64` |
| Degeneracy order | M7 | `clique-rs/src/search.rs:Relabelled::new` |
| Greedy clique start | lowest candidate, keep its neighbours, repeat | `clique-rs/src/search.rs:greedy_seed` |
| Greedy colouring | classes of an independent set, M3 and M5 | `clique-rs/src/bound.rs:colour` |
| Root bound | ω(G) ≤ colours used, M6 | `clique-rs/src/search.rs:colour_root` |
| Prune test | \|R\| + c_i > best, M5 | `clique-rs/src/search.rs:admits` |
| Branch enumeration | subproblems i = p down to 1, M4 | `clique-rs/src/search.rs:run_coloured` |
| Search skipped | seed already equals the bound | `clique-rs/src/search.rs:skips_search` |
| Proof of optimality | M6 | `clique-rs/src/search.rs:is_proven` |
| Parallel root level | subproblems of the root as tasks | `clique-rs/src/parallel.rs:first_level` |
| Parallel second level | subproblems one level down | `clique-rs/src/parallel.rs:second_level` |
| Child candidate set | P_i = N(v_i) ∩ {v₁ … v_{i−1}} | `clique-rs/src/parallel.rs:child_set` |
| Take rule | deg ≤ 1, or deg 2 with adjacent neighbours, M8 | `clique-rs/src/reduce.rs:Work::apply` |
| Fold rule | deg 2 with non-adjacent neighbours, M8 | `clique-rs/src/reduce.rs:Work::fold` |
| Lifting a set | undo takes and folds, M8 | `clique-rs/src/reduce.rs:Work::lift` |
| Components | sum over pieces, M8 | `clique-rs/src/reduce.rs:Work::components` |
| Peeling start | greedy independent set from reduction and deletion | `clique-rs/src/reduce.rs:peel` |
| Branch rule | max(α(G − v), 1 + α(G − N[v])), M8 | `clique-rs/src/fold.rs:Run::branch` |
| Branch result | the larger side, ties to the side holding v | `clique-rs/src/fold.rs:pick` |
| Engine choice | thresholds on n and m | `clique-rs/src/problem.rs:route` |
| Independent set driver | reduce, split, solve each piece, sum sizes and bounds, M9 | `clique-rs/src/problem.rs:independent_set` |
| Cover from independent set | τ = n − α, M2 | `clique-rs/src/problem.rs:cover_of` |
| Maximal extension | add every vertex that fits | `clique-rs/src/extend.rs:extend` |
| Output check, clique | the set has the stated size and is pairwise adjacent | `clique-rs/src/check.rs:is_clique` |
| Output check, independent set | the set has the stated size and no two members adjacent | `clique-rs/src/check.rs:is_independent_set` |
| Output check, cover | the set has the stated size and touches every edge | `clique-rs/src/check.rs:is_vertex_cover` |

</details>

## Outside work

### References

1. O.-H. Keller, "Über die lückenlose Erfüllung des Raumes mit Würfeln", _J. Reine Angew. Math._ 163 (1930) 231-248, DOI 10.1515/crll.1930.163.231. The guess.
2. J. C. Lagarias and P. W. Shor, "Keller's cube-tiling conjecture is false in high dimensions", _Bull. Amer. Math. Soc._ 27 (1992) 279-283, arXiv:math/9210222. The first counterexample, from dimension 10 on, and a short history.
3. J. Brakensiek, M. Heule, J. Mackey and D. Narváez, "The Resolution of Keller's Conjecture", _J. Automated Reasoning_ 66 (2022) 277-300, DOI 10.1007/s10817-022-09623-5, arXiv:1910.03740. Dimension 7, and how the proof was checked.
4. O. Perron, "Über lückenlose Ausfüllung des n-dimensionalen Raumes durch kongruente Würfel", _Math. Z._ 46 (1940) 1-26 and 161-180, DOI 10.1007/BF01181421. Dimensions up to 6.
5. K. Corrádi and S. Szabó, "A combinatorial approach for Keller's conjecture", _Period. Math. Hungar._ 21 (1990) 95-100, DOI 10.1007/BF01946848. From tiles to a graph.
6. C. Bron and J. Kerbosch, "Algorithm 457: finding all cliques of an undirected graph", _Comm. ACM_ 16 (1973) 575-577, DOI 10.1145/362342.362367. Growing groups.
7. E. Tomita and T. Seki, "An efficient branch-and-bound algorithm for finding a maximum clique", _DMTCS 2003_, LNCS 2731 (2003) 278-289, DOI 10.1007/3-540-45066-1_22. Colouring as the bound.
8. J. Debroni, J. D. Eblen, M. A. Langston, W. Myrvold, P. Shor and D. Weerapurage, "A complete resolution of the Keller maximum clique problem", _SODA 2011_, 129-135, DOI 10.1137/1.9781611973082.11. The largest sets of four-colour dice: 2, 5, 12, 28, 60 and, in dimension 7, 124.
9. J. Mackey, "A cube tiling of dimension eight with no facesharing", _Discrete Comput. Geom._ 28 (2002) 275-279, DOI 10.1007/s00454-002-2801-9. The 256 dice.
10. R. M. Karp, "Reducibility among combinatorial problems", in _Complexity of Computer Computations_, Plenum, 1972, 85-103, DOI 10.1007/978-1-4684-2001-2_9. Why the clique question is NP-hard.
11. J. Håstad, "Clique is hard to approximate within n^(1−ε)", _Acta Mathematica_ 182 (1999) 105-142, DOI 10.1007/BF02392825. Why even a rough answer is hard.
12. P. San Segundo, D. Rodríguez-Losada and A. Jiménez, "An exact bit-parallel algorithm for the maximum clique problem", _Computers & Operations Research_ 38 (2011) 571-581, DOI 10.1016/j.cor.2010.07.019. Rows of bits and colouring.
13. J. Chen, I. A. Kanj and W. Jia, "Vertex cover: further observations and further improvements", _Journal of Algorithms_ 41 (2001) 280-301, DOI 10.1006/jagm.2001.1186. The rule for a guest with two acquaintances.
14. T. Akiba and Y. Iwata, "Branch-and-reduce exponential/FPT algorithms in practice: a case study of vertex cover", _Theoretical Computer Science_ 609 (2016) 211-225, DOI 10.1016/j.tcs.2015.09.023. Removing the easy guests first.
15. G. L. Steele Jr., D. Lea and C. H. Flood, "Fast splittable pseudorandom number generators", _OOPSLA 2014_, DOI 10.1145/2660193.2660195. The random graphs (SplitMix64).
16. D. S. Johnson and M. A. Trick (eds.), _Cliques, Coloring, and Satisfiability: Second DIMACS Implementation Challenge_, DIMACS Series 26, AMS, 1996, ISBN 978-1-4704-3984-2. The graph file formats and test graphs.

## Our results

### Performance

The program on `claude` (AMD Threadripper 3960X, 24 cores), 48 threads, on random graphs where each pair knows each other with chance one half. A dash means that the run was too short to measure its memory. The [reference](REFERENCE.md#how-we-measured) has the details.

| Vertices |     Time |            Peak memory |
| -------: | -------: | ---------------------: |
|      100 |   0.00 s |          — (run < 1 s) |
|     1000 |   1.49 s |                5.2 MiB |
|     4096 | > 10 min | 10.1 MiB (at the stop) |

### How the ways were measured

The ways under [Paint the guests](#paint-the-guests) are plain Python 3.14.8 programs in one thread on `claude`, on 2026-12-31. The table counts the groups that they look at, and a finished count does not depend on the machine. All ways but the first take the dice in the same order, the one that our program uses. A run was stopped after 20 seconds. On the dice of dimension 4 the colour way needed 12.5 seconds. The figures of our program under [The dice, dimension by dimension](#the-dice-dimension-by-dimension) come from the Rust program with 48 threads and time limits of 60, 10 and 60 seconds for dimensions 4, 5 and 6; its times do not compare with the Python ones. Dimensions 2 and 3 finish at once. A run that is stopped may find a little more or less the next time. The [raw output](../docs/superpowers/evidence/readme-ways/clique.txt) and its [program](../docs/superpowers/evidence/readme-ways/clique.py) are in the repository.

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and files.

### Quick start

From `clique/clique-rs` after `make clique` (the binary is `target/release/clique`; `make install` copies it to `${XDG_BIN_HOME:-~/.local/bin}`):

```bash
./target/release/clique --random 100 --density 90 --threads 1
```

```text
Graph: 100 vertices, 4473 edges
Problem: maximum clique
Size: 30 (proven optimal)
Vertices: 2 3 4 10 11 14 18 19 22 25 29 32 34 38 39 46 48 50 55 57 58 64 66 75 78 80 83 86 93 96
```

stdout carries the result; progress (`Random graph: ...`, `Threads: 1`, one `Best so far:` line per improvement, `Search nodes: 4636`, `Elapsed: ...`) goes to stderr. A minimum vertex cover of a sparse random graph:

```bash
./target/release/clique --random 30 --density 10 --problem vertex-cover --threads 1
```

```text
Graph: 30 vertices, 39 edges
Problem: minimum vertex cover
Size: 14 (proven optimal)
Vertices: 3 9 14 17 18 20 21 22 23 24 26 27 28 30
```

A hard graph stopped by its time limit (exit code 3, the set is real but not proven):

```bash
./target/release/clique --random 300 --density 90 --threads 4 --time-limit 2
```

```text
Graph: 300 vertices, 40432 edges
Problem: maximum clique
Size: 45 (best found, at most 114)
Vertices: ...
```

With more than one thread the printed set, `Best so far` lines and `Search nodes` vary between runs; the size of a proven answer does not (see [Ties](REFERENCE.md#ties)).
