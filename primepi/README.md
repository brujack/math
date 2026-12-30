# primepi

[![primepi-py](https://github.com/brujack/math/actions/workflows/primepi-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/primepi-py.yml)
[![primepi-rs](https://github.com/brujack/math/actions/workflows/primepi-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/primepi-rs.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/primepi/python.json)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/primepi/rust.json)

Counts the primes up to 10^N exactly, without listing them. It can do so by three methods, and it shows what each one costs. This is the Python program; a Rust program follows. Part of the [math repository](../README.md).

## What it computes

A prime is a whole number above 1 that only 1 and itself divide: 2, 3, 5, 7, 11, … The number of primes up to x is written π(x). There are 4 primes up to 10, so π(10) = 4. (This π is only a name for the count. It has nothing to do with circles.)

The plain way to find π(x) is to list the primes and count them. Up to 10^12 there are 37,607,912,018, so the list is long. The three methods here find the same number without the list. They are `legendre`, `table` and `meissel`. `table` is the default. If you only want the count, use it and read no further. If you want to know why there are three, read [The mathematics](#the-mathematics).

Beside each count stands x/ln x, where ln is the natural logarithm. The prime number theorem [2] says that π(x) divided by x/ln x comes as close to 1 as you like when x is large enough. The column `error` shows how slowly that happens: at 10^6 the estimate is still 7.79% too low. A minus sign means too low and a plus sign too high. The error belongs to the estimate before it is rounded: at 10 the estimate is 4.34, shown as 4.

## Quick start

Python (standard library only). The program writes a file in the current folder.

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

A step is one small piece of a method's work, and `sieved to` is work that the steps do not count. Both are explained under [Steps](#steps). The program also prints the time of each row. It does so on standard error, a second output that programs use for messages. It is not shown here.

## The mathematics

### Definitions

- **N and x.** The program counts up to x = 10^N. The mathematics works for any whole number x ≥ 2.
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
- **A question is settled** when no composite number up to y is left. Then the answer is just a count of primes, and no more crossing out is needed to find it. Suppose the multiples of 2, 3 and 5 are crossed out. The next prime is 7, and the first composite number still there is 7 · 7 = 49. So below 49 only the 1 and the primes from 7 on are left. Up to there a count of primes gives the answer.
- **A cell** is a place in memory for one number y. It holds the count for y as it stands after the primes used so far.

The methods differ in how they answer the questions.

**`legendre` asks each question when it needs the answer.** To answer one, it asks smaller ones, and so on down. This is called a recursion. It is the plain idea, and the other two are built on it.

- _What it gains:_ it is short, and it needs little memory: a sieve up to √x.
- _What it pays:_ it forgets its answers and asks the same questions again. At 10^8 it asks each different question 36.2 times on average. It also goes on asking when a question is settled.
- _When to use it:_ to understand the other two. For small x it even takes fewer steps than `table`, from N = 2 to N = 5.

**`table` turns the recursion around.** It keeps one cell for each y that can turn up. It takes one prime after the other, and for each prime it updates every cell that is not settled yet. So each answer is there when it is needed.

- _What it gains:_ no question is asked twice, and a settled cell is never touched again. Of the three methods its steps grow most slowly from N = 5 on.
- _What it pays:_ it updates a cell that is not settled even when the final count does not depend on it. At 10^8 each cell is updated 30.7 times on average, and the count depends on only one in five of these updates. So `table` takes more steps than `legendre` from N = 2 to N = 5, and more steps than `meissel` from N = 2 to N = 12.
- _When to use it:_ whenever the count is what you want. It is the default, and because its steps grow most slowly it is also the method for very large x. [Which method to choose](#which-method-to-choose) works this out for 10^6 and for 10^15.

**`meissel` keeps the recursion and adds one rule.** When a question is settled, it reads the answer from a sieve and does not ask further.

- _What it gains:_ the fewest steps of the three from N = 2 to N = 12.
- _What it pays:_ a larger sieve, up to about x^(2/3) where `legendre` needs √x. The sieve takes time and, above all, memory. And `meissel` still forgets its answers. At 10^8 it asks each different question 4.1 times on average, and this number goes up with N.
- _When to use it:_ to see how much one rule saves. In this Python program it is also a little faster than `table` at N = 8 to 10, by 0.3 seconds at N = 10.

Two lessons come out of the comparison. The figures are under [Performance](#performance).

1. **Fewer steps is not less time.** At N = 11 `meissel` takes 45 million steps and `table` 80 million, and both need about 4.5 seconds. A sieve is work too, and a step does not cost the same in every method.
2. **What grows most slowly wins in the end.** `meissel` starts far ahead in steps. From N = 9 on its steps grow about 8 times with each digit and those of `table` about 5 times. At N = 13 `table` takes the fewest.

Why does the recursion not simply remember its answers? It could, and at 10^8 it would need to remember only 60,672 of them, but `table` is that idea in a form that never has to search for a remembered answer.

### legendre: count what survives crossing out

In words: cross out the multiples of every prime up to √x. Every composite number up to x is then gone. The reason is that a composite number n is a · b with both a and b above 1. They cannot both be above √n, so n has a prime factor of at most √n, and √n ≤ √x.

What is left is the number 1 and the primes above √x. The primes up to √x are gone too, because each is a multiple of itself. Let a = π(√x) be how many there are. Take what is left, add the a primes back, and leave out the 1:

    π(x) = φ(x, a) + a − 1

Now φ. Sort the numbers that are crossed out by their smallest prime factor. Those whose smallest prime factor is p_i are p_i · m, where m is at most y/p_i and has none of the first i − 1 primes as a factor. There are φ(⌊y/p_i⌋, i − 1) such m. Take them away for i = 1, 2, …, b:

    φ(y, b) = y − φ(⌊y/p_1⌋, 0) − φ(⌊y/p_2⌋, 1) − … − φ(⌊y/p_b⌋, b − 1)

This is the recursion: each φ on the right is worked out in the same way.

One rule makes it stop early. Write z = ⌊y/p_i⌋. If z < p_i, then every number from 2 to z has a prime factor below p_i and is crossed out. Only the 1 is left, so the term is 1. The later terms divide y by larger primes that are still at most y, so they are 1 as well. (All b primes are at most y: at the start they are at most √x, and further down φ(z, i − 1) is only worked out when z ≥ p_i.) The program takes them all away at once.

### The fact that both faster methods use

**A composite number below p² has a prime factor below p.** This is the reason from above once more: the smallest prime factor of a composite number n is at most √n, and √n < p when n < p².

So once the primes below p have done their crossing out, every composite number below p² is gone. For a number v < p² we know what is left up to v: the 1 and the primes from p to v. Nothing is left to work out except to count primes. The question is settled.

`table` uses this fact to leave cells alone. `meissel` uses it to stop the recursion.

### table: fill in every value from the bottom

In words: the recursion divides x by a prime, rounds down, divides by another prime, rounds down, and so on. Dividing step by step gives the same as dividing once:

    ⌊⌊x/a⌋/b⌋ = ⌊x/(a · b)⌋

For example ⌊⌊100/3⌋/2⌋ = ⌊33/2⌋ = 16 and ⌊100/6⌋ = 16. The reason: a whole number q is at most ⌊x/a⌋/b exactly when q · b is at most ⌊x/a⌋. Since q · b is whole, that is the same as q · b ≤ x/a, or q ≤ x/(a · b). Both sides are the largest such q. So every number that turns up is ⌊x/k⌋ for some whole number k.

There are few of these. For k up to √x there are at most √x of them. For larger k the value ⌊x/k⌋ is itself at most √x. Together there are about 2√x: for x = 10^8 only 19,999. So keep one cell for each. (The program keeps one value twice for some x, see [Algorithm](#algorithm).)

The cell for v holds S(v): _how many of the numbers 2, 3, …, v are not crossed out yet_. This time a prime does not cross out itself, only its larger multiples. At the start nothing is crossed out, so S(v) = v − 1. Then take each prime p up to √x in order, and update each cell with v ≥ p²:

    new S(v) = S(v) − (S(⌊v/p⌋) − S(p − 1))

Why is this right? The numbers that p is the first to cross out are p · m, where m runs from p to ⌊v/p⌋ and no prime below p divides m. S(⌊v/p⌋) counts the numbers up to ⌊v/p⌋ that are not crossed out yet. S(p − 1) counts those below p, which are the primes below p. The difference is the number of these m.

After the last prime only primes are left, so S(x) = π(x).

Three details:

- **Only the cells with v ≥ p² change.** Below p² no composite number is left, by the fact above. Such a cell is settled: S(v) = π(v). Every other cell is updated.
- **The largest v goes first.** The update of v reads the smaller cell ⌊v/p⌋, which must still hold its value from before p.
- **No sieve is needed.** The program goes through every number n from 2 to ⌊√x⌋. When the turn of n comes, the cells n and n − 1 are settled. So n is prime exactly when S(n) and S(n − 1) differ, and only then is there anything to cross out.

This is Legendre's φ in another form. After the first i primes, for every v ≥ p_i,

    S(v) = φ(v, i) + i − 1

because S does not count the 1 and keeps the i primes themselves. Put this into the update, with p = p_i and S(p − 1) = i − 1. It becomes φ(v, i) = φ(v, i − 1) − φ(⌊v/p_i⌋, i − 1), which takes away exactly the numbers whose smallest prime factor is p_i.

### meissel: look settled answers up

In words: use Legendre's recursion, but stop as soon as the answer is only a count of primes, and read that count from a sieve.

Take a term φ(z, i − 1) of the recursion, with z = ⌊y/p_i⌋ and p_i ≤ z < p_i². The first i − 1 primes have done their crossing out, and z is below p_i². By the fact above, the 1 and the primes from p_i to z are left. There are π(z) primes up to z. Leave out the first i − 1 of them and add the 1:

    φ(z, i − 1) = π(z) − (i − 1) + 1

How far must the sieve reach? z is at most x/p_i, and z is below p_i². So z · z · z is below (x/p_i) · (x/p_i) · p_i² = x², which means z < x^(2/3). The program sieves up to ⌊x/⌊∛x⌋⌋, which is about x^(2/3). It is never too small, because ⌊∛x⌋ is at most ∛x, and dividing by less gives more.

Books often give Meissel's formula [3] in another form. It uses the rule only at the top of the recursion, where the terms divide x itself. There z = ⌊x/p_i⌋ is below p_i² exactly when p_i is above ∛x. Let a = π(∛x) now. Each looked-up term is φ(⌊x/p_i⌋, i − 1) = (π(⌊x/p_i⌋) − i + 1) + 1. By the recursion, φ(x, π(√x)) is φ(x, a) less the terms for i = a + 1, …, π(√x). Collect these terms. The "+ 1" at the end of each adds up to π(√x) − a. That turns the π(√x) − 1 of Legendre's formula into a − 1:

    π(x) = φ(x, a) + a − 1 − P2

    P2 = the sum of π(⌊x/p_i⌋) − i + 1 for i from a + 1 to π(√x)

P2 has a meaning. It counts the numbers up to x that are the product of two primes, both above ∛x: the term for i pairs p_i with each prime from p_i to x/p_i.

This program has no separate P2. It applies the rule at every level of the recursion. That covers the top and saves more below it. The steps at 10^8 show how much:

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

The counts and the steps are exact. The program uses only whole numbers for them, and whole numbers in Python have no size limit. Square roots come from the whole-number function `math.isqrt`. The cube root starts from a decimal guess and is then corrected with whole numbers.

Only `x/ln x` and `error` use decimal numbers (64-bit floating point). They are shown rounded, `x/ln x` to a whole number and `error` to two decimals. x/ln x is an estimate by nature.

## Algorithm

The program counts π(10^k) for each k from 1 to N, each one from the beginning.

- **`legendre` and `meissel`** share one recursive function. A switch says whether it may look answers up. The sieve holds one byte for each number. Beside it stands a list with π(n) for each n, four bytes each, and a list of the primes up to √x.
- **`table`** keeps two lists. One has the cells for v = 1, 2, …, ⌊√x⌋, the other the cells for v = ⌊x/k⌋ with k = 1, 2, …, ⌊√x⌋. So each cell is found directly by its number. When ⌊x/⌊√x⌋⌋ equals ⌊√x⌋, as at 10^8, that one value has a cell in both lists. Both are updated, and each update is a step. At x = 100 this makes 35 steps instead of 33.

Everything runs on one thread, so on one processor core at a time. Nothing on this page says how the methods compare on more.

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
```

| Argument          | Meaning                                                                                            |
| ----------------- | -------------------------------------------------------------------------------------------------- |
| `N`               | Count up to 10^1, 10^2, …, 10^N. Asked for at a terminal; needed when standard input is not one.   |
| `--method METHOD` | `table` (the default), `legendre` or `meissel`.                                                    |
| `--compare`       | Count with all three methods and put their steps side by side. Not together with `--method`.       |
| `--show`          | Also print the lines of the file.                                                                  |
| `--yes`           | Accepted and ignored: no size is large enough to need a confirmation.                              |
| `--smoke`         | A quick check: `table` at N = 6. Takes no `N`, `--method` or `--compare`, and ignores `--show`.    |
| `-h`, `--help`    | Print the usage and exit 0.                                                                        |

The largest N is 12 for `table`, 11 for `meissel`, and 10 for `legendre` and `--compare`. The limits keep every run short: the longest takes about 29 s on the machine under [Performance](#time-and-memory). One digit more would take `table` or `legendre` about two minutes, going by their growth, and `meissel` would sieve up to 10^8, at five bytes for each number.

The file is `primepi_1eN_<method>.txt` or `primepi_1eN_compare.txt`, in the current folder. It holds no time and no date, so the same command always writes the same file. Its columns:

| Column      | Meaning                                                                                             |
| ----------- | --------------------------------------------------------------------------------------------------- |
| `x`         | How far the row counts.                                                                             |
| `pi(x)`     | The number of primes up to x, exact.                                                                |
| `x/ln x`    | The estimate, rounded.                                                                              |
| `error`     | How far the estimate is from the count, in percent of the count.                                    |
| `sieved to` | The largest number the method sieved. In the comparison it is the one of `meissel`.                 |
| `steps`     | The steps of the method. The comparison has a column for each method in its place.                   |

Each finished row prints its time on standard error, for example `10^10: 0.9 s`, and the last line there is the time of the whole run. With `--compare` each method has its own time.

Exit codes: 0 success; 1 N outside the range, an unusable answer at the prompt, a file or output that cannot be written, or Ctrl-C; 2 an error in the arguments; 3 `--compare` found two methods that disagree, which would be a fault in the program.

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

"Per extra digit" means from N to N + 1. The memory grows with √x or x^(2/3), and √10 is about 3.2 and 10^(2/3) about 4.6. The measured memory below agrees: without the 10 MiB of Python itself, `table` needs 9, 27 and 84 MiB at N = 10, 11 and 12, and `meissel` 6, 26 and 118 MiB at N = 9, 10 and 11. For `legendre` the growth is too small to see beside those 10 MiB. The growth of the steps comes from the next table, from N = 9 to 13: 9.0 to 9.2 times, 5.1 to 5.2 times, and 7.7 to 8.1 times.

### Steps

A step is one φ(y, b) worked out or looked up in `legendre` and `meissel`, and one update of a cell in `table`. The first question, φ(x, π(√x)), counts too. [The example](#one-example-by-hand) lists the 12 steps of `legendre` and the 6 of `meissel` at x = 100, and shows every update of `table`. Counting steps does not depend on the machine.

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

The figures with a star are above the largest N of this program. They come from a separate program that was written to check the design and counts by the same rules.

At N = 13 `table` has the fewest steps, and not before. Its steps can be counted without running it: each prime p up to r = ⌊√x⌋ updates min(r, ⌊x/p²⌋) cells of the list with v = ⌊x/k⌋, and r − p² + 1 cells of the list with v = 1, 2, …, r, if that is above 0.

This also shows why they grow about 5 times with each digit. There are about n/ln n primes up to n. So there are about 4 · x^(1/4)/ln x primes up to x^(1/4), and each updates half or more of the about 2√x cells. A larger prime p updates only x/p² cells, and x/p² falls so fast that all the larger primes together add less than 4 · x^(3/4)/ln x. The total is some number times x^(3/4)/ln x. The counted steps agree: divided by x^(3/4)/ln x they give 11.3 at N = 8, 11.4 at N = 10 and 11.4 at N = 12. One digit more makes x^(3/4) 5.6 times as large, and ln x grows a little too, for example by 11/10 from N = 10 to 11. That leaves 5.6 · 10/11 = 5.1 times.

**What the steps leave out:**

- **The sieve.** Its size stands in the column `sieved to`:

  | N   | `legendre` | `table` | `meissel`  |
  | --- | ---------- | ------- | ---------- |
  | 8   | 10,000     | 0       | 215,517    |
  | 9   | 31,622     | 0       | 1,000,000  |
  | 10  | 100,000    | 0       | 4,642,525  |
  | 11  | 316,227    | 0       | 21,547,080 |

- **What a step costs in time.** It is not the same in each method, as [the times](#time-and-memory) show.
- **The memory.** It is not work, but it can decide which method is usable. It stands beside the times.
- **The terms that are known to be 1.** The recursion takes them away together and does not count them.

### Time and memory

Measured on `workstation` (AMD Ryzen 9 7950X, Python 3.14.4), 2026-12-30, on one thread, one run at a time, with the machine otherwise almost idle (load below 1.3: on average, fewer than 1.3 programs were running or waiting to run). Most other READMEs of this repository were measured on another machine, `claude`, so do not compare their times with these. Each figure is the middle one of three runs and is for one count, π(10^N). The memory is the peak of the whole process, of which Python itself takes about 10 MiB.

| N   | `legendre`      | `table`        | `meissel`       | its sieve      | its recursion      |
| --- | --------------- | -------------- | --------------- | -------------- | ------------------ |
| 8   | 0.22 s, 11 MiB  | 0.03 s, 11 MiB | 0.02 s, 12 MiB  | —              | —                  |
| 9   | 1.8 s, 11 MiB   | 0.16 s, 13 MiB | 0.10 s, 16 MiB  | 0.03 s         | 0.06 s             |
| 10  | 14.6 s, 12 MiB  | 0.93 s, 19 MiB | 0.64 s, 36 MiB  | 0.14 s         | 0.49 s             |
| 11  | above its limit | 4.4 s, 37 MiB  | 4.5 s, 128 MiB  | 0.65 s         | 3.9 s              |
| 12  | above its limit | 23.5 s, 94 MiB | above its limit | —              | —                  |

What the figures show:

- **Fewer steps is not less time.** At N = 11 `meissel` takes 57% of the steps of `table` and about the same time. One part of the difference is the sieve, 0.65 of the 4.5 seconds. The other part is the cost of a step: 3.86 s for 45.4 million steps is about 85 billionths of a second each. For `table`, 4.4 s for 80.3 million is about 55. Why a step of the recursion costs more was not measured.
- **What grows most slowly wins in the end.** From N = 10 to 11 the time of `meissel` grows 7.0 times and that of `table` 4.7 times. `meissel` is the fastest at N = 8, 9 and 10, and at 11 the two are level. Where they cross depends on the language and the machine.
- **`legendre` is the slowest at every size measured.** At N = 10 it takes 11 times the steps of `table` and 16 times the time.
- **The sieve costs memory.** At N = 11 `meissel` needs 128 MiB and `table` 37 MiB.

To guess how long the next N takes, multiply the time of the last row: by about 8 for `legendre` (from N = 9 to 10), by about 5 for `table` (4.7 to 5.8 from N = 9 to 12), and by about 7 for `meissel` (6.4 to 7.0 from N = 9 to 11).

A run counts every smaller power of ten as well. Added up from the times above, a whole run takes about 29 s for `table` at 12, 17 s for `legendre` at 10, 5 s for `meissel` at 11 and 19 s for `--compare` at 10. These are the largest sizes.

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

Two things stand out. The repeats of both recursions grow with every digit, those of `meissel` from a much lower start. And the 30.7 updates of `table` are not repeats: each update is for another prime. But they are many, and most are not needed: of the 614,552 updates at 10^8, the count depends on only 122,813, one in five. (Start from the last update of the cell x. It needs the two values it reads, those need the updates that made them, and so on. The others are never used.) That is the price of updating every cell that is not settled.

### Which method to choose

**For 10^6: `table`, or any other.** At this size the program prints `0.0 s` for every method, so the time does not decide. `meissel` takes by far the fewest steps, 2,362 against 24,652 and 29,913. `table` is the default and needs nothing else to be chosen.

**For 10^8 to 10^10: `table` or `meissel`.** `meissel` is a little faster and `table` needs less memory. At 10^10 the difference is 0.3 seconds and 17 MiB.

**For 10^11 and above: `table`.** It is level in time at 10^11, needs less than a third of the memory, and only it goes on to 10^12.

**For 10^15: `table`.** This program stops at 10^12, so there is no measured time. What follows is an argument from growth:

- **Steps.** `table` takes 58,304,573,241 steps at 10^15, counted with the rule under [Steps](#steps). `meissel` took 2.9 billion at 10^13, and its steps grew about 8 times with each of the last digits. Two more digits give about 190 billion, more than three times as many. `legendre` had 132 billion at 10^13 and grows about 9 times for each digit, which gives about 11,000 billion.
- **Time.** If a step still cost what it cost at the largest N measured, `table` would need about an hour, `meissel` between four and five hours (the recursion at 85 billionths of a second a step, plus about five minutes for the sieve), and `legendre` more than ten days.
- **Memory.** `meissel` would sieve up to 10^10. At five bytes for each number, one for the sieve and four for π(n), that is about 47 GiB. The memory of `table` grows about 3.2 times for each digit. From the 94 MiB at 10^12 that gives about 3 GiB.

So the method with the fewest steps at 10^6 is the wrong one at 10^15.

A fourth method, LMO, is planned. It is named after Lagarias, Miller and Odlyzko [4].

## Correctness

The number of primes up to 10^k is sequence A006880 [1] of the OEIS, the On-Line Encyclopedia of Integer Sequences:

| k     | 1   | 2   | 3   | 4     | 5     | 6      | 7       | 8         | 9          | 10          | 11            | 12             |
| ----- | --- | --- | --- | ----- | ----- | ------ | ------- | --------- | ---------- | ----------- | ------------- | -------------- |
| π(10^k) | 4 | 25 | 168 | 1,229 | 9,592 | 78,498 | 664,579 | 5,761,455 | 50,847,534 | 455,052,511 | 4,118,054,813 | 37,607,912,018 |

Every count of the runs under [Time and memory](#time-and-memory) equals the one in this table. The program itself does not know these numbers and does not compare with them. If it held them, a match would prove nothing. What it can do is compare its methods with each other: `--compare` stops with exit code 3 when two of them disagree.

The tests in `test_primepi.py` compare each method with a plain sieve for every x from 0 to 10,000, and next to the squares and cubes of the primes up to 97, where a wrong rounding would show. They also compare the three methods with each other at random x, and the steps with fixed values at 10^6, 10^7 and 10^8. A test in `../tests/test_primepi_readme.py` works out the numbers of the example, the steps up to N = 8, the steps of `table` up to N = 13 and the repeats again and compares them with this page. It holds the steps of the other two methods for N = 9 to 13, and π(10^k) for k = 6 to 12, as fixed values. It checks no time and no memory. For coverage and mutation results see the root README sections [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

The program needs only Python. `primepi/install_deps.sh` installs what the tests need. The common targets (`make lint`, `make test`, `make coverage`) are described in the root [Quick Reference](../README.md#quick-reference). `make run` starts the program with its prompt, and `make mutants` runs mutation testing.

## References

1. OEIS [A006880](https://oeis.org/A006880): number of primes below 10^n.
2. H. Riesel, _Prime Numbers and Computer Methods for Factorization_, Birkhäuser, DOI 10.1007/978-0-8176-8298-9. Its first chapter counts primes with the formulas of Legendre and Meissel. The book also treats the prime number theorem.
3. E. Meissel, "Ueber die Bestimmung der Primzahlenmenge innerhalb gegebener Grenzen", _Mathematische Annalen_ 2 (1870) 636-642, DOI 10.1007/BF01444045.
4. J. C. Lagarias, V. S. Miller and A. M. Odlyzko, "Computing π(x): the Meissel-Lehmer method", _Mathematics of Computation_ 44 (1985) 537-560, DOI 10.1090/S0025-5718-1985-0777285-5.
