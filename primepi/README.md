# primepi

[![primepi-py](https://github.com/brujack/math/actions/workflows/primepi-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/primepi-py.yml)
[![primepi-rs](https://github.com/brujack/math/actions/workflows/primepi-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/primepi-rs.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/primepi/python.json)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/primepi/rust.json)

In 1885 the astronomer Ernst Meissel announced how many primes there are up to 1,000,000,000. He had no computer. After what a later paper calls "an enormous calculation" [[4](#references)] his answer was 50,847,478.

It is wrong. There are 56 more.

He was in good company. In 1959 D. H. Lehmer counted up to 10^10 with a computer, an IBM 701, and got one prime too many. Later J. Bohman's computer count up to 10^13 was 941 too small [[4](#references)]. You cannot see from such a number that it is wrong.

The Rust program here counts up to 10^10 in 0.003 seconds ([our results](#performance)). But fast and wrong is still wrong. So this README has two questions:

1. How can you count primes without listing them?
2. How do you know that your count is right?

**What you need:** school mathematics up to about grade 11: powers, square and cube roots, and a steady hand with formulas. All other notation is explained where you meet it. Three of the four methods below are short. The last one, `lmo`, is long; take a pencil for it, or read only its first paragraphs and come back another day.

There are two programs, one in Python and one in Rust. They give the same counts, the same steps and the same files. They differ in speed and in how far they count. They are part of the [math repository](../README.md).

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

A prime is a whole number above 1 that only 1 and itself divide: 2, 3, 5, 7, 11, … The number of primes up to x is written π(x). There are 4 primes up to 10, so π(10) = 4. (This π is only a name for the count. It has nothing to do with circles.)

The plain way to find π(x) is to list the primes and count them. Picture a sheet of paper with the numbers from 1 to 100 on it, ten rows of ten. Cross out every multiple of 2 except 2 itself, then of 3, of 5 and of 7, and the primes are left (and the 1, which is not a prime). For 100 that takes a few minutes. Up to 10^12 there are 37,607,912,018 primes, and the sheet would need 10^12 numbers.

The four methods here find the same number without the sheet. They are `legendre`, `table`, `meissel` and `lmo`. `lmo` is the default. If you only want the count, use it, in the Rust program if you can; [Usage](REFERENCE.md#usage) has the limits. To know why there are four, read [Ways to solve it](#ways-to-solve-it).

Beside each count stands x/ln x, where ln is the natural logarithm. The prime number theorem [2] says that π(x) divided by x/ln x comes as close to 1 as you like when x is large enough. The column `error` shows how slowly that happens: at 10^6 the estimate is still 7.79% too low. A minus sign means too low and a plus sign too high. The error belongs to the estimate before it is rounded: at 10 the estimate is 4.34, shown as 4.

## How it works

### Definitions

- **N and x.** A run counts up to x = 10^N. The mathematics works for any whole number x ≥ 2.
- **π(x)** is the number of primes up to x. The primes up to 20 are 2, 3, 5, 7, 11, 13, 17 and 19, so π(20) = 8.
- **p_1, p_2, p_3, …** are the primes in order: p_1 = 2, p_2 = 3, p_3 = 5, p_4 = 7.
- **A composite number** is a whole number above 1 that is not prime. Its _smallest prime factor_ is the smallest prime that divides it. For 35 = 5 · 7 it is 5.
- **⌊q⌋** is q rounded down to a whole number: ⌊100/7⌋ = 14. There are ⌊y/p⌋ multiples of p in 1, 2, …, y.
- **√x and ∛x** are the square root and the cube root: √100 = 10, ∛1000 = 10. x^(2/3) is the square of ∛x: 1000^(2/3) = 100.
- **φ(y, b)** is how many of the numbers 1, 2, …, y have none of the first b primes as a factor. In other words: write down 1 to y, cross out the multiples of p_1, …, p_b, and count what is left. For φ(20, 2) cross out the multiples of 2 and 3. Left are 1, 5, 7, 11, 13, 17 and 19, so φ(20, 2) = 7. The number 1 is always left. With b = 0 nothing is crossed out, so φ(y, 0) = y.
- **A sieve up to n** is a list that says for each number up to n whether it is prime. It is made by crossing out the multiples of each prime.

### The fact that the three faster methods use

**A composite number below p² has a prime factor below p.** The reason: the smallest prime factor of a composite number n is at most √n, and √n < p when n < p².

So once the primes below p have done their crossing out, every composite number below p² is gone. For a number v < p² we know what is left up to v: the 1 and the primes from p to v. Nothing is left to work out except to count primes. The question is [settled](#ways-to-solve-it).

`table` uses this fact to leave cells alone. `meissel` uses it to stop the recursion. `lmo` uses it to answer some of its questions.

### Precision

The counts and the steps are exact. Both programs use only whole numbers for them. Whole numbers in Python have no size limit. The Rust program uses 64-bit whole numbers, which reach about 1.8 · 10^19; its largest x is 10^19. The running sum of the leaves in `lmo` is below 0 at times and above 2^63 at others, so there the Rust program adds in 128 bits. The largest step counts are about 3 · 10^11 for `table` at 10^16, 1.3 · 10^11 for `legendre` at 10^13 and 1.1 · 10^11 for `lmo` at 10^19. Square roots come from a whole-number function, `math.isqrt` or `u64::isqrt`. The cube root starts from a decimal guess and is then corrected with whole numbers.

`x/ln x` is worked out in whole numbers too, in both programs, with ln 10 written to 19 digits. It is rounded to a whole number. A 64-bit decimal number (floating point) would give wrong last digits from N = 18 on. Only `error` uses such a decimal number. It is rounded to two decimals. x/ln x is an estimate by nature.

## Ways to solve it

All four rest on one idea: _cross out the multiples of the small primes, and count what is left_. The count of what is left can be worked out without writing the numbers down, by asking the same kind of question about smaller numbers. Three words are needed:

- **A question** is: "how many numbers up to y are left when the first b primes have crossed out their multiples?" The answer is φ(y, b). Another y or another b makes another question.
- **A question is settled** when no composite number up to y is left. Then the answer is just a count of primes, and no more crossing out is needed to find it. Suppose the multiples of 2, 3 and 5 are crossed out. The next prime is 7, and the first composite number still there is 7 · 7 = 49. So below 49 only the 1 and the primes from 7 on are left. Up to there a count of primes gives the answer. `meissel` and `lmo` look such answers up in a list of primes. They do so for the smaller questions only: the first one, about x itself, is always worked out.
- **A cell** is a place in memory for one number y. It holds the count for y as it stands after the primes used so far.

The methods differ in how they answer the questions.

**Try it first:** go back to the sheet with the numbers 1 to 100, and this time cross out every multiple of 2 and of 3, with 2 and 3 themselves. How many numbers are left? Find it with arithmetic only, and do not write the 100 numbers down.

<details>
<summary>The answer</summary>

There are 50 multiples of 2 and 33 multiples of 3. But 100 − 50 − 33 = 17 takes the multiples of 6 away twice, and there are 16 of them. So 17 + 16 = 33 numbers are left. In the notation above, φ(100, 2) = 33.

You have just done what all four methods do: you counted what is left, and you never saw the sheet.

</details>

### legendre: count what survives crossing out

**`legendre` asks each question when it needs the answer.** To answer one, it asks smaller ones, and so on down. This is called a recursion. It is the plain idea, and the other three are built on it.

- _What it gains:_ it is short, and it needs little memory: a sieve up to √x.
- _What it pays:_ it forgets its answers and asks the same questions again. At 10^8 it asks each different question 36.2 times on average. It also goes on asking when a question is settled.
- _When to use it:_ to understand the other three. From N = 2 to N = 5 it even takes fewer steps than `table`.

In words: cross out the multiples of every prime up to √x. Every composite number up to x is then gone. The reason is that a composite number n is a · b with both a and b above 1. They cannot both be above √n, so n has a prime factor of at most √n, and √n ≤ √x.

What is left is the number 1 and the primes above √x. The primes up to √x are gone too, because each is a multiple of itself. Let a = π(√x) be how many there are. Take what is left, add the a primes back, and leave out the 1:

    π(x) = φ(x, a) + a − 1

Now φ. Sort the numbers that are crossed out by their smallest prime factor. Those whose smallest prime factor is p_i are p_i · m, where m is at most y/p_i and has none of the first i − 1 primes as a factor. There are φ(⌊y/p_i⌋, i − 1) such m. Take them away for i = 1, 2, …, b:

    φ(y, b) = y − φ(⌊y/p_1⌋, 0) − φ(⌊y/p_2⌋, 1) − … − φ(⌊y/p_b⌋, b − 1)

This is the recursion: each φ on the right is worked out in the same way.

One rule makes it stop early. Write z = ⌊y/p_i⌋. Suppose z < p_i. Then every number from 2 to z has a prime factor below p_i, so it is crossed out. Only the 1 is left, and the term is 1. The later terms divide y by larger primes, so their z is no larger and they are 1 as well. The program takes all of them away at once. (Those primes are at most y: at the start all b primes are at most √x, and further down φ(z, i − 1) is only worked out when z ≥ p_i.)

### table: fill in every value from the bottom

`legendre` is right, but it forgets. The same small question comes up again and again, and each time it starts anew. **Try it first:** how would you stop it from doing the same work twice?

**`table` turns the recursion around.** It keeps one cell for each y that can turn up. It takes one prime after the other, and for each prime it updates every cell that is not settled yet. So each answer is there when it is needed.

- _What it gains:_ no question is asked twice, and a settled cell is never touched again. From N = 5 on its steps grow more slowly than those of `legendre` and `meissel`.
- _What it pays:_ it updates a cell that is not settled even when the final count does not depend on it. At 10^8 each cell is updated 30.7 times on average, and the count depends on only one in five of these updates. So `table` takes more steps than `legendre` from N = 2 to N = 5, and more steps than `meissel` from N = 2 to N = 12.
- _When to use it:_ to check `lmo` by a method that works in another way. It has no sieve and does not cut the recursion off, so a mistake in those parts of `lmo` cannot be in it. It is also much shorter to read than `lmo`. In the Python program at N = 12 it needs less memory, 96 MiB against 128, but it takes 18 times as long.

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
- **For each prime the largest v goes first.** The update of v reads the smaller cell ⌊v/p⌋, which must still hold its value from before p.
- **No sieve is needed.** The program goes through every number n from 2 to ⌊√x⌋. When the turn of n comes, all primes below n have been used, so no composite number below n² is left. Both n − 1 and n are below n², so their cells are settled. So n is prime exactly when S(n) and S(n − 1) differ, and only then is there anything to cross out.

This is Legendre's φ in another form. After the first i primes, for every v ≥ p_i,

    S(v) = φ(v, i) + i − 1

because S does not count the 1 and keeps the i primes themselves. Put this into the update, with p = p_i and S(p − 1) = i − 1. It becomes φ(v, i) = φ(v, i − 1) − φ(⌊v/p_i⌋, i − 1), which takes away exactly the numbers whose smallest prime factor is p_i.

### meissel: look settled answers up

`table` never repeats itself, but it fills in many cells that nobody asks for. There is another way to save work: go back to `legendre`, and see where its questions become easy. Meissel published his rule for this in 1870 [[3](#references)]. With his way of counting he reached 10^9 on paper.

**`meissel` keeps the recursion and adds one rule.** When a question is settled, it reads the answer from a sieve and does not ask further.

- _What it gains:_ fewer steps than `legendre` and `table` from N = 2 to N = 12.
- _What it pays:_ a larger sieve, up to about x^(2/3) where `legendre` needs √x. The sieve takes time and, above all, memory. And `meissel` still forgets its answers. At 10^8 it asks each different question 4.1 times on average, and this number goes up with N.
- _When to use it:_ to see how much one rule saves. In the Python program, on one thread, it is also a little faster than `table` at N = 8 to 10, by 0.2 seconds at N = 10. In the Rust program `table` is ahead from N = 9 on. `lmo` is faster than both.

In words: use Legendre's recursion, but stop as soon as the answer is only a count of primes, and read that count from a sieve.

Take a term φ(z, i − 1) of the recursion, with z = ⌊y/p_i⌋ and p_i ≤ z < p_i². The first i − 1 primes have done their crossing out, and z is below p_i². By the fact above, the 1 and the primes from p_i to z are left. There are π(z) primes up to z. Leave out the first i − 1 of them and add the 1:

    φ(z, i − 1) = π(z) − (i − 1) + 1

How far must the sieve reach? z is at most x/p_i, and z is below p_i². So z · z · z is below (x/p_i) · (x/p_i) · p_i² = x², which means z < x^(2/3). The program sieves up to ⌊x/⌊∛x⌋⌋, which is about x^(2/3). It is never too small, because ⌊∛x⌋ is at most ∛x, and dividing by less gives more.

Books often give Meissel's formula [3] in another form. It uses the rule only at the top of the recursion, where the terms divide x itself. Such a term has z = ⌊x/p_i⌋, and z is below p_i² exactly when p_i is above ∛x. So let a now be π(∛x): the terms after the first a are looked up. Each looked-up term is φ(⌊x/p_i⌋, i − 1) = (π(⌊x/p_i⌋) − i + 1) + 1. By the recursion, φ(x, π(√x)) is φ(x, a) less the terms for i = a + 1, …, π(√x). Collect these terms. The "+ 1" at the end of each adds up to π(√x) − a. That turns the π(√x) − 1 of Legendre's formula into a − 1:

    π(x) = φ(x, a) + a − 1 − P2

    P2 = the sum of π(⌊x/p_i⌋) − i + 1 for i from a + 1 to π(√x)

P2 has a meaning. It counts the numbers up to x that are the product of two primes, both above ∛x: the term for i pairs p_i with each prime from p_i to x/p_i.

`meissel` has no separate P2. It applies the rule at every level of the recursion. That covers the top and saves more below it. The steps at 10^8 show how much; a term that is looked up is one step:

| The rule is used                   | Steps     |
| ---------------------------------- | --------- |
| at no level (`legendre`)           | 2,194,699 |
| at the top only (the form with P2) | 598,435   |
| at every level (`meissel`)         | 108,184   |

### lmo: stop the recursion early and answer the rest in one pass

`meissel` asks few questions, but its list of primes must reach far, and it needs much memory. In 1985, one hundred years after Meissel announced his count, J. C. Lagarias, V. S. Miller and A. M. Odlyzko showed how to keep the few questions and lose the long list [[4](#references)].

**`lmo` cuts the recursion off early.** It opens a question only while the number that x has been divided by is small. It answers all the questions that are left while one sieve runs past.

- _What it gains:_ the fewest steps of the four from N = 5 on, and they grow most slowly. In the Rust program it also needs very little memory, because for large x it never holds the whole sieve, only small pieces of it.
- _What it pays:_ it is the longest of the four to explain and to program. It sieves up to x/y, where `table` needs no sieve. The Python program keeps that whole sieve. It takes about as much memory as `table` up to N = 12, where it is a third more, and it grows faster after that.
- _When to use it:_ whenever the count is what you want. It is the default, also for very large x. [Which method to choose](#which-method-to-choose) goes from 10^6 to 10^19.

In words: open Legendre's recursion only a little. Many questions are then left. Some need only a division, and some are known to be 1. One sieve answers all the others.

LMO stands for Lagarias, Miller and Odlyzko.

**Cut the recursion off at y.** Look at Legendre's recursion one prime at a time. Take a question φ(z, b), and let p be the last of its b primes. First let the b − 1 smaller primes cross out. Then take away what p crosses out of the rest:

    φ(z, b) = φ(z, b − 1) − φ(⌊z/p⌋, b − 1)

So one question becomes two. One has the same number and one prime less. The other has the number divided by p, and its sign turns. Start with φ(x, a) and split again and again. The primes are used up from the largest to the smallest. After some splits a question looks like φ(⌊x/n⌋, b), where n is the product of the primes that x was divided by. These primes are all different. The sign is plus when their number is even and minus when it is odd.

`legendre` splits until nothing is left to split. `lmo` picks a number y, about ∛x or a few times that, uses only the primes up to y, and splits a question no further when its n is above y. y is never above √x. Let a = π(y). For x = 100, with y = 4 and the primes 2 and 3, the splitting looks like this. It is a tree, and the questions at its ends are called _leaves_:

    φ(100, 2)
    ├─ φ(100, 1)
    │  ├─ φ(100, 0) = 100        n = 1, no prime left
    │  └─ −φ(50, 0) = −50        n = 2, no prime left
    └─ −φ(33, 1)
       ├─ −φ(33, 0) = −33        n = 3, no prime left
       └─ +φ(16, 0) = 16         n = 6, above y

There are two kinds of leaves:

- **Ordinary leaves.** No prime is left, and n is at most y. Then nothing is crossed out: φ(⌊x/n⌋, 0) = ⌊x/n⌋, a plain division. There is one for each n up to y that no square of a prime divides.
- **Special leaves.** The last division, by a prime p, took n above y. So n = m · p with m ≤ y < m · p. Then m is not 1, because p itself is at most y. The larger primes were used first, so every prime factor of m is above p. If b primes are below p, the leaf is φ(⌊x/(m · p)⌋, b).

φ(x, a) is exactly the sum of all leaves with their signs. The sign has a name, the Möbius function μ. μ(n) is 1 for a product of an even number of different primes, also for n = 1. It is −1 for an odd number of them, and 0 when the square of a prime divides n. An ordinary leaf adds μ(n) · ⌊x/n⌋. A special leaf adds −μ(m) · φ(⌊x/(m · p)⌋, b), because p is one prime more.

**What the cut leaves standing.** φ(x, a) counts the numbers up to x with no prime factor up to y. `legendre` crosses out with every prime up to √x, so only 1 and primes are left. Here the primes stop at y, so some composite numbers are left too. A prime above y is at least y + 1, and that is above ∛x. So three such primes multiply to more than x. What is left is therefore 1, the primes above y, and the products of two primes above y. Count the products as P2 and take them away:

    π(x) = φ(x, a) + a − 1 − P2

    P2 = the sum of π(⌊x/q⌋) − π(q) + 1 for the primes q with y < q ≤ √x

In a product the smaller prime q is at most √x. The term for q counts its partners: the primes from q to x/q. This is the P2 of Meissel's formula above, with y in the place of ∛x.

**Three ways to answer a special leaf.** Let u = ⌊x/(m · p)⌋. The question is how many of 1, …, u have no prime factor below p.

1. **u < p: the answer is 1.** Only the 1 is left. (u is at least 1, because m · p ≤ y · y ≤ x.) The program does not look at each of these leaves. For each p their m are primes, so π tells how many there are.
2. **p ≤ u < p²: look it up.** The question is settled, and this is the rule of `meissel`: the answer is π(u) − b + 1.
3. **u ≥ p²: count it.** Some composite numbers are left, so a list of primes does not help. This happens only for small p: m is above p, so x ≥ u · m · p is above p · p · p · p, and p is below x^(1/4).

How many of each are there? At x = 10^8, y is 1,856 and these are the numbers:

| Question                          | How many | Steps  |
| --------------------------------- | -------- | ------ |
| ordinary leaves                   | 1,127    | 1,127  |
| special leaves, 1. known to be 1  | 23,568   | 0      |
| special leaves, 2. looked up      | 12,041   | 12,041 |
| special leaves, 3. counted        | 4,804    | 4,804  |
| terms of P2                       | 946      | 946    |
| together                          |          | 18,918 |

The third way is the heart of the method. `legendre` answers such a question by splitting it into smaller ones. `lmo` lets a sieve answer it. Write down the numbers from 1 on, and let the primes 2, 3, 5, … cross out their multiples and themselves, one prime after the other. Just before p crosses out, the numbers still there are exactly those with no prime factor below p; the 1 is one of them. At that moment take the leaves of p in order of rising u. Go through the sieve once, counting as you go, and read off the count at each u.

**One sieve is enough.** Every m · p is above y, so every u is at most x/y. The same goes for x/q in P2, as q is above y. So a sieve up to x/y answers everything: the counted leaves while the primes cross out, and the looked-up leaves and P2 from the count of the primes up to x/y.

It can even be sieved in pieces, one after the other, without keeping the earlier ones. Take a leaf of p with u in the third piece. The count up to u is what stands in this piece up to u, plus what stood in the first two pieces just before p crossed out there. So of a finished piece only one number for each p has to be kept. That is how the Rust program gets by with little memory. The Python program keeps the whole sieve, because that is easier to read.

**Where to cut.** A larger y means more leaves and a shorter sieve. A smaller y means fewer leaves and a longer sieve. The program uses

    y = f · ⌊∛x⌋, where f is half the number of digits of x, rounded down, and at least 1

At x = 10^12 the rule gives f = 6. The table shows the Python program with other factors:

| f        | y       | sieved to   | Steps      | Time   |
| -------- | ------- | ----------- | ---------- | ------ |
| 1        | 10,000  | 100,000,000 | 844,681    | 4.5 s  |
| 2        | 20,000  | 50,000,000  | 1,936,011  | 2.4 s  |
| 3        | 30,000  | 33,333,333  | 2,766,633  | 1.8 s  |
| 6 (used) | 60,000  | 16,666,666  | 4,641,171  | 1.3 s  |
| 12       | 120,000 | 8,333,333   | 7,293,513  | 1.3 s  |
| 24       | 240,000 | 4,166,666   | 11,165,802 | 1.8 s  |

The fewest steps are at f = 1, and there the time is longest, because the sieve is longest. The number of digits is only a simple way to let f grow slowly with x. The method does not ask for this rule.

Any y from ⌊∛x⌋ to √x gives the right count. Only the steps and the time change.

This is a plain form of the method. Deléglise and Rivat [5] describe a refined form. [primecount](https://github.com/kimwalisch/primecount), by K. Walisch, is a program built for speed, with LMO and later refinements.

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

**lmo.** 100 has 3 digits, so f = 1 and y = ⌊∛100⌋ = 4. The primes up to 4 are 2 and 3, so a = 2.

- Ordinary leaves: n = 1, 2 and 3. 4 is left out, because 2² divides it. 100 − 50 − 33 = 17.
- Special leaves: only p = 2 with m = 3, because 3 ≤ 4 < 3 · 2. u = ⌊100/6⌋ = 16, and no prime is below 2, so the answer is φ(16, 0) = 16. It is above 2² = 4, so this leaf is counted, and all 16 numbers still stand. m = 3 is one prime, so −μ(3) = +1.
- So φ(100, 2) = 17 + 16 = 33: the 1, the 23 primes from 5 to 97, and 9 products.
- P2: for q = 5 it is π(20) − π(5) + 1 = 8 − 3 + 1 = 6 (25, 35, 55, 65, 85 and 95). For q = 7 it is π(14) − π(7) + 1 = 6 − 4 + 1 = 3 (49, 77 and 91). Together 9.

π(100) = 33 + 2 − 1 − 9 = 25. That is 6 steps: three ordinary leaves, one special leaf and two terms of P2.

100 is too small to show all three ways to answer a special leaf. At x = 1000, y = 2 · 10 = 20, and there are 25 special leaves. Here is one of each kind:

| p  | m  | u = ⌊1000/(m · p)⌋ | Compare         | Answer                                              |
| -- | -- | ------------------ | --------------- | --------------------------------------------------- |
| 11 | 13 | 6                  | u < p           | 1                                                   |
| 5  | 11 | 18                 | 5 ≤ u < 25      | looked up: π(18) − 2 + 1 = 7 − 2 + 1 = 6            |
| 5  | 7  | 28                 | u ≥ 25          | counted: 1, 5, 7, 11, 13, 17, 19, 23, 25, so 9      |

The last row shows why a list of primes is not enough. 25 = 5 · 5 is not a prime, and still stands when only 2 and 3 are crossed out.

100 is also too small to show a repeated question. At x = 1000 `legendre` has them: 1000/11, then /5, then /2 leads to φ(9, 0), and so does 1000/17, then /3, then /2. How fast the repeats grow is shown under [Repeated questions](#repeated-questions).

### The four methods side by side

Memory is given in MiB (2^20 bytes, about a million) and GiB (1024 MiB).

|                        | `legendre`                             | `table`                                 | `meissel`                                      | `lmo`                                                  |
| ---------------------- | -------------------------------------- | --------------------------------------- | ---------------------------------------------- | ------------------------------------------------------ |
| Idea                   | count what survives crossing out       | fill in every value from the bottom     | recurse, and look settled answers up           | cut the recursion off, and answer the rest in one pass |
| Works by               | recursion on φ(y, b)                   | updating every cell that is not settled | recursion on φ(y, b)                           | a sum of leaves, and one sieve                         |
| Finds the primes with  | a sieve up to √x                       | its own cells, no sieve                 | a sieve up to about x^(2/3)                    | a sieve up to x/y                                      |
| Keeps in memory        | the sieve and π(n) for each n up to √x | about 2√x counts                        | the sieve and π(n) for each n up to about x^(2/3) | Python: the sieve and π(n) for each n up to x/y. Rust: pieces of the sieve, lists up to about y, and two numbers for each small prime and chunk |
| Memory per extra digit | about 3.2 times                        | about 3.2 times                         | about 4.6 times                                | about 2 times (Rust), 3.5 times (Python)               |
| One step is            | working out one φ(y, b)                | updating one cell                       | working out or looking up one φ(y, b)          | one leaf or one term of P2, worked out or looked up    |
| Steps per extra digit  | about 9 times                          | about 5 times                           | about 8 times                                  | about 4 times                                          |
| Good for               | understanding the other three          | checking `lmo` without a sieve          | seeing what one rule saves                     | getting the count: the default                         |
| Largest N, Python      | 10                                     | 12                                      | 11                                             | 13                                                     |
| Largest N, Rust        | 13                                     | 16                                      | 13                                             | 19                                                     |

"Per extra digit" means from N to N + 1. The memory of `legendre` and `table` grows with √x, that of `meissel` with x^(2/3). The Rust program agrees: `table` needs 50, 154, 484 and 1,528 MiB at N = 13 to 16, and `meissel` 105, 479 and 2,217 MiB at N = 11 to 13. The figures for `lmo` are measured: from N = 15 to 19 its memory grows 1.8 to 2.4 times with each digit in Rust, and from N = 11 to 13 it grows 3.3 and 3.6 times in Python. The growth of the steps comes from the tables under [Steps](REFERENCE.md#steps): from N = 9 to 13, 9.0 to 9.2 times, 5.1 to 5.2 times and 7.7 to 8.1 times, and from N = 9 to 19, 3.6 to 4.4 times for `lmo`.

Two lessons come out of the comparison. The figures are under [How we measured](REFERENCE.md#how-we-measured).

1. **Fewer steps is not less time.** At N = 11 `meissel` takes 45 million steps and `table` 80 million, yet in Python both need about the same time, and in Rust `meissel` is slower. A sieve is work too, and a step does not cost the same in every method.
2. **In steps, what grows most slowly wins in the end.** `meissel` starts far ahead of `table`. From N = 9 on its steps grow about 8 times with each digit and those of `table` about 5 times. At N = 13 `table` takes fewer than `meissel`. The steps of `lmo` grow about 4 times with each digit, and from N = 5 on it takes the fewest of all.

Why does the recursion not simply remember its answers? It could: at 10^8 it would need to remember only 60,672 of them. But then it must search for each remembered answer. `table` is the same idea without the search. `lmo` takes another way: it does not remember either, but it asks far fewer questions.

### Which is fastest in each language

`lmo` is the fastest in both languages: in Python from N = 8 to 12, where it was timed beside the others, and in Rust from N = 9 on (at N = 8 all but `legendre` take 0.001 s or less). Behind it, on one thread, the order of the other methods is not the same in both languages:

- **Python:** `meissel` is faster than `table` at N = 8, 9 and 10. At N = 11 the two are level.
- **Rust:** `table` is faster than `meissel` from N = 9 on (at N = 8 both take 0.001 s), and the gap widens with N.

Between `table` and `meissel` the sieve makes most of the difference. Take N = 11, one thread: `table` takes 80.3 million steps and `meissel` 45.4 million, so `meissel` takes 57% of the steps of `table`. The sieve of `meissel` takes 0.068 s in Rust, two thirds of the time of the whole `table` (0.103 s). In Python it takes 0.65 s, one seventh of the time of `table` (4.5 s). Each step of the recursion costs about 1.5 to 1.8 times as much as a step of `table` in both languages, so the fewer steps save little or nothing. The parts of `meissel` were timed in separate runs, in Rust with a separate and slightly slower build, so small differences between these ratios mean nothing. Why a step of the recursion costs more was not measured.

### Which method to choose

The times below are for one count, π(x) alone, unless a whole run is named. They are of the Rust program unless Python is named.

**For 10^6: `lmo`, or any other.** At this size both programs print `0.0 s` for every method, so the time does not decide. `lmo` takes the fewest steps, 1,331 against 2,362 for `meissel`, 24,652 for `table` and 29,913 for `legendre`. It is the default, so nothing has to be chosen.

**For 10^8 to 10^10: `lmo`.** It is the fastest in both languages. In Python at 10^10, on one thread, it takes 0.073 s and 20 MiB, `meissel` 0.66 s and 40 MiB, and `table` 0.84 s and 20 MiB.

**For 10^12: `lmo`.** In Rust on 32 threads it takes 0.011 s. In Python it takes 1.29 s and 128 MiB. If memory is tight there, `table` takes 96 MiB and 23.7 s.

**For 10^13: `lmo`.** On 32 threads in Rust it takes 0.021 s with 7 MiB, `table` 0.56 s with about 50 MiB, `meissel` 4.0 s with 2.2 GiB, and `legendre` 18.1 s. The Python `lmo` takes 6.5 s and 460 MiB, and it is the only method that goes this far in Python.

**For 10^15: `lmo`, in Rust.** It takes 0.15 s on 32 threads and 44 MiB, and 2.37 s on one thread. `table` also gets there. It makes 58,304,573,241 steps at 10^15, which takes 24 s on 32 threads and 79 s on one. `meissel` and `legendre` stop at 10^13, and here is why they would not do:

- **`meissel`** would sieve up to 10^10. At five bytes for each number, one for the sieve and four for π(n), that is about 47 GiB.
- **`legendre`** took 268 s at 10^13 on one thread, and one digit more takes it about 9.1 times as long. Going by that growth, 10^15 would take about 6 hours on one thread, and about 26 minutes on 32 (18.1 s · 9.3²). These are guesses, not measurements.

So `meissel`, with about a tenth of the steps of `table` at 10^6, cannot be used at 10^15.

**For 10^16 to 10^18: `lmo`, in Rust.** On 32 threads one count takes 0.59 s at 10^16, 2.56 s at 10^17 and 12.5 s at 10^18, with 95 to 310 MiB. `table` stops at 10^16, where a whole run took 2 min 38 s and needed 1.5 GiB.

**For 10^19: `lmo`, in Rust, with `--yes`.** A whole run took 95 s on 32 threads and needed 596 MiB.

**For more than 10^19: not possible here.** 10^20 does not fit in a 64-bit number.

## How this program does it

### Algorithm

Both programs count π(10^k) for each k from 1 to N, each one from the beginning.

- **`legendre` and `meissel`** share one recursive function. A switch says whether it may look answers up. The sieve holds one byte for each number. Beside it stands a list with π(n) for each n, four bytes each, and a list of the primes up to √x.
- **`lmo` in Python** sieves up to x/y in one piece and keeps π(n) for each n, four bytes each. It also lists μ(n) and the smallest prime factor of each n up to y. Then it takes the primes one after the other. The leaves of each prime come in order of rising u, so the program goes through the sieve once for each prime that has counted leaves.
- **`lmo` in Rust** cuts the sieve into _segments_: pieces that are sieved one after the other. A segment has one bit for each odd number and covers 524,288 numbers in 32 KiB. Beside the sieve it keeps the primes, π and μ up to about y, not up to x/y. The leaves that are known to be 1, those with u ≤ y that can be looked up, and all leaves of the prime 2 need no sieve. They are added separately, from these lists.
- **`table`** keeps two lists. One has the cells for v = 1, 2, …, ⌊√x⌋, the other the cells for v = ⌊x/k⌋ with k = 1, 2, …, ⌊√x⌋. So each cell is found directly by its number. When ⌊x/⌊√x⌋⌋ equals ⌊√x⌋, as at 10^8, that one value has a cell in both lists. Both are updated, and each update is a step. At x = 100 this makes 35 steps instead of 33.

A _thread_ is one line of work that the processor runs; with several threads, several pieces of work run at the same time. The Python program uses one thread. When the Rust program counts by one method, it uses as many threads as the processor runs at once. The environment variable `RAYON_NUM_THREADS` sets another number, as in `RAYON_NUM_THREADS=16 primepi 14`.

- **`legendre` and `meissel`** hand out the terms of the first question to the threads, one by one. The sieve stays on one thread.
- **`lmo`** puts neighbouring segments together into _chunks_, at most 4,096 of them, and hands them to the threads. A chunk does not know how many numbers stand before its start. So for each prime p up to x^(1/4) it notes two numbers: how many numbers stood in the chunk before p crossed out, and how many of its leaves need the count from before the chunk, with the leaves that are taken away counted as −1. At the end the chunks are taken in order, and what stood before each one is added. These notes are kept for all chunks. By their number they are most of the memory at the largest sizes: about 210 of the 305 MiB at N = 18.
- **`table`** takes the cells in blocks, one block after the other, and updates the cells of a block at the same time, in pieces of 1,024. No cell reads a cell of its own block, and the blocks come in such an order that each read still gets the value from before this prime.
- **`--compare`** runs on one thread in both programs. Its times then compare the methods and not how well each one splits into threads.

The counts and the steps do not depend on the number of threads.

### What threads change

**One count, Rust**, on 1, 4, 8, 16 and 32 threads. The machine of [Time and memory](REFERENCE.md#time-and-memory) has 16 cores and 32 threads. The times on 4, 8 and 16 threads are from one run each.

| Method and N  | 1 thread | 4      | 8      | 16     | 32     |
| ------------- | -------- | ------ | ------ | ------ | ------ |
| `legendre` 12 | 29.6 s   | 7.5 s  | 3.8 s  | 2.0 s  | 1.9 s  |
| `legendre` 13 | 268 s    | 69.2 s | 35.3 s | 18.3 s | 18.1 s |
| `meissel` 12  | 1.34 s   | 0.79 s | 0.70 s | 0.67 s | 0.66 s |
| `meissel` 13  | 9.1 s    | 5.0 s  | 4.3 s  | 3.9 s  | 4.0 s  |
| `table` 14    | 15.1 s   | 4.9 s  | 4.0 s  | 3.6 s  | 3.8 s  |
| `table` 15    | 79 s     | 26.7 s | 24.8 s | 22.9 s | 24.0 s |
| `table` 16    | 427 s    | 139 s  | 134 s  | 128 s  | 136 s  |
| `lmo` 16      | 9.87 s   | 2.60 s | 1.34 s | 0.76 s | 0.59 s |
| `lmo` 17      | 41.5 s   | 10.8 s | 6.07 s | 3.14 s | 2.56 s |
| `lmo` 18      | 209 s    | 51.7 s | 34.6 s | 18.4 s | 12.5 s |

- **`lmo` gains the most:** 32 threads are 17 times as fast as one at N = 16, 16 times at 17 and 17 times at 18.
- **`legendre` gains nearly as much:** at N = 13, 32 threads are 15 times as fast as one.
- **`meissel` gains 2.3 times at N = 13.** Its recursion gains 16 times (6.4 s to 0.39 s), but its sieve stays on one thread. In the [separate build with timers](REFERENCE.md#time-and-memory) the sieve is 3.4 of its 3.9 s on 32 threads (4.0 s in the table).
- **`table` gains 3.1 to 4.0 times** at N = 14 to 16. Most of the gain is there at 4 threads. 16 were the fastest, and 32 are 5 to 6% slower than 16; `RAYON_NUM_THREADS=16` sets 16. Why the gain stops was not measured.
- **Threads do not change the winner.** With all 32 threads `lmo` is the fastest at N = 10 (0.002 s against 0.012 for `table`) and at 11 (0.006 s against 0.039). At N = 13 it takes 0.021 s, `table` 0.56 s, `meissel` 4.0 s and `legendre` 18.1 s. Below N = 10 all four take a few thousandths of a second or less.

### Repeated questions

For the methods `legendre` and `meissel` the figures below count the different questions (y, b), and how often each one is asked on average. For the method `table` they count the cells, and how often each one is updated on average. `lmo` is not listed. Two of its leaves may ask the same question, but each is answered by a lookup or by the sieve, so a repeat never opens the recursion again.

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

### From math to code

| Step                              | Mathematics                             | Python                          | Rust                                    |
| --------------------------------- | --------------------------------------- | ------------------------------- | --------------------------------------- |
| Legendre's formula                | π(x) = φ(x, a) + a − 1                  | `primepi.py:_by_recursion`      | `primepi-rs/src/lib.rs:by_recursion`    |
| The recursion, and where it stops | φ(y, b) = y − φ(⌊y/p_1⌋, 0) − …         | `primepi.py:_phi`               | `primepi-rs/src/lib.rs:phi`             |
| Settled answers in `meissel`      | φ(z, i − 1) = π(z) − (i − 1) + 1        | `primepi.py:_phi`               | `primepi-rs/src/lib.rs:term`            |
| How far each method sieves        | ⌊√x⌋, ⌊x/⌊∛x⌋⌋ or ⌊x/y⌋                 | `primepi.py:sieved_to`          | `primepi-rs/src/lib.rs:sieved_to`       |
| The sieve                         | cross out the multiples of each prime   | `primepi.py:_sieve`             | `primepi-rs/src/lib.rs:sieve`           |
| The cube root                     | ⌊∛x⌋                                    | `primepi.py:icbrt`              | `primepi-rs/src/lib.rs:icbrt`           |
| The update of a cell in `table`   | new S(v) = S(v) − (S(⌊v/p⌋) − S(p − 1)) | `primepi.py:table`              | `primepi-rs/src/lib.rs:cross_out`       |
| Where `lmo` cuts                  | y = f · ⌊∛x⌋                            | `primepi.py:cut`                | `primepi-rs/src/lmo.rs:cut`             |
| Ordinary leaves                   | μ(n) · ⌊x/n⌋ for n ≤ y                  | `primepi.py:_ordinary_leaves`   | `primepi-rs/src/lmo.rs:ordinary`        |
| Special leaves, in order of u     | −μ(m) · φ(⌊x/(m · p)⌋, b)               | `primepi.py:_leaves_of`         | `primepi-rs/src/lmo.rs:each_leaf`       |
| Special leaves that are counted   | the standing numbers up to u            | `primepi.py:_special_leaves_of` | `primepi-rs/src/lmo.rs:count`           |
| Special leaves that are looked up | π(u) − b + 1                            | `primepi.py:_special_leaves_of` | `primepi-rs/src/lmo.rs:look_up`         |
| Meissel's form with P2, in `lmo`  | π(x) = φ(x, a) + a − 1 − P2             | `primepi.py:lmo`                | `primepi-rs/src/lmo.rs:count_in_chunks` |
| P2                                | the sum over the primes q above y       | `primepi.py:_two_large_primes`  | `primepi-rs/src/lmo.rs:look_up`         |
| The estimate                      | x/ln x                                  | `primepi.py:x_over_ln`          | `primepi-rs/src/main.rs:x_over_ln`      |
| The prime number theorem (cited)  | π(x) / (x/ln x) tends to 1              | —                               | —                                       |

The code departs from the formulas in three places. `_phi` takes away all terms that are 1 at once. `lmo` counts its leaves that are 1 all at once too. And the code for `meissel` is Legendre's formula with the lookup rule, not the form with P2.

## Outside work

### References

1. OEIS [A006880](https://oeis.org/A006880): number of primes below 10^n.
2. H. Riesel, _Prime Numbers and Computer Methods for Factorization_, Birkhäuser, DOI 10.1007/978-0-8176-8298-9. Its first chapter counts primes with the formulas of Legendre and Meissel. The book also treats the prime number theorem.
3. E. Meissel, "Ueber die Bestimmung der Primzahlenmenge innerhalb gegebener Grenzen", _Mathematische Annalen_ 2 (1870) 636-642, DOI 10.1007/BF01444045.
4. J. C. Lagarias, V. S. Miller and A. M. Odlyzko, "Computing π(x): the Meissel-Lehmer method", _Mathematics of Computation_ 44 (1985) 537-560, DOI 10.1090/S0025-5718-1985-0777285-5.
5. M. Deléglise and J. Rivat, "Computing π(x): the Meissel, Lehmer, Lagarias, Miller, Odlyzko method", _Mathematics of Computation_ 65 (1996) 235-245, DOI 10.1090/S0025-5718-96-00674-6.

## Our results

### Is the count right?

Now the second question. Meissel, Lehmer and Bohman were careful people, and their numbers looked as good as ours. This is what we do so that we need not believe a number:

- **Count in ways that differ.** All four methods cross out the multiples of the primes. But `legendre`, `meissel` and `lmo` also share the same recursion. A mistake in it could sit in all three, and they would agree on a wrong number. `table` goes the other way round, from the small counts up, and it needs no sieve. So the comparison that says most is `table` against the others. With `--compare` the program runs all four and stops with an error when two of them disagree.
- **Write it twice.** The Rust program uses the same methods as the Python one, in another language, and gives the same counts. That finds slips in the writing. It does not find a mistake in a method, because both would have it.
- **Check small cases the plain way.** Where the sheet is short, the tests list the primes and count them.
- **Compare with the published list last.** Every count that we measured, up to 10^19, equals the one in the OEIS [[1](#references)]. The programs do not know these numbers. If they held them, a match would prove nothing.

And Meissel's number? Run `python3 primepi.py 9` in `primepi/`. It says 50,847,534, and 50,847,534 − 50,847,478 = 56.

None of this is a proof that our programs have no mistake. But a mistake would have to slip through all of these checks at once. [Correctness](REFERENCE.md#correctness) has the details.

### Performance

One count, π(10^N) alone, on one thread, with the peak memory of the whole process. Measured on `workstation` (AMD Ryzen 9 7950X) on 2026-12-30. Most other READMEs of this repository were measured on another machine, `claude`, so do not compare their times with these. A dash marks a size that was not timed.

| Language | N  | `legendre` | `table` | `meissel` | `lmo` |
| -------- | -- | ---------- | ------- | --------- | ----- |
| Python | 10 | 14.7 s, 13 MiB | 0.84 s, 20 MiB | 0.66 s, 40 MiB | 0.073 s, 20 MiB |
| Python | 12 | — | 23.7 s, 96 MiB | — | 1.29 s, 128 MiB |
| Rust | 10 | 0.36 s, 3 MiB | 0.021 s, 4 MiB | 0.027 s, 24 MiB | 0.003 s, 2 MiB |
| Rust | 12 | 29.6 s, 7 MiB | 0.53 s, 17 MiB | 1.34 s, 479 MiB | 0.039 s, 3 MiB |

All sizes, the runs with threads, the whole runs and the way of measuring are under [How we measured](REFERENCE.md#how-we-measured).

## How to run it

All options, limits, messages and exit codes are in the [reference](REFERENCE.md#usage), and so is how to [build and test](REFERENCE.md#build-and-test) the programs.

### Quick start

Python (standard library only; CI tests 3.14). Run it in `primepi/`. The program writes a file in the current folder.

```console
$ python3 primepi.py 6 --show
method: lmo
x                        pi(x)                   x/ln x      error        sieved to                    steps
10^1                         4                        4     +8.57%                5                        3
10^2                        25                       22    -13.14%               25                        6
10^3                       168                      145    -13.83%               50                       35
10^4                     1,229                    1,086    -11.66%              238                       94
10^5                     9,592                    8,686     -9.45%              724                      406
10^6                    78,498                   72,382     -7.79%            3,333                    1,331
Saved primepi_1e6_lmo.txt
pi(10^6) = 78,498 (1,331 steps)
```

All four methods side by side, by their steps:

```console
$ python3 primepi.py 6 --compare --show
compare: steps
x                    pi(x)             legendre                table              meissel                  lmo        sieved to
10^1                     4                    3                    3                    3                    3                5
10^2                    25                   12                   35                    6                    6               25
10^3                   168                   75                  192                   23                   35              100
10^4                 1,229                  469                  994                   93                   94              476
10^5                 9,592                3,740                5,002                  450                  406            2,173
10^6                78,498               29,913               24,652                2,362                1,331           10,000
Saved primepi_1e6_compare.txt
pi(10^6) = 78,498 (steps: legendre 29,913, table 24,652, meissel 2,362, lmo 1,331)
```

In this file `sieved to` is the one of `meissel`, the largest of the four.

Rust: run `bash install_deps.sh` in `primepi-rs/` once, then `make primepi` there. The program prints the same lines:

```console
$ ./target/release/primepi 6 --show
method: lmo
x                        pi(x)                   x/ln x      error        sieved to                    steps
10^1                         4                        4     +8.57%                5                        3
10^2                        25                       22    -13.14%               25                        6
10^3                       168                      145    -13.83%               50                       35
10^4                     1,229                    1,086    -11.66%              238                       94
10^5                     9,592                    8,686     -9.45%              724                      406
10^6                    78,498                   72,382     -7.79%            3,333                    1,331
Saved primepi_1e6_lmo.txt
pi(10^6) = 78,498 (1,331 steps)
```

A step is one small piece of a method's work, and `sieved to` is work that the steps do not count. Both are explained under [Steps](REFERENCE.md#steps). Both programs also print the time of each row. They do so on standard error, a second output that programs use for messages. It is not shown here.
