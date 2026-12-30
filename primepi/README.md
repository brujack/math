# primepi

[![primepi-py](https://github.com/brujack/math/actions/workflows/primepi-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/primepi-py.yml)
[![primepi-rs](https://github.com/brujack/math/actions/workflows/primepi-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/primepi-rs.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/primepi/python.json)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/primepi/rust.json)

Counts the primes up to 10^N exactly, without listing them. It can do so by three methods, and it shows what each one costs. There are two programs, one in Python and one in Rust. They give the same counts, the same steps and the same files. They differ in speed, in how far they count and, on one thread, in which method is fastest at some sizes. Part of the [math repository](../README.md).

## What it computes

A prime is a whole number above 1 that only 1 and itself divide: 2, 3, 5, 7, 11, … The number of primes up to x is written π(x). There are 4 primes up to 10, so π(10) = 4. (This π is only a name for the count. It has nothing to do with circles.)

The plain way to find π(x) is to list the primes and count them. Up to 10^12 there are 37,607,912,018, so the list is long. The three methods here find the same number without the list. They are `legendre`, `table` and `meissel`. `table` is the default. If you only want the count, use it, in the Rust program if you can; [Usage](#usage) has the limits. To know why there are three, read [The mathematics](#the-mathematics).

Beside each count stands x/ln x, where ln is the natural logarithm. The prime number theorem [2] says that π(x) divided by x/ln x comes as close to 1 as you like when x is large enough. The column `error` shows how slowly that happens: at 10^6 the estimate is still 7.79% too low. A minus sign means too low and a plus sign too high. The error belongs to the estimate before it is rounded: at 10 the estimate is 4.34, shown as 4.

## Quick start

Python (standard library only; CI tests 3.14). Run it in `primepi/`. The program writes a file in the current folder.

```console
$ python3 primepi.py 6 --show
method: table
x                    pi(x)               x/ln x      error        sieved to                steps
10^1                     4                    4     +8.57%                0                    3
10^2                    25                   22    -13.14%                0                   35
10^3                   168                  145    -13.83%                0                  192
10^4                 1,229                1,086    -11.66%                0                  994
10^5                 9,592                8,686     -9.45%                0                5,002
10^6                78,498               72,382     -7.79%                0               24,652
Saved primepi_1e6_table.txt
pi(10^6) = 78,498 (24,652 steps)
```

All three methods side by side, by their steps:

```console
$ python3 primepi.py 6 --compare --show
compare: steps
x                    pi(x)             legendre                table              meissel        sieved to
10^1                     4                    3                    3                    3                5
10^2                    25                   12                   35                    6               25
10^3                   168                   75                  192                   23              100
10^4                 1,229                  469                  994                   93              476
10^5                 9,592                3,740                5,002                  450            2,173
10^6                78,498               29,913               24,652                2,362           10,000
Saved primepi_1e6_compare.txt
pi(10^6) = 78,498 (steps: legendre 29,913, table 24,652, meissel 2,362)
```

Rust: run `bash install_deps.sh` in `primepi-rs/` once, then `make primepi` there. The program prints the same lines:

```console
$ ./target/release/primepi 6 --show
method: table
x                    pi(x)               x/ln x      error        sieved to                steps
10^1                     4                    4     +8.57%                0                    3
10^2                    25                   22    -13.14%                0                   35
10^3                   168                  145    -13.83%                0                  192
10^4                 1,229                1,086    -11.66%                0                  994
10^5                 9,592                8,686     -9.45%                0                5,002
10^6                78,498               72,382     -7.79%                0               24,652
Saved primepi_1e6_table.txt
pi(10^6) = 78,498 (24,652 steps)
```

A step is one small piece of a method's work, and `sieved to` is work that the steps do not count. Both are explained under [Steps](#steps). Both programs also print the time of each row. They do so on standard error, a second output that programs use for messages. It is not shown here.

## The mathematics

### Definitions

- **N and x.** A run counts up to x = 10^N. The mathematics works for any whole number x ≥ 2.
- **π(x)** is the number of primes up to x. The primes up to 20 are 2, 3, 5, 7, 11, 13, 17 and 19, so π(20) = 8.
- **p_1, p_2, p_3, …** are the primes in order: p_1 = 2, p_2 = 3, p_3 = 5, p_4 = 7.
- **A composite number** is a whole number above 1 that is not prime. Its _smallest prime factor_ is the smallest prime that divides it. For 35 = 5 · 7 it is 5.
- **⌊q⌋** is q rounded down to a whole number: ⌊100/7⌋ = 14. There are ⌊y/p⌋ multiples of p in 1, 2, …, y.
- **√x and ∛x** are the square root and the cube root: √100 = 10, ∛1000 = 10. x^(2/3) is the square of ∛x: 1000^(2/3) = 100.
- **φ(y, b)** is how many of the numbers 1, 2, …, y have none of the first b primes as a factor. In other words: write down 1 to y, cross out the multiples of p_1, …, p_b, and count what is left. For φ(20, 2) cross out the multiples of 2 and 3. Left are 1, 5, 7, 11, 13, 17 and 19, so φ(20, 2) = 7. The number 1 is always left. With b = 0 nothing is crossed out, so φ(y, 0) = y.
- **A sieve up to n** is a list that says for each number up to n whether it is prime. It is made by crossing out the multiples of each prime.

### Why there are three methods

All three rest on one idea: _cross out the multiples of the small primes, and count what is left_. The count of what is left can be worked out without writing the numbers down, by asking the same kind of question about smaller numbers. Three words are needed:

- **A question** is: "how many numbers up to y are left when the first b primes have crossed out their multiples?" The answer is φ(y, b). Another y or another b makes another question.
- **A question is settled** when no composite number up to y is left. Then the answer is just a count of primes, and no more crossing out is needed to find it. Suppose the multiples of 2, 3 and 5 are crossed out. The next prime is 7, and the first composite number still there is 7 · 7 = 49. So below 49 only the 1 and the primes from 7 on are left. Up to there a count of primes gives the answer. `meissel` uses this for the smaller questions only, not the first one: when z is below p_i², where p_i is the prime that leads to z. Its sieve reaches far enough for all of these.
- **A cell** is a place in memory for one number y. It holds the count for y as it stands after the primes used so far.

The methods differ in how they answer the questions.

**`legendre` asks each question when it needs the answer.** To answer one, it asks smaller ones, and so on down. This is called a recursion. It is the plain idea, and the other two are built on it.

- _What it gains:_ it is short, and it needs little memory: a sieve up to √x.
- _What it pays:_ it forgets its answers and asks the same questions again. At 10^8 it asks each different question 36.2 times on average. It also goes on asking when a question is settled.
- _When to use it:_ to understand the other two. From N = 2 to N = 5 it even takes fewer steps than `table`.

**`table` turns the recursion around.** It keeps one cell for each y that can turn up. It takes one prime after the other, and for each prime it updates every cell that is not settled yet. So each answer is there when it is needed.

- _What it gains:_ no question is asked twice, and a settled cell is never touched again. Of the three methods its steps grow most slowly from N = 5 on.
- _What it pays:_ it updates a cell that is not settled even when the final count does not depend on it. At 10^8 each cell is updated 30.7 times on average, and the count depends on only one in five of these updates. So `table` takes more steps than `legendre` from N = 2 to N = 5, and more steps than `meissel` from N = 2 to N = 12.
- _When to use it:_ whenever the count is what you want. It is the default, also for very large x. [Which method to choose](#which-method-to-choose) goes through 10^6, 10^12, 10^13 and 10^15.

**`meissel` keeps the recursion and adds one rule.** When a question is settled, it reads the answer from a sieve and does not ask further.

- _What it gains:_ the fewest steps of the three from N = 2 to N = 12.
- _What it pays:_ a larger sieve, up to about x^(2/3) where `legendre` needs √x. The sieve takes time and, above all, memory. And `meissel` still forgets its answers. At 10^8 it asks each different question 4.1 times on average, and this number goes up with N.
- _When to use it:_ to see how much one rule saves. In the Python program, on one thread, it is also a little faster than `table` at N = 8 to 10, by 0.2 seconds at N = 10. In the Rust program `table` is ahead from N = 9 on.

Two lessons come out of the comparison. The figures are under [Performance](#performance).

1. **Fewer steps is not less time.** At N = 11 `meissel` takes 45 million steps and `table` 80 million, yet in Python both need about the same time, and in Rust `meissel` is slower. A sieve is work too, and a step does not cost the same in every method.
2. **In steps, what grows most slowly wins in the end.** `meissel` starts far ahead. From N = 9 on its steps grow about 8 times with each digit and those of `table` about 5 times. At N = 13 `table` takes the fewest.

Why does the recursion not simply remember its answers? It could: at 10^8 it would need to remember only 60,672 of them. But then it must search for each remembered answer. `table` is the same idea without the search.

### legendre: count what survives crossing out

In words: cross out the multiples of every prime up to √x. Every composite number up to x is then gone. The reason is that a composite number n is a · b with both a and b above 1. They cannot both be above √n, so n has a prime factor of at most √n, and √n ≤ √x.

What is left is the number 1 and the primes above √x. The primes up to √x are gone too, because each is a multiple of itself. Let a = π(√x) be how many there are. Take what is left, add the a primes back, and leave out the 1:

    π(x) = φ(x, a) + a − 1

Now φ. Sort the numbers that are crossed out by their smallest prime factor. Those whose smallest prime factor is p_i are p_i · m, where m is at most y/p_i and has none of the first i − 1 primes as a factor. There are φ(⌊y/p_i⌋, i − 1) such m. Take them away for i = 1, 2, …, b:

    φ(y, b) = y − φ(⌊y/p_1⌋, 0) − φ(⌊y/p_2⌋, 1) − … − φ(⌊y/p_b⌋, b − 1)

This is the recursion: each φ on the right is worked out in the same way.

One rule makes it stop early. Write z = ⌊y/p_i⌋. Suppose z < p_i. Then every number from 2 to z has a prime factor below p_i, so it is crossed out. Only the 1 is left, and the term is 1. The later terms divide y by larger primes, so their z is no larger and they are 1 as well. The program takes all of them away at once. (Those primes are at most y: at the start all b primes are at most √x, and further down φ(z, i − 1) is only worked out when z ≥ p_i.)

### The fact that both faster methods use

**A composite number below p² has a prime factor below p.** This is the reason from above once more: the smallest prime factor of a composite number n is at most √n, and √n < p when n < p².

So once the primes below p have done their crossing out, every composite number below p² is gone. For a number v < p² we know what is left up to v: the 1 and the primes from p to v. Nothing is left to work out except to count primes. The question is settled.

`table` uses this fact to leave cells alone. `meissel` uses it to stop the recursion.

### table: fill in every value from the bottom

In words: the recursion divides x by a prime, rounds down, divides by another prime, rounds down, and so on. Dividing step by step gives the same as dividing once:

    ⌊⌊x/a⌋/b⌋ = ⌊x/(a · b)⌋

For example ⌊⌊100/3⌋/2⌋ = ⌊33/2⌋ = 16 and ⌊100/6⌋ = 16. The reason: take a whole number q. It is at most ⌊⌊x/a⌋/b⌋ exactly when q · b ≤ ⌊x/a⌋. As q · b is whole, that means q · b ≤ x/a, so q ≤ x/(a · b). Both sides therefore have the same largest q. So every number that turns up is ⌊x/k⌋ for some whole number k.

There are few of these. For k up to √x there are at most √x of them. For larger k the value ⌊x/k⌋ is itself at most √x. Together there are about 2√x: for x = 10^8 only 19,999. So keep one cell for each. (The program keeps one value twice for some x, see [Algorithm](#algorithm).)

The cell for v holds S(v): _how many of the numbers 2, 3, …, v are not crossed out yet_. This time a prime does not cross out itself, only its larger multiples. At the start nothing is crossed out, so S(v) = v − 1. Then take each prime p up to √x in order, and update each cell with v ≥ p²:

    new S(v) = S(v) − (S(⌊v/p⌋) − S(p − 1))

Why is this right? The numbers that p is the first to cross out are p · m, where m runs from p to ⌊v/p⌋ and no prime below p divides m. S(⌊v/p⌋) counts the numbers up to ⌊v/p⌋ that are not crossed out yet. S(p − 1) counts those below p, which are the primes below p. The difference is the number of these m.

After the last prime only primes are left, so S(x) = π(x).

Three details:

- **Only the cells with v ≥ p² change.** Below p² no composite number is left, by the fact above. Such a cell is settled: S(v) = π(v). Every other cell is updated.
- **The largest v goes first.** The update of v reads the smaller cell ⌊v/p⌋, which must still hold its value from before p.
- **No sieve is needed.** The program goes through every number n from 2 to ⌊√x⌋. When the turn of n comes, all primes below n have been used, so no composite number below n² is left. Both n − 1 and n are below n², so their cells are settled. So n is prime exactly when S(n) and S(n − 1) differ, and only then is there anything to cross out.

This is Legendre's φ in another form. After the first i primes, for every v ≥ p_i,

    S(v) = φ(v, i) + i − 1

because S does not count the 1 and keeps the i primes themselves. Put this into the update, with p = p_i and S(p − 1) = i − 1. It becomes φ(v, i) = φ(v, i − 1) − φ(⌊v/p_i⌋, i − 1), which takes away exactly the numbers whose smallest prime factor is p_i.

### meissel: look settled answers up

In words: use Legendre's recursion, but stop as soon as the answer is only a count of primes, and read that count from a sieve.

Take a term φ(z, i − 1) of the recursion, with z = ⌊y/p_i⌋ and p_i ≤ z < p_i². The first i − 1 primes have done their crossing out, and z is below p_i². By the fact above, the 1 and the primes from p_i to z are left. There are π(z) primes up to z. Leave out the first i − 1 of them and add the 1:

    φ(z, i − 1) = π(z) − (i − 1) + 1

How far must the sieve reach? z is at most x/p_i, and z is below p_i². So z · z · z is below (x/p_i) · (x/p_i) · p_i² = x², which means z < x^(2/3). The program sieves up to ⌊x/⌊∛x⌋⌋, which is about x^(2/3). It is never too small, because ⌊∛x⌋ is at most ∛x, and dividing by less gives more.

Books often give Meissel's formula [3] in another form. It uses the rule only at the top of the recursion, where the terms divide x itself. Such a term has z = ⌊x/p_i⌋, and z is below p_i² exactly when p_i is above ∛x. So let a now be π(∛x): the terms after the first a are looked up. Each looked-up term is φ(⌊x/p_i⌋, i − 1) = (π(⌊x/p_i⌋) − i + 1) + 1. By the recursion, φ(x, π(√x)) is φ(x, a) less the terms for i = a + 1, …, π(√x). Collect these terms. The "+ 1" at the end of each adds up to π(√x) − a. That turns the π(√x) − 1 of Legendre's formula into a − 1:

    π(x) = φ(x, a) + a − 1 − P2

    P2 = the sum of π(⌊x/p_i⌋) − i + 1 for i from a + 1 to π(√x)

P2 has a meaning. It counts the numbers up to x that are the product of two primes, both above ∛x: the term for i pairs p_i with each prime from p_i to x/p_i.

This program has no separate P2. It applies the rule at every level of the recursion. That covers the top and saves more below it. The steps at 10^8 show how much; a term that is looked up is one step:

| The rule is used                   | Steps     |
| ---------------------------------- | --------- |
| at no level (`legendre`)           | 2,194,699 |
| at the top only (the form with P2) | 598,435   |
| at every level (`meissel`)         | 108,184   |

### One example by hand

Take x = 100. √100 = 10, and the primes up to 10 are 2, 3, 5 and 7. The answer must be π(100) = 25.

**legendre.** There are a = 4 primes. The four terms are:

- p_1 = 2: φ(50, 0) = 50.
- p_2 = 3: φ(33, 1) = 33 − φ(16, 0) = 33 − 16 = 17.
- p_3 = 5: φ(20, 2) = 20 − φ(10, 0) − φ(6, 1) = 20 − 10 − 3 = 7.
- p_4 = 7: φ(14, 3) = 14 − φ(7, 0) − φ(4, 1) − 1 = 14 − 7 − 2 − 1 = 4. The last 1 is the term for 5: ⌊14/5⌋ = 2 is below 5.

So φ(100, 4) = 100 − 50 − 17 − 7 − 4 = 22, and π(100) = 22 + 4 − 1 = 25.

Each φ that is worked out is one step, the first one included. These are the 12 steps: φ(100, 4), φ(50, 0), φ(33, 1), φ(16, 0), φ(20, 2), φ(10, 0), φ(6, 1), φ(3, 0), φ(14, 3), φ(7, 0), φ(4, 1), φ(2, 0). The term that is known to be 1 is not a step.

**table.** These are all the cells and their S(v), at the start and after each prime:

| Cell v  | 100 | 50 | 33 | 25 | 20 | 16 | 14 | 12 | 11 | 10 | 9 | 8 | 7 | 6 | 5 | 4 | 3 | 2 | 1 |
| ------- | --- | -- | -- | -- | -- | -- | -- | -- | -- | -- | - | - | - | - | - | - | - | - | - |
| start   | 99 | 49 | 32 | 24 | 19 | 15 | 13 | 11 | 10 | 9 | 8 | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
| after 2 | 50 | 25 | 17 | 13 | 10 | 8 | 7 | 6 | 6 | 5 | 5 | 4 | 4 | 3 | 3 | 2 | 2 | 1 | 0 |
| after 3 | 34 | 18 | 12 | 10 | 8 | 6 | 6 | 5 | 5 | 4 | 4 | 4 | 4 | 3 | 3 | 2 | 2 | 1 | 0 |
| after 5 | 28 | 16 | 11 | 9 | 8 | 6 | 6 | 5 | 5 | 4 | 4 | 4 | 4 | 3 | 3 | 2 | 2 | 1 | 0 |
| after 7 | 25 | 15 | 11 | 9 | 8 | 6 | 6 | 5 | 5 | 4 | 4 | 4 | 4 | 3 | 3 | 2 | 2 | 1 | 0 |

Each update reads two numbers from the row above. For the cell 100:

| Prime p | Reads                | Takes away  | New S(100) |
| ------- | -------------------- | ----------- | ---------- |
| 2       | S(50) = 49, S(1) = 0 | 49 − 0 = 49 | 50         |
| 3       | S(33) = 17, S(2) = 1 | 17 − 1 = 16 | 34         |
| 5       | S(20) = 8, S(4) = 2  | 8 − 2 = 6   | 28         |
| 7       | S(14) = 6, S(6) = 3  | 6 − 3 = 3   | 25         |

So S(100) goes 99, 50, 34, 28, 25. S(33) = 17 is the value after the 2: left are 2 and the odd numbers from 3 to 33. The prime 2 updates the cells from 4 up, the 3 those from 9 up, the 5 those from 25 up, and the 7 those from 49 up. The last row holds π(v) in every cell.

**meissel.** The first two terms are worked out as in `legendre`, because ⌊100/2⌋ = 50 is not below 2² and ⌊100/3⌋ = 33 is not below 3². The other two are looked up:

- p_3 = 5: z = 20 < 25, so φ(20, 2) = π(20) − 2 + 1 = 8 − 2 + 1 = 7.
- p_4 = 7: z = 14 < 49, so φ(14, 3) = π(14) − 3 + 1 = 6 − 3 + 1 = 4.

The rest is the same. A lookup is one step, so there are only 6 steps: φ(100, 4), φ(50, 0), φ(33, 1), φ(16, 0), φ(20, 2), φ(14, 3).

At 100 all lookups are at the top. At x = 125 there is one further down. The term for 5 is φ(25, 2), and 25 is not below 5², so it is worked out: φ(25, 2) = 25 − φ(12, 0) − φ(8, 1). The last of these is looked up, because 8 < 3²: φ(8, 1) = π(8) − 1 + 1 = 4 − 1 + 1 = 4. So φ(25, 2) = 25 − 12 − 4 = 9.

100 is too small to show a repeated question. At x = 1000 `legendre` has them: 1000/11, then /5, then /2 leads to φ(9, 0), and so does 1000/17, then /3, then /2. How fast the repeats grow is shown under [Repeated questions](#repeated-questions).

### Precision

The counts and the steps are exact. Both programs use only whole numbers for them. Whole numbers in Python have no size limit. The Rust program uses 64-bit whole numbers, which reach about 1.8 · 10^19; its largest x is 10^16 and its largest step count is about 3 · 10^11. Square roots come from a whole-number function, `math.isqrt` or `u64::isqrt`. The cube root starts from a decimal guess and is then corrected with whole numbers.

Only `x/ln x` and `error` use decimal numbers (64-bit floating point). They are shown rounded, `x/ln x` to a whole number and `error` to two decimals. x/ln x is an estimate by nature.

## Algorithm

Both programs count π(10^k) for each k from 1 to N, each one from the beginning.

- **`legendre` and `meissel`** share one recursive function. A switch says whether it may look answers up. The sieve holds one byte for each number. Beside it stands a list with π(n) for each n, four bytes each, and a list of the primes up to √x.
- **`table`** keeps two lists. One has the cells for v = 1, 2, …, ⌊√x⌋, the other the cells for v = ⌊x/k⌋ with k = 1, 2, …, ⌊√x⌋. So each cell is found directly by its number. When ⌊x/⌊√x⌋⌋ equals ⌊√x⌋, as at 10^8, that one value has a cell in both lists. Both are updated, and each update is a step. At x = 100 this makes 35 steps instead of 33.

A _thread_ is one line of work that the processor runs; with several threads, several pieces of work run at the same time. The Python program uses one thread. When the Rust program counts by one method, it uses as many threads as the processor runs at once. The environment variable `RAYON_NUM_THREADS` sets another number, as in `RAYON_NUM_THREADS=16 primepi 14`.

- **`legendre` and `meissel`** hand out the terms of the first question to the threads, one by one. The sieve stays on one thread.
- **`table`** takes the cells in blocks, one block after the other, and updates the cells of a block at the same time, in pieces of 1,024. No cell reads a cell of its own block, and the blocks come in such an order that each read still gets the value from before this prime.
- **`--compare`** runs on one thread in both programs. Its times then compare the methods and not how well each one splits into threads.

The counts and the steps do not depend on the number of threads.

### From math to code

| Step                                   | Mathematics                                    | Python                     | Rust                                 |
| -------------------------------------- | ---------------------------------------------- | -------------------------- | ------------------------------------ |
| Legendre's formula                     | π(x) = φ(x, a) + a − 1                         | `primepi.py:_by_recursion` | `primepi-rs/src/lib.rs:by_recursion` |
| The recursion, and where it stops      | φ(y, b) = y − φ(⌊y/p_1⌋, 0) − …                | `primepi.py:_phi`          | `primepi-rs/src/lib.rs:phi`          |
| Settled answers, `meissel` only        | φ(z, i − 1) = π(z) − (i − 1) + 1               | `primepi.py:_phi`          | `primepi-rs/src/lib.rs:term`         |
| How far each method sieves             | ⌊√x⌋, or ⌊x/⌊∛x⌋⌋                              | `primepi.py:sieved_to`     | `primepi-rs/src/lib.rs:sieved_to`    |
| The sieve                              | cross out the multiples of each prime          | `primepi.py:_sieve`        | `primepi-rs/src/lib.rs:sieve`        |
| The cube root                          | ⌊∛x⌋                                           | `primepi.py:icbrt`         | `primepi-rs/src/lib.rs:icbrt`        |
| The update of a cell in `table`        | new S(v) = S(v) − (S(⌊v/p⌋) − S(p − 1))        | `primepi.py:table`         | `primepi-rs/src/lib.rs:cross_out`    |
| The estimate and its error             | x/ln x                                         | `primepi.py:method_rows`   | `primepi-rs/src/main.rs:method_row`  |
| Meissel's form with P2 (not used here) | π(x) = φ(x, a) + a − 1 − P2                    | —                          | —                                    |
| The prime number theorem (cited)       | π(x) / (x/ln x) tends to 1                     | —                          | —                                    |

The code departs from the formulas in two places. `_phi` takes away all terms that are 1 at once. And the code for `meissel` is Legendre's formula with the lookup rule, not the form with P2.

## Usage

```text
python3 primepi.py [-h] [--method {legendre,table,meissel} | --compare] [--show] [--yes] [--smoke] [N]
primepi [-h] [-V] [--method {legendre,table,meissel} | --compare] [--show] [--yes] [--smoke] [N]
```

The first line is Python, the second Rust. `make install` in `primepi-rs/` puts `primepi` into `~/.local/bin`, or into `$XDG_BIN_HOME`. `python3 primepi.py 6 --method meissel` writes `primepi_1e6_meissel.txt` and ends with `pi(10^6) = 78,498 (2,362 steps)`. Without N at a terminal the program asks once: `Enter SIZE (N, counts the primes up to 10^N, 1-12):` (the number is the largest N of the mode). `RAYON_NUM_THREADS` sets how many [threads](#algorithm) the Rust program uses.

| Argument          | Meaning                                                                                          |
| ----------------- | ------------------------------------------------------------------------------------------------ |
| `N`               | Count up to 10^1, 10^2, …, 10^N. Asked for at a terminal; needed when standard input is not one. |
| `--method METHOD` | `table` (the default), `legendre` or `meissel`.                                                  |
| `--compare`       | Count with all three methods and put their steps side by side. Not together with `--method`.     |
| `--show`          | Also print the lines of the file.                                                                |
| `--yes`           | Confirms a long run in the Rust program. The Python program accepts it and ignores it.           |
| `--smoke`         | A quick check: `table` at N = 6, which writes its file too. Takes no `N`, `--method` or `--compare`, and ignores `--show`.  |
| `-h`, `--help`    | Print the usage and exit 0.                                                                      |
| `-V`, `--version` | Rust only: print the version and exit 0.                                                         |

How far each program counts:

| Mode        | Largest N, Python | Largest N, Rust | Rust needs `--yes` from N |
| ----------- | ----------------- | --------------- | ------------------------- |
| `table`     | 12                | 16              | 16                        |
| `legendre`  | 10                | 13              | never                     |
| `meissel`   | 11                | 13              | never                     |
| `--compare` | 10                | 13              | 13                        |

**Python.** No size needs `--yes`. The limits keep every run short: going by the times of one count, a whole run of `table` at N = 12 takes about 29 s on one thread. By their growth, one digit more (`table` at N = 13, `legendre` at 11) would take about two minutes for the last count alone and about 2.5 minutes for a whole run. `meissel` at 12 would sieve up to 10^8, at five bytes for each number.

**Rust.** `--yes` is asked for where a run takes more than a minute on the machine under [Performance](#time-and-memory): a whole run of `table` at N = 16 took 2 min 38 s on its 32 threads, and `--compare` at N = 13 took 5 min 15 s on one. With fewer threads, runs without `--yes` can take longer too: one count took 268 s for `legendre` at 13 and 79 s for `table` at 15 on one thread.

The largest N are choices, not limits of the arithmetic. `meissel` stops for its memory: at N = 14 its sieve and lists would take about 10 GiB. `--compare` runs `meissel`, so it stops there too. By its growth, `table` at 17 would take about 12 minutes and 5 GiB, and that size is the job of the planned method LMO. `legendre` at 14 would take about 9 times its 18 s at 13, and it is there to be understood, not for reach.

The file is `primepi_1eN_<method>.txt` or `primepi_1eN_compare.txt`, in the current folder. It holds no time and no date, so the same command always writes the same file, over an older one of that name. Its columns:

| Column      | Meaning                                                                                             |
| ----------- | --------------------------------------------------------------------------------------------------- |
| `x`         | How far the row counts.                                                                             |
| `pi(x)`     | The number of primes up to x, exact.                                                                |
| `x/ln x`    | The estimate, rounded.                                                                              |
| `error`     | How far the estimate is from the count, in percent of the count.                                    |
| `sieved to` | The largest number the method sieved. In the comparison it is the one of `meissel`.                 |
| `steps`     | The steps of the method. The comparison has a column for each method in its place.                   |

Each finished row prints its time on standard error, for example `10^10: 0.8 s`, and the last line there is the time of the whole run. With `--compare` each method has its own time, as in these two lines:

```text
10^11: legendre 3.2 s, table 0.1 s, meissel 0.2 s
10^12: legendre 29.2 s, table 0.5 s, meissel 1.3 s
```


Ctrl-C ends the Python program with exit code 1; it ends the Rust program as it ends any program. Exit codes: 0 success; 1 N outside the range, a missing `--yes`, an unusable answer at the prompt, or a file or output that cannot be written; 2 an error in the arguments, or no N when standard input is not a terminal; 3 `--compare` found two methods that disagree, which would be a fault in the program.

## Performance

### The three methods side by side

Memory is given in MiB (2^20 bytes, about a million) and GiB (1024 MiB).

|                         | `legendre`                       | `table`                                     | `meissel`                                         |
| ----------------------- | -------------------------------- | ------------------------------------------- | ------------------------------------------------- |
| Idea                    | count what survives crossing out | fill in every value from the bottom         | recurse, and look settled answers up              |
| Works by                | recursion on φ(y, b)             | updating every cell that is not settled    | recursion on φ(y, b)                              |
| Finds the primes with   | a sieve up to √x                 | its own cells, no sieve                    | a sieve up to about x^(2/3)                       |
| Keeps in memory         | the sieve and π(n) for each n up to √x | about 2√x counts                      | the sieve and π(n) for each n up to about x^(2/3) |
| Memory per extra digit  | about 3.2 times                  | about 3.2 times                             | about 4.6 times                                   |
| One step is             | working out one φ(y, b)          | updating one cell                           | working out or looking up one φ(y, b)             |
| Steps per extra digit   | about 9 times                    | about 5 times                               | about 8 times                                     |
| Good for                | understanding the other two      | getting the count: the default              | seeing what one rule saves                        |
| Largest N, Python       | 10                               | 12                                          | 11                                                |
| Largest N, Rust         | 13                               | 16                                          | 13                                                |

"Per extra digit" means from N to N + 1. The memory grows with √x or x^(2/3). The Rust program agrees: `table` needs 50, 154, 484 and 1,528 MiB at N = 13 to 16, and `meissel` 105, 479 and 2,217 MiB at N = 11 to 13. The growth of the steps comes from the next table, from N = 9 to 13: 9.0 to 9.2 times, 5.1 to 5.2 times, and 7.7 to 8.1 times.

### Steps

A step is one φ(y, b) worked out or looked up, or one update of a cell in `table`. The first question, φ(x, π(√x)), counts too. [The example](#one-example-by-hand) lists the 12 steps of `legendre` and the 6 of `meissel` at x = 100, and shows every update of `table`. Counting steps does not depend on the machine, the language or the number of threads.

| N   | `legendre`       | `table`       | `meissel`      |
| --- | ---------------- | ------------- | -------------- |
| 1   | 3                | 3             | 3              |
| 2   | 12               | 35            | 6              |
| 3   | 75               | 192           | 23             |
| 4   | 469              | 994           | 93             |
| 5   | 3,740            | 5,002         | 450            |
| 6   | 29,913           | 24,652        | 2,362          |
| 7   | 251,796          | 122,586       | 15,539         |
| 8   | 2,194,699        | 614,552       | 108,184        |
| 9   | 19,347,499       | 3,092,168     | 763,463        |
| 10  | 173,354,282      | 15,697,618    | 5,855,520      |
| 11  | 1,569,273,320 *  | 80,289,776    | 45,379,151     |
| 12  | 14,350,630,244 * | 413,540,485   | 361,394,717 *  |
| 13  | 132,257,778,836 * | 2,141,276,698 * | 2,945,045,498 * |

The figures with a star are above the largest N of the Python program. They come from runs of the Rust program, which counts by the same rules.

The Rust program takes `table` further:

| N   | steps of `table` |
| --- | ---------------- |
| 14  | 11,144,564,830   |
| 15  | 58,304,573,241   |
| 16  | 306,402,798,264  |

At N = 13 `table` has the fewest steps, and not before. Its steps can be counted without running it: each prime p up to r = ⌊√x⌋ updates min(r, ⌊x/p²⌋) cells of the list with v = ⌊x/k⌋, and r − p² + 1 cells of the list with v = 1, 2, …, r, if that is above 0. At x = 100 this gives 35 steps, the updates of [the example](#one-example-by-hand).

This also shows why they grow about 5 times with each digit. Split the primes at x^(1/4). There are about n/ln n primes up to n, so about 4 · x^(1/4)/ln x primes are at most x^(1/4). Each of them updates at least half of the about 2√x cells, and never more than all. So together they make some number times x^(3/4)/ln x steps. A larger prime p updates only x/p² cells. That falls so fast that all the larger primes together add less than 4 · x^(3/4)/ln x. So the total is also some number times x^(3/4)/ln x. The counted steps agree: divided by x^(3/4)/ln x they give 11.3 at N = 8, 11.4 at N = 10 and 11.4 at N = 12. One digit more makes x^(3/4) 5.6 times as large, It also makes ln x larger, from N = 10 to 11 by the factor 11/10. So the steps grow 5.6 · 10/11 = 5.1 times.

**What the steps leave out:**

- **The sieve.** Its size stands in the column `sieved to`:

  | N   | `legendre` | `table` | `meissel`  |
  | --- | ---------- | ------- | ---------- |
  | 8   | 10,000     | 0       | 215,517    |
  | 9   | 31,622     | 0       | 1,000,000  |
  | 10  | 100,000    | 0       | 4,642,525  |
  | 11  | 316,227    | 0       | 21,547,080 |
  | 12  | 1,000,000  | 0       | 100,000,000 |
  | 13  | 3,162,277  | 0       | 464,166,357 |

- **What a step costs in time.** It differs by [method and language](#which-is-fastest-in-each-language).
- **The threads.** Not every method [gains the same](#what-threads-change) from them.
- **The memory.** It can decide which method is usable.
- **The terms that are known to be 1.** The recursion takes them away together and does not count them.

### Time and memory

Measured on `workstation` (AMD Ryzen 9 7950X, 16 cores and 32 threads; Python 3.14.4, rustc 1.101.0) on 2026-12-30, one run at a time, with nothing else running there. Most other READMEs of this repository were measured on another machine, `claude`, so do not compare their times with these. The raw output is in [primepi.txt](../docs/superpowers/evidence/readme-performance/primepi.txt). Memory is the peak of the whole process.

The two tables below show **one count**, π(10^N) alone, on **one thread**. The program cannot time one count, so these times come from calling the counting function, as the raw output shows. Each time is the middle one of three runs. These were run once: a time over a minute on one thread, `table` at N = 16 on 32 threads, and everything on 4, 8 and 16 threads. A dash in a method's column marks a size above the limit of that method. A dash in a column of parts means that the parts were not timed.

**Python, one count, one thread.** Even the smallest run takes about 13 MiB. The last two columns split `meissel` into its sieve (with the list of π(n)) and its recursion. They were timed in separate runs, so they do not add up exactly to the column `meissel`.

| N   | `legendre`     | `table`        | `meissel`      | its sieve | its recursion |
| --- | -------------- | -------------- | -------------- | --------- | ------------- |
| 8   | 0.19 s, 13 MiB | 0.03 s, 13 MiB | 0.02 s, 14 MiB | —         | —             |
| 9   | 1.6 s, 13 MiB  | 0.14 s, 15 MiB | 0.09 s, 19 MiB | 0.03 s    | 0.08 s        |
| 10  | 14.7 s, 13 MiB | 0.84 s, 20 MiB | 0.66 s, 40 MiB | 0.14 s    | 0.50 s        |
| 11  | —              | 4.5 s, 39 MiB  | 4.6 s, 136 MiB | 0.65 s    | 3.85 s        |
| 12  | —              | 23.7 s, 96 MiB | —              | —         | —             |

**Rust, one count, one thread.** The parts of `meissel` were again timed apart, in a separate build with two timers in it. On one thread that build is 5 to 10% slower at N = 11 to 13 (9.9 s against 9.1 at 13).

| N   | `legendre`     | `table`              | `meissel`        | its sieve | its recursion |
| --- | -------------- | -------------------- | ---------------- | --------- | ------------- |
| 8   | 0.005 s, 2 MiB | 0.001 s, 2 MiB       | 0.001 s, 3 MiB   | —         | —             |
| 9   | 0.041 s, 2 MiB | 0.004 s, 3 MiB       | 0.005 s, 7 MiB   | —         | —             |
| 10  | 0.36 s, 3 MiB  | 0.021 s, 4 MiB       | 0.027 s, 24 MiB  | 0.014 s   | 0.013 s       |
| 11  | 3.3 s, 4 MiB   | 0.10 s, 7 MiB        | 0.17 s, 105 MiB  | 0.068 s   | 0.103 s       |
| 12  | 29.6 s, 7 MiB  | 0.53 s, 17 MiB       | 1.34 s, 479 MiB  | 0.61 s    | 0.82 s        |
| 13  | 268 s, 19 MiB  | 2.8 s, 50 MiB        | 9.1 s, 2,217 MiB | 3.4 s     | 6.4 s         |
| 14  | —              | 15.1 s, 154 MiB      | —                | —         | —             |
| 15  | —              | 79 s, 484 MiB        | —                | —         | —             |
| 16  | —              | 7 min 7 s, 1,528 MiB | —                | —         | —             |

At N = 12 the Rust `table` is 45 times as fast as the Python one.

What the figures show:

- **`legendre` is the slowest of the three at every size where they can be compared,** in both languages. In Python at N = 10 it takes 11 times the steps of `table` and 18 times the time.
- **Growth of the time per extra digit.** In Rust, from N = 12 on: about 5.3 times for `table`, 6.8 for `meissel` and 9.1 for `legendre`. In Python about 9 for `legendre`, 5.3 to 5.9 for `table` from N = 9 to 12, and about 7 for `meissel` from N = 9 to 11.

**A whole run** counts every smaller power of ten as well. The Rust times are of the program as a user runs it. Runs differ by a few percent: the whole run of `table` at 16 took 158 s, less than its single counts add up to, and its count of 10^16 took 129 s there against 136 s alone.

- Rust, `table`, all 32 threads: 0.19 s at N = 12, 0.75 s at 13, 4.6 s at 14, 27.7 s at 15 and 2 min 38 s at 16. At 16 it needs 1.5 GiB.
- Rust, all 32 threads, at N = 13: `legendre` 20.6 s, `meissel` 4.7 s (2.2 GiB).
- Rust, `--compare`, one thread: 0.46 s at N = 10, 3.9 s at 11, 35 s at 12 and 5 min 15 s at 13.
- Python, one thread, added up from the times of one count: about 29 s for `table` at 12, 16.5 s for `legendre` at 10, 5 s for `meissel` at 11 and 18 s for `--compare` at 10.

### Which is fastest in each language

On one thread the order is not the same:

- **Python:** `meissel` is the fastest at N = 8, 9 and 10. At N = 11 `meissel` and `table` are level.
- **Rust:** `table` is the fastest from N = 9 on (at N = 8 `table` and `meissel` take the same 0.001 s), and the gap widens with N.

The sieve makes most of the difference. Take N = 11, one thread: `table` takes 80.3 million steps and `meissel` 45.4 million, so `meissel` takes 57% of the steps of `table`. The sieve of `meissel` takes 0.068 s in Rust, two thirds of the time of the whole `table` (0.103 s). In Python it takes 0.65 s, one seventh of the time of `table` (4.5 s). Each step of the recursion costs about 1.5 to 1.8 times as much as a step of `table` in both languages, so the fewer steps save little or nothing. The parts of `meissel` were timed in separate runs, in Rust with a separate and slightly slower build, so small differences between these ratios mean nothing. Why a step of the recursion costs more was not measured.

### What threads change

**One count, Rust**, on 1, 4, 8, 16 and 32 threads. The machine has 16 cores and 32 threads. The times on 4, 8 and 16 threads are from one run each.

| Method and N  | 1 thread | 4      | 8      | 16     | 32     |
| ------------- | -------- | ------ | ------ | ------ | ------ |
| `legendre` 12 | 29.6 s   | 7.5 s  | 3.8 s  | 2.0 s  | 1.9 s  |
| `legendre` 13 | 268 s    | 69.2 s | 35.3 s | 18.3 s | 18.1 s |
| `meissel` 12  | 1.34 s   | 0.79 s | 0.70 s | 0.67 s | 0.66 s |
| `meissel` 13  | 9.1 s    | 5.0 s  | 4.3 s  | 3.9 s  | 4.0 s  |
| `table` 14    | 15.1 s   | 4.9 s  | 4.0 s  | 3.6 s  | 3.8 s  |
| `table` 15    | 79 s     | 26.7 s | 24.8 s | 22.9 s | 24.0 s |
| `table` 16    | 427 s    | 139 s  | 134 s  | 128 s  | 136 s  |

- **`legendre` gains the most:** at N = 13, 32 threads are 15 times as fast as one.
- **`meissel` gains 2.3 times at N = 13.** Its recursion gains 16 times (6.4 s to 0.39 s), but its sieve stays on one thread. In the separate build with timers the sieve is 3.4 of its 3.9 s on 32 threads (4.0 s in the table).
- **`table` gains 3.1 to 4.0 times** at N = 14 to 16. Most of the gain is there at 4 threads. 16 were the fastest, and 32 are 5 to 6% slower than 16; `RAYON_NUM_THREADS=16` sets 16. Why the gain stops was not measured.
- **Threads do not change the winner at the large sizes.** With all 32 threads `table` is the fastest from N = 10 on (0.012 s against 0.016 for `meissel` at 10, 0.039 against 0.079 at 11). At N = 13 it takes 0.56 s, `meissel` 4.0 s and `legendre` 18.1 s. Below N = 10 all three take a few thousandths of a second.

### Repeated questions

For the methods `legendre` and `meissel` the figures below count the different questions (y, b), and how often each one is asked on average. For the method `table` they count the cells, and how often each one is updated on average.

| N   | Method     | Steps     | Different questions, or cells | Steps for each |
| --- | ---------- | --------- | ----------------------------- | -------------- |
| 6   | legendre   | 29,913    | 3,997                         | 7.5            |
| 6   | table      | 24,652    | 1,999                         | 12.3           |
| 6   | meissel    | 2,362     | 1,633                         | 1.4            |
| 7   | legendre   | 251,796   | 15,632                        | 16.1           |
| 7   | table      | 122,586   | 6,323                         | 19.4           |
| 7   | meissel    | 15,539    | 6,591                         | 2.4            |
| 8   | legendre   | 2,194,699 | 60,672                        | 36.2           |
| 8   | table      | 614,552   | 19,999                        | 30.7           |
| 8   | meissel    | 108,184   | 26,110                        | 4.1            |

The repeats of both recursions grow with every digit, those of `meissel` from a much lower start. And the 30.7 updates of `table` are not repeats: each update is for another prime. But they are many, and most are not needed: of the 614,552 updates at 10^8, the count depends on only 122,813, one in five. (Start from the last update of the cell x. It needs the two values it reads, those need the updates that made them, and so on. The others are never used.) That is the price of updating every cell that is not settled.

### Which method to choose

The times below are for one count, π(x) alone, unless a whole run is named. They are of the Rust program unless Python is named.

**For 10^6: `table`, or any other.** At this size both programs print `0.0 s` for every method, so the time does not decide. `meissel` takes by far the fewest steps, 2,362 against 24,652 and 29,913. `table` is the default and needs nothing else to be chosen.

**For 10^8 to 10^10: `table`, or `meissel` in Python.** In Python `meissel` is a little faster and `table` needs less memory: at 10^10 the difference is 0.2 seconds and 20 MiB, on one thread. In Rust, from 10^9 on, `table` is faster and needs less memory.

**For 10^12: `table`.** It is the fastest in Rust, and in Python it is the only method that goes this far.

**For 10^13: `table`, in Rust.** Python stops at 10^12. On 32 threads `table` takes 0.56 s with about 50 MiB, `meissel` 4.0 s with 2.2 GiB, and `legendre` 18.1 s.

**For 10^15: `table`, in Rust.** It is the only method that gets there. It makes 58,304,573,241 steps at 10^15, which takes 24 s on 32 threads and 79 s on one. A whole run takes 27.7 s and about 485 MiB. The other two stop at 10^13, and here is why they would not do:

- **`meissel`** would sieve up to 10^10. At five bytes for each number, one for the sieve and four for π(n), that is about 47 GiB.
- **`legendre`** took 268 s at 10^13 on one thread, and one digit more takes it about 9.1 times as long. Going by that growth, 10^15 would take about 6 hours on one thread, and about 26 minutes on 32 (18.1 s · 9.3²). These are guesses, not measurements.

So the method with the fewest steps at 10^6 is the wrong one at 10^15.

**For 10^16: `table` in Rust, with `--yes`.** A whole run took 2 min 38 s on 32 threads and needed 1.5 GiB.

**For more than 10^16: not possible here.** A fourth method, LMO, is planned. It is named after Lagarias, Miller and Odlyzko [4].

## Correctness

The number of primes up to 10^k is sequence A006880 [1] of the OEIS, the On-Line Encyclopedia of Integer Sequences:

| k     | 1   | 2   | 3   | 4     | 5     | 6      | 7       | 8         | 9          | 10          | 11            | 12             |
| ----- | --- | --- | --- | ----- | ----- | ------ | ------- | --------- | ---------- | ----------- | ------------- | -------------- |
| π(10^k) | 4 | 25 | 168 | 1,229 | 9,592 | 78,498 | 664,579 | 5,761,455 | 50,847,534 | 455,052,511 | 4,118,054,813 | 37,607,912,018 |

| k       | 13              | 14                | 15                 | 16                  |
| ------- | --------------- | ----------------- | ------------------ | ------------------- |
| π(10^k) | 346,065,536,839 | 3,204,941,750,802 | 29,844,570,422,669 | 279,238,341,033,925 |

Every count of the runs under [Time and memory](#time-and-memory), in both languages, equals the one in these tables. The programs do not know these numbers and do not compare with them. If they held them, a match would prove nothing. They can compare their methods with each other: `--compare` stops with exit code 3 when two of them disagree. For `legendre` and `meissel` agreement is weaker evidence than it looks, since they share the recursion.

The tests of both programs compare each method with a plain sieve for every x from 0 to 10,000, and next to the squares and cubes of the primes up to 97, where a wrong rounding would show. They also check the steps at 10^6, 10^7 and 10^8, and compare the text of the files at N = 6. In the measuring session, 43 files of each program were equal byte for byte. A test in `../tests/test_primepi_readme.py` works out many numbers of this page again, such as the example, the steps and the limits, and holds the ones that take too long as fixed values. It checks no time and no memory. For coverage and mutation results see the root README sections [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

The Python program needs only Python. `primepi/install_deps.sh` installs what its tests need. For Rust, `primepi/primepi-rs/install_deps.sh` installs the toolchain and tools. The common targets (`make lint`, `make test`, `make coverage`) are described in the root [Quick Reference](../README.md#quick-reference). `make mutants` runs mutation testing in `primepi/` and in `primepi/primepi-rs/`; `make run` in `primepi/` starts the Python program, and `make primepi`, `make install` and `make bench` serve the Rust one.

## References

1. OEIS [A006880](https://oeis.org/A006880): number of primes below 10^n.
2. H. Riesel, _Prime Numbers and Computer Methods for Factorization_, Birkhäuser, DOI 10.1007/978-0-8176-8298-9. Its first chapter counts primes with the formulas of Legendre and Meissel. The book also treats the prime number theorem.
3. E. Meissel, "Ueber die Bestimmung der Primzahlenmenge innerhalb gegebener Grenzen", _Mathematische Annalen_ 2 (1870) 636-642, DOI 10.1007/BF01444045.
4. J. C. Lagarias, V. S. Miller and A. M. Odlyzko, "Computing π(x): the Meissel-Lehmer method", _Mathematics of Computation_ 44 (1985) 537-560, DOI 10.1090/S0025-5718-1985-0777285-5.
