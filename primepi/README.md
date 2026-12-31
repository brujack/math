# primepi

[![primepi-py](https://github.com/brujack/math/actions/workflows/primepi-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/primepi-py.yml)
[![primepi-rs](https://github.com/brujack/math/actions/workflows/primepi-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/primepi-rs.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/primepi/python.json)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/primepi/rust.json)

In 1885 Ernst Meissel, the director of a school in Germany, announced how many primes there are up to 1,000,000,000. He had no computer. After what a later paper calls "an enormous calculation" [[4](#references)] his answer was 50,847,478.

It is wrong. There are 56 more.

More than 70 years passed until D. H. Lehmer showed it, in 1959 [[7](#references)]. He had a computer, an IBM 701, and went on to 10^10. That number is wrong too, by one. Later J. Bohman's computer count up to 10^13 turned out to be 941 too small [[4](#references)].

You cannot see from such a number that it is wrong. So this README has two questions:

1. How can you count primes without listing them?
2. How do you know that your count is right?

**What you need:** school mathematics up to about grade 11: powers, square and cube roots, and a steady hand with formulas. All other notation is explained where you meet it.

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

A prime is a whole number above 1 that only 1 and itself divide: 2, 3, 5, 7, 11, … The number of primes up to x is written π(x). There are 4 primes up to 10, so π(10) = 4. (This π is only a name for the count. It has nothing to do with circles.)

Picture a sheet of paper with the numbers from 1 to 100 on it, ten rows of ten. Cross out the multiples of 2, but not 2 itself. Do the same with 3, 5 and 7. What is left are the primes, and the 1, which is not a prime. Such a sheet is called a _sieve_. For 100 it takes a few minutes. For Meissel's 10^9 the sheet needs a billion numbers.

So the first question becomes a trade: **how short can the sheet be, and how much work does a shorter sheet cost?** The two programs here, one in Python and one in Rust, count π(x) for x = 10, 100, 1,000 and so on by four methods, `legendre`, `table`, `meissel` and `lmo`. Each has its own answer.

## How it works

### Count what is left

**Try it first:** imagine the sheet from 1 to 100 again. Cross out every multiple of 2 and of 3, and this time 2 and 3 themselves too. How many numbers are left? Find it with arithmetic only, without writing the numbers down.

<details>
<summary>The answer</summary>

There are 50 multiples of 2 and 33 multiples of 3. But 100 − 50 − 33 = 17 takes the multiples of 6 away twice, and there are 16 of them. So 17 + 16 = 33 numbers are left.

</details>

You have just counted what is left on that sheet, and you never had to write it. All four methods live on this trick, so it gets a name:

**φ(z, b)** is how many of the numbers 1, 2, …, z have none of the first b primes as a factor. In other words: take the numbers 1 to z, cross out the multiples of the first b primes, and count what is left. For φ(20, 2) cross out the multiples of 2 and 3. Left are 1, 5, 7, 11, 13, 17 and 19, so φ(20, 2) = 7. The number 1 is always left. With b = 0 nothing is crossed out, so φ(z, 0) = z. In the puzzle you found φ(100, 2) = 33.

A few more signs, all short:

- **N and x.** A run counts up to x = 10^N. The mathematics works for any whole number x ≥ 2.
- **p_1, p_2, p_3, …** are the primes in order: p_1 = 2, p_2 = 3, p_3 = 5, p_4 = 7.
- **⌊q⌋** is q rounded down to a whole number: ⌊100/7⌋ = 14. There are ⌊z/p⌋ multiples of p in 1, 2, …, z.
- **√x and ∛x** are the square root and the cube root: √100 = 10, ∛1000 = 10. x^(2/3) is the square of ∛x: 1000^(2/3) = 100.
- **A composite number** is a whole number above 1 that is not prime. Its _smallest prime factor_ is the smallest prime that divides it. For 35 = 5 · 7 it is 5.

### From what is left to the primes

Cross out the multiples of every prime up to √x. Every composite number up to x is then gone. The reason is that a composite number n is a · b with both a and b above 1. They cannot both be above √n, so n has a prime factor of at most √n, and √n ≤ √x.

What is left is the number 1 and the primes above √x. The primes up to √x are gone too, because each is a multiple of itself. Let a = π(√x) be how many there are. Take what is left, add the a primes back, and leave out the 1:

    π(x) = φ(x, a) + a − 1

For 100 these are the primes 2, 3, 5 and 7, so a = 4. If we knew φ(100, 4), we would have π(100) = φ(100, 4) + 3. Everything else in this README is about one thing: how to find φ.

## Ways to solve it

We call "what is φ(z, b)?" _a question_. The methods differ in how they answer the questions.

### legendre: count what survives crossing out

Look at the sheet from 1 to 100 after 2, 3 and 5 have done their crossing out. Now 7 comes. Which numbers does it cross out that are still there? They are 7 times something: 7 · 1, 7 · 7, 7 · 11 and 7 · 13. Now look at the somethings: 1, 7, 11, 13. They are what is left of a smaller sheet, the one from 1 to ⌊100/7⌋ = 14, after the same 2, 3 and 5. Nobody writes that smaller sheet down either. So 7 crosses out φ(14, 3) = 4 numbers.

**Every prime's multiples form a smaller sheet of their own.** So a question about a big sheet becomes questions about smaller ones, and those become questions about still smaller ones. This is called a recursion.

Now φ. Sort the numbers that are crossed out by their smallest prime factor. Those whose smallest prime factor is p_i are p_i · m, where m is at most z/p_i and has none of the first i − 1 primes as a factor. There are φ(⌊z/p_i⌋, i − 1) such m. Take them away for i = 1, 2, …, b:

    φ(z, b) = z − φ(⌊z/p_1⌋, 0) − φ(⌊z/p_2⌋, 1) − … − φ(⌊z/p_b⌋, b − 1)

This is the recursion: each φ on the right is worked out in the same way.

One rule makes it stop early. Write w = ⌊z/p_i⌋. Suppose w < p_i. Then every number from 2 to w has a prime factor below p_i, so it is crossed out. Only the 1 is left, and the term is 1. The later terms divide z by larger primes, so their w is no larger and they are 1 as well. The program takes all of them away at once.

**By hand, for 100:** there are a = 4 primes. The four terms are:

- p_1 = 2: φ(50, 0) = 50.
- p_2 = 3: φ(33, 1) = 33 − φ(16, 0) = 33 − 16 = 17.
- p_3 = 5: φ(20, 2) = 20 − φ(10, 0) − φ(6, 1) = 20 − 10 − 3 = 7. Here φ(6, 1) = 6 − 3 = 3.
- p_4 = 7: φ(14, 3) = 14 − φ(7, 0) − φ(4, 1) − 1 = 14 − 7 − 2 − 1 = 4. The last 1 is the term for 5: ⌊14/5⌋ = 2 is below 5.

So φ(100, 4) = 100 − 50 − 17 − 7 − 4 = 22, and π(100) = 22 + 4 − 1 = 25.

Each φ that is worked out is one _step_ of work, the first one included. For 100 `legendre` takes 12 steps.

_The sheet:_ `legendre` writes down one sheet only, the one up to √x, to find its primes. For Meissel's 10^9 that is a sheet of 31,622 numbers in place of a billion.

_The work:_ 19,347,499 steps for 10^9. It forgets. The same small question comes up again and again, and each time it starts anew. At 10^8 it asks each different question 36.2 times on average.

### table: fill in every value from the bottom

**Try it first:** which lengths can the small sheets have at all? Write down ⌊100/k⌋ for k = 1, 2, 3 and so on up to 100.

<details>
<summary>The answer</summary>

There are only 19 different numbers: 100, 50, 33, 25, 20, 16, 14, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2 and 1.

</details>

The recursion divides x by a prime, rounds down, divides by another prime, rounds down, and so on. Dividing step by step gives the same as dividing once:

    ⌊⌊x/d⌋/e⌋ = ⌊x/(d · e)⌋

For example ⌊⌊100/3⌋/2⌋ = ⌊33/2⌋ = 16 and ⌊100/6⌋ = 16. The reason: take a whole number q. It is at most ⌊⌊x/d⌋/e⌋ exactly when q · e ≤ ⌊x/d⌋. As q · e is whole, that means q · e ≤ x/d, so q ≤ x/(d · e). Both sides therefore have the same largest q. So every number that turns up is ⌊x/k⌋ for some whole number k.

There are few of these. For k up to √x there are at most √x of them. For larger k the value ⌊x/k⌋ is itself at most √x. Together there are about 2√x: for x = 10^8 only 19,999.

So forget the sheets. Keep only a counter for each length that can come up, and let the primes do their crossing out on all counters at the same time.

Why not keep a list of the answers? At 10^8 `legendre` would have to remember only 60,672 of them. But a list needs a search for each one, and `table` knows where each count stands. And one counter serves for every b, because each prime writes over it.

The counter for v holds S(v): _how many of the numbers 2, 3, …, v are not crossed out yet_. This time a prime does not cross out itself, only its larger multiples. At the start nothing is crossed out, so S(v) = v − 1. Then take each prime p up to √x in order, and update each counter with v ≥ p²:

    new S(v) = S(v) − (S(⌊v/p⌋) − S(p − 1))

Why is this right? The numbers that p is the first to cross out are p · m, where m runs from p to ⌊v/p⌋ and no prime below p divides m. m starts at p, because a smaller m above 1 has a prime factor below p, so p · m is crossed out already. And m = 1 is p itself, which stays. S(⌊v/p⌋) counts the numbers up to ⌊v/p⌋ that are not crossed out yet. S(p − 1) counts those below p, which are the primes below p. The difference is the number of these m.

After the last prime only primes are left, so S(x) = π(x).

Three details:

- **Only the counters with v ≥ p² change.** Below p² no composite number is left: a composite number below p² has a prime factor below p, because the smallest prime factor of a composite number n is at most √n. Such a counter is finished: S(v) = π(v). Every other counter is updated.
- **For each prime the largest v goes first.** The update of v reads the smaller counter ⌊v/p⌋, which must still hold its value from before p.
- **No sieve is needed.** The program goes through every number n from 2 to ⌊√x⌋. When the turn of n comes, all primes below n have been used, so no composite number below n² is left. Both n − 1 and n are below n², so their counters are finished. So n is prime exactly when S(n) and S(n − 1) differ, and only then is there anything to cross out.

**By hand, for 100:** these are all the counters and their S(v), at the start and after each prime:

| Counter v | 100 | 50 | 33 | 25 | 20 | 16 | 14 | 12 | 11 | 10 | 9 | 8 | 7 | 6 | 5 | 4 | 3 | 2 | 1 |
| --------- | --- | -- | -- | -- | -- | -- | -- | -- | -- | -- | - | - | - | - | - | - | - | - | - |
| start     | 99 | 49 | 32 | 24 | 19 | 15 | 13 | 11 | 10 | 9 | 8 | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
| after 2   | 50 | 25 | 17 | 13 | 10 | 8 | 7 | 6 | 6 | 5 | 5 | 4 | 4 | 3 | 3 | 2 | 2 | 1 | 0 |
| after 3   | 34 | 18 | 12 | 10 | 8 | 6 | 6 | 5 | 5 | 4 | 4 | 4 | 4 | 3 | 3 | 2 | 2 | 1 | 0 |
| after 5   | 28 | 16 | 11 | 9 | 8 | 6 | 6 | 5 | 5 | 4 | 4 | 4 | 4 | 3 | 3 | 2 | 2 | 1 | 0 |
| after 7   | 25 | 15 | 11 | 9 | 8 | 6 | 6 | 5 | 5 | 4 | 4 | 4 | 4 | 3 | 3 | 2 | 2 | 1 | 0 |

Each update reads two numbers from the row above. For the counter 100:

| Prime p | Reads                | Takes away  | New S(100) |
| ------- | -------------------- | ----------- | ---------- |
| 2       | S(50) = 49, S(1) = 0 | 49 − 0 = 49 | 50         |
| 3       | S(33) = 17, S(2) = 1 | 17 − 1 = 16 | 34         |
| 5       | S(20) = 8, S(4) = 2  | 8 − 2 = 6   | 28         |
| 7       | S(14) = 6, S(6) = 3  | 6 − 3 = 3   | 25         |

S(33) = 17 is the value after the 2: left are 2 and the odd numbers from 3 to 33. The prime 2 updates the counters from 4 up, the 3 those from 9 up, the 5 those from 25 up, and the 7 those from 49 up. The last row holds π(v) in every counter.

The counters of the table above are updated 33 times. The program takes 35 steps, because it keeps the counter for 10 twice; see the [reference](REFERENCE.md#inner-workings).

_The sheet:_ none. But 63,244 counters for Meissel's 10^9.

_The work:_ 3,092,168 steps for 10^9. It updates counters that the final count does not depend on. At 10^8 each counter is updated 30.7 times on average, and the count depends on only one in five of these updates.

### meissel: look settled answers up

`table` has no sheet at all, but far too much work: most of its updates are for counts that nobody asks for. Can a longer sheet buy less work?

**Try it first:** go back to `legendre` and its questions. Take the sheet up to 48, after 2, 3 and 5 have done their crossing out. Which numbers are left? Is there anything left to cross out?

<details>
<summary>The answer</summary>

Left are 1, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43 and 47: the 1 and primes. The first number that 7 could still cross out, besides itself, is 7 · 7 = 49, and that is not on the sheet.

</details>

This always holds, for the reason that [`table`](#table-fill-in-every-value-from-the-bottom) uses. **A composite number below p² has a prime factor below p.**

So once the primes below p have done their crossing out, every composite number below p² is gone. For a number v < p² we know what is left up to v: the 1 and the primes from p to v. Nothing is left to work out except to count primes.

We say that such a question is _settled_. To answer it you need not cross out: you only count primes, and for that a list of primes is enough. This does not go round in a circle: the list must reach only as far as such small sheets, and never up to x.

This was the idea of the school director. In 1870 he published a formula that uses it at the first step of the recursion [[3](#references)], and with it he went up to 10^9 on paper [[6](#references)]. Our `meissel` uses it at every step.

Take a term φ(w, i − 1) of the recursion, with w = ⌊z/p_i⌋ and p_i ≤ w < p_i². The first i − 1 primes have done their crossing out, and w is below p_i². By the fact above, the 1 and the primes from p_i to w are left. There are π(w) primes up to w. Leave out the first i − 1 of them and add the 1:

    φ(w, i − 1) = π(w) − (i − 1) + 1

**By hand, for 100:** the first two terms are worked out as in `legendre`, because ⌊100/2⌋ = 50 is not below 2² and ⌊100/3⌋ = 33 is not below 3². The other two are looked up:

- p_3 = 5: w = 20 < 25, so φ(20, 2) = π(20) − 2 + 1 = 8 − 2 + 1 = 7.
- p_4 = 7: w = 14 < 49, so φ(14, 3) = π(14) − 3 + 1 = 6 − 3 + 1 = 4.

The rest is the same. A lookup is one step, so there are only 6 steps: φ(100, 4), φ(50, 0), φ(33, 1), φ(16, 0), φ(20, 2), φ(14, 3).

How far must the sieve reach? w is at most x/p_i, and w is below p_i². So w · w · w is below (x/p_i) · (x/p_i) · p_i² = x², which means w < x^(2/3). The program sieves up to ⌊x/⌊∛x⌋⌋, which is about x^(2/3). It is never too small, because ⌊∛x⌋ is at most ∛x, and dividing by less gives more.

_The sheet:_ 1,000,000 numbers for 10^9. That is much longer than that of `legendre`.

_The work:_ 763,463 steps for 10^9. It takes memory, and it still forgets: at 10^8 it asks each different question 4.1 times on average, and this number goes up with x.

`meissel` bought less work with a long sheet. The next method gets both: little work, and a shorter sheet, which need never be in memory as a whole.

### lmo: stop the recursion early and answer the rest in one pass

This is the long one. Take a pencil. If you would rather see how the story ends, go on to [How do you know that the count is right?](#how-do-you-know-that-the-count-is-right) and come back.

In 1985, one hundred years after Meissel announced his count, J. C. Lagarias, V. S. Miller and A. M. Odlyzko showed how to ask fewer questions and use little memory [[4](#references)]. `lmo` stands for their names. It is the method that our programs use when you do not choose.

The idea in three sentences. Stop the recursion early, so that few questions are left. Some of these are not settled, and `legendre` would have to go on splitting them. `lmo` answers them all from one sheet, which it reads from the first number to the last, strip by strip, and it can throw each strip away.

**Cut the recursion off.** Look at Legendre's recursion one prime at a time. Take a question φ(z, b), and let p be the last of its b primes. First let the b − 1 smaller primes cross out. Then take away what p crosses out of the rest:

    φ(z, b) = φ(z, b − 1) − φ(⌊z/p⌋, b − 1)

So one question becomes two. One has the same number and one prime less. The other has the number divided by p, and its sign turns. Start with the question about x itself and split again and again. The primes are used up from the largest to the smallest. After some splits a question looks like φ(⌊x/n⌋, b), where n is the product of the primes that x was divided by. These primes are all different. The sign is plus when their number is even and minus when it is odd.

`legendre` splits until nothing is left to split. `lmo` picks one number y, the _cut_, about ∛x or a few times that. From here on the letter y means this number, c is the number of primes up to y, and the question about x is φ(x, c). So `lmo` uses only the primes up to y, and splits a question no further when its n is above y. y is never above √x. For x = 100, with y = 4 and the primes 2 and 3, the splitting looks like this. It is a tree, and the questions at its ends are called _leaves_:

    φ(100, 2)
    ├─ φ(100, 1)
    │  ├─ φ(100, 0) = 100        n = 1, no prime left
    │  └─ −φ(50, 0) = −50        n = 2, no prime left
    └─ −φ(33, 1)
       ├─ −φ(33, 0) = −33        n = 3, no prime left
       └─ +φ(16, 0) = 16         n = 6, above y

At 100 the cut hardly shows. Take x = 1,000 and cut at y = 10. The recursion divides by 7 and then by 5. Now n = 35 is above 10, so it stops, at the question φ(⌊1000/35⌋, 2) = φ(28, 2): how many numbers up to 28 are left after 2 and 3? Its sign is plus, because two primes, 7 and 5, divided x. `legendre` would split it again. It is not settled, because 25 = 5 · 5 is still there. So `lmo` leaves it for the sheet: 1, 5, 7, 11, 13, 17, 19, 23 and 25, the answer is 9.

There are two kinds of leaves:

- **Ordinary leaves.** No prime is left, and n is at most y. Then nothing is crossed out: φ(⌊x/n⌋, 0) = ⌊x/n⌋, a plain division. There is one for each n up to y that no square of a prime divides.
- **Special leaves.** The last division, by a prime p, took n above y. So n = m · p with m ≤ y < m · p. Then m is not 1, because p itself is at most y. The larger primes were used first, so every prime factor of m is above p. If b primes are below p, p itself not counted, the leaf is φ(⌊x/(m · p)⌋, b).

φ(x, c) is exactly the sum of all leaves with their signs. The sign has a name, the Möbius function μ. μ(n) is 1 for a product of an even number of different primes, also for n = 1. It is −1 for an odd number of them, and 0 when the square of a prime divides n. An ordinary leaf adds μ(n) · ⌊x/n⌋. A special leaf adds −μ(m) · φ(⌊x/(m · p)⌋, b), because p is one prime more.

**What the cut leaves standing.** φ(x, c) counts the numbers up to x with no prime factor up to y. `legendre` crosses out with every prime up to √x, so only 1 and primes are left. Here the primes stop at y, so some composite numbers are left too. A prime above y is at least y + 1, and that is above ∛x, because y is never below ⌊∛x⌋. So three such primes multiply to more than x. What is left is therefore 1, the primes above y, and the products of two primes above y. Count the products as P2 and take them away:

    π(x) = φ(x, c) + c − 1 − P2

    P2 = the sum of π(⌊x/q⌋) − π(q) + 1 for the primes q with y < q ≤ √x

In a product the smaller prime q is at most √x. The term for q counts its partners: the primes from q to x/q. Meissel's formula of 1870 has such a term too.

**Try it first:** take x = 1,000 and the cut 10. The recursion divides by 7 and by 3. Which question is left, and what is the answer?

<details>
<summary>The answer</summary>

n = 7 · 3 = 21 is above 10, so the recursion stops at φ(⌊1000/21⌋, 1) = φ(47, 1). Only 2 has crossed out, so the odd numbers up to 47 are left. There are 24.

</details>

At this cut there are four special leaves, and all four are counted: φ(28, 2) = 9, φ(47, 1) = 24, φ(66, 1) = 33 and φ(71, 0) = 71.

**Three ways to answer a special leaf.** Let u = ⌊x/(m · p)⌋. The question is how many of 1, …, u have no prime factor below p.

1. **u < p: the answer is 1.** Only the 1 is left. (u is at least 1, because m · p ≤ y · y ≤ x.) The program does not look at each of these leaves: it counts them all at once, with a list of primes. For each p their m are primes, and the [reference](REFERENCE.md#inner-workings) shows why. Such a leaf is no step.
2. **p ≤ u < p²: look it up.** The question is settled, and this is the rule of `meissel`: the answer is π(u) − b + 1.
3. **u ≥ p²: count it.** Some composite numbers are left, so a list of primes does not help. This happens only for small p: m is above p, so x ≥ u · m · p is above p · p · p · p, and p is below x^(1/4).

The third way is the heart of the method. `legendre` answers such a question by splitting it into smaller ones. `lmo` lets a sieve answer it. Write down the numbers from 1 on, and let the primes 2, 3, 5, … cross out their multiples and themselves, one prime after the other. Just before p crosses out, the numbers still there are exactly those with no prime factor below p; the 1 is one of them. At that moment take the leaves of p in order of rising u. Go through the sheet once for that p, counting as you go, and read off the count at each u.

**One sieve is enough.** Every m · p is above y, so every u is at most x/y. The same goes for x/q in P2, as q is above y. So a sieve up to x/y answers everything: the counted leaves while the primes cross out, and the looked-up leaves and P2 from the count of the primes up to x/y.

It can even be sieved in strips, one after the other, without keeping the earlier ones. Take a leaf of p with u in the third strip. The count up to u is what stands in this strip up to u, plus what stood in the first two strips just before p crossed out there. So of a finished strip only one number for each p has to be kept. That is how the Rust program gets by with little memory. It goes along the sheet only once, from strip to strip, and in each strip it takes one prime after the other. That is the one pass. The Python program keeps the whole sieve, because that is easier to read, and goes through it once for each prime that has counted leaves.

A picture with two strips: x = 1,000 and the cut 10, so the sheet goes from 1 to 100. Cut it into 1 to 50 and 51 to 100. Take the leaf φ(66, 1) = 33, where p = 3 and m = 5. When its turn comes, only 2 has crossed out.

    strip 1, 1 to 50:    25 odd numbers stand. Keep the 25, throw the strip away.
    strip 2, 51 to 100:  from 51 to 66, 8 odd numbers stand.
    φ(66, 1) = 25 + 8 = 33

**By hand, for 100:** the program uses y = f · ⌊∛x⌋, where f is half the number of digits of x, rounded down, and at least 1. y must be at least ⌊∛x⌋, so that no product of three primes is left. A somewhat larger y leaves less work for the sheet. 100 has 3 digits, so f = 1 and y = ⌊∛100⌋ = 4. The primes up to 4 are 2 and 3, so c = 2.

- Ordinary leaves: n = 1, 2 and 3. 4 is left out, because 2² divides it. 100 − 50 − 33 = 17.
- Special leaves: only p = 2 with m = 3, because 3 ≤ 4 < 3 · 2. u = ⌊100/6⌋ = 16, and no prime is below 2, so the answer is φ(16, 0) = 16. It is above 2² = 4, so this leaf is counted, and all 16 numbers still stand. m = 3 is one prime, so −μ(3) = +1.
- So φ(100, 2) = 17 + 16 = 33: the 1, the 23 primes from 5 to 97, and 9 products.
- P2: for q = 5 it is π(20) − π(5) + 1 = 8 − 3 + 1 = 6 (25, 35, 55, 65, 85 and 95). For q = 7 it is π(14) − π(7) + 1 = 6 − 4 + 1 = 3 (49, 77 and 91). Together 9.

π(100) = 33 + 2 − 1 − 9 = 25. That is 6 steps: three ordinary leaves, one special leaf and two terms of P2.

100 is too small to show all three ways to answer a special leaf. At x = 1000 the program cuts at y = 2 · 10 = 20, and there are 25 special leaves. Here is one of each kind:

| p  | m  | u = ⌊1000/(m · p)⌋ | Compare         | Answer                                              |
| -- | -- | ------------------ | --------------- | --------------------------------------------------- |
| 11 | 13 | 6                  | u < p           | 1                                                   |
| 5  | 11 | 18                 | 5 ≤ u < 25      | looked up: π(18) − 2 + 1 = 7 − 2 + 1 = 6            |
| 5  | 7  | 28                 | u ≥ 25          | counted: 1, 5, 7, 11, 13, 17, 19, 23, 25, so 9      |

_The sheet:_ 200,000 numbers for 10^9. For larger x the Rust program reads it in strips, and each thread holds only one strip at a time.

_The work:_ 79,044 steps for 10^9. It is the longest of the four to explain and to program. And the cut must be chosen: a larger y means more leaves and a shorter sieve, a smaller y fewer leaves and a longer sieve. [Where lmo cuts](REFERENCE.md#where-lmo-cuts) has the times.

### The four methods side by side

A step is one small piece of work: one question answered, or one counter updated. For Meissel's 10^9:

| Method     | Sheet     | Steps      | What it teaches                             |
| ---------- | --------- | ---------- | ------------------------------------------- |
| `legendre` | 31,622    | 19,347,499 | a big question is made of smaller ones      |
| `table`    | none      | 3,092,168  | there are few different questions           |
| `meissel`  | 1,000,000 | 763,463    | some questions are easy                     |
| `lmo`      | 200,000   | 79,044     | stop early and answer the rest together     |

The steps of the four methods, for x = 10^N:

| N  | `legendre`        | `table`         | `meissel`       | `lmo`      |
| -- | ----------------- | --------------- | --------------- | ---------- |
| 2  | 12                | 35              | 6               | 6          |
| 5  | 3,740             | 5,002           | 450             | 406        |
| 8  | 2,194,699         | 614,552         | 108,184         | 18,918     |
| 11 | 1,569,273,320 *   | 80,289,776      | 45,379,151      | 1,216,870  |
| 13 | 132,257,778,836 * | 2,141,276,698 * | 2,945,045,498 * | 19,969,802 |

The figures with a star are above the largest N of the Python program. The [full table](REFERENCE.md#steps) has every N.

Two lessons come out of the comparison. The figures are under [How we measured](REFERENCE.md#how-we-measured).

1. **Fewer steps is not less time.** At N = 11 `meissel` takes 45 million steps and `table` 80 million, yet in Python both need about the same time, and in Rust `meissel` is slower. A sieve is work too, and a step does not cost the same in every method.
2. **In steps, what grows most slowly wins in the end.** `meissel` starts far ahead of `table`. From N = 9 on its steps grow about 8 times with each digit and those of `table` about 5 times. At N = 13 `table` takes fewer than `meissel`. The steps of `lmo` grow about 4 times with each digit, and from N = 5 on it takes the fewest of all.

### How do you know that the count is right?

Now the second question. Here is what we do so that nobody has to believe a number:

- **Count in ways that differ.** All four methods cross out the multiples of the primes. But `legendre`, `meissel` and `lmo` also rest on the same recursion and use a sheet of primes. A mistake there could sit in all three, and they would agree on a wrong number. `table` works in another way: it takes one prime after the other and updates counters, and it needs no sheet. So the comparison that says most is `table` against the others. With `--compare` the program runs all four and stops with an error when two of them disagree.
- **Write it twice.** The Rust program uses the same methods as the Python one, in another language, and gives the same counts. That finds slips in the writing. It does not find a mistake in a method, because both would have it.
- **Check small cases the plain way.** Where the sheet is short, the tests list the primes and count them.
- **Compare with the published list last.** The counts up to 10^19 that we measured equal those of the OEIS, the On-Line Encyclopedia of Integer Sequences [[1](#references)]. The programs do not know these numbers. If they held them, a match would prove nothing.

**Try it first:** find π(60) in two ways, with `legendre` and with `table`. If the two numbers agree, you know more than one number alone can ever tell you.

<details>
<summary>The answer</summary>

`legendre`: the primes up to √60 are 2, 3, 5 and 7, so a = 4. Then φ(60, 4) = 60 − 30 − 10 − 4 − 2 = 14, and π(60) = 14 + 4 − 1 = 17.

`table`: the counter for 60 starts at 59 and goes, after each of these primes, to 30, 21, 18 and 17. So π(60) = 17.

</details>

**And Meissel's number?** Run `python3 primepi.py 9` in `primepi/`. In less than a second it says 50,847,534, and that is 56 more than his.

We even know where he slipped. His formula begins as `lmo` does, with a cut. He cut at ∛x = 1,000, and our program would cut 10^9 at 5,000. So he first counted what is left of the numbers from 1 to 10^9 after the primes up to 1,000 have done their crossing out. There are 168 such primes, so the question is φ(10^9, 168). Lehmer found that Meissel's answer to this one question was 57 too small [[6](#references)]. We counted it again: 81,515,102 numbers are left. In another sum he was wrong by one. That worked the other way, and so 56 primes were missing at the end. We do not know how the mistakes came about. The number that he announced showed no sign of them.

One number cannot show its own mistake. Two different ways to the same number can.

This is no proof that our programs have no mistake. Up to 10^10 a mistake would have to get past both programs, all four methods and the published list. The larger the number, the fewer checks reach it: above 10^16 only the Rust `lmo` counts, and only the published list stands against it. [Correctness](REFERENCE.md#correctness) has the details.

## How this program does it

`lmo` is the default because it takes the fewest steps from N = 5 on and they grow most slowly. The other three are there to compare with and to learn from. The reference says [which method to choose](REFERENCE.md#which-method-to-choose), how the programs [cut the sheet into strips](REFERENCE.md#inner-workings), and [what threads change](REFERENCE.md#what-threads-change). A thread is one line of work that the processor runs; several can run at the same time.

### From math to code

| Step                              | Mathematics                             | Python                          | Rust                                    |
| --------------------------------- | --------------------------------------- | ------------------------------- | --------------------------------------- |
| Legendre's formula                | π(x) = φ(x, a) + a − 1                  | `primepi.py:_by_recursion`      | `primepi-rs/src/lib.rs:by_recursion`    |
| The recursion, and where it stops | φ(z, b) = z − φ(⌊z/p_1⌋, 0) − …         | `primepi.py:_phi`               | `primepi-rs/src/lib.rs:phi`             |
| Settled answers in `meissel`      | φ(w, i − 1) = π(w) − (i − 1) + 1        | `primepi.py:_phi`               | `primepi-rs/src/lib.rs:term`            |
| How far each method sieves        | ⌊√x⌋, ⌊x/⌊∛x⌋⌋ or ⌊x/y⌋                 | `primepi.py:sieved_to`          | `primepi-rs/src/lib.rs:sieved_to`       |
| The sieve                         | cross out the multiples of each prime   | `primepi.py:_sieve`             | `primepi-rs/src/lib.rs:sieve`           |
| The cube root                     | ⌊∛x⌋                                    | `primepi.py:icbrt`              | `primepi-rs/src/lib.rs:icbrt`           |
| The update of a counter in `table` | new S(v) = S(v) − (S(⌊v/p⌋) − S(p − 1)) | `primepi.py:table`              | `primepi-rs/src/lib.rs:cross_out`       |
| Where `lmo` cuts                  | y = f · ⌊∛x⌋                            | `primepi.py:cut`                | `primepi-rs/src/lmo.rs:cut`             |
| Ordinary leaves                   | μ(n) · ⌊x/n⌋ for n ≤ y                  | `primepi.py:_ordinary_leaves`   | `primepi-rs/src/lmo.rs:ordinary`        |
| Special leaves, in order of u     | −μ(m) · φ(⌊x/(m · p)⌋, b)               | `primepi.py:_leaves_of`         | `primepi-rs/src/lmo.rs:each_leaf`       |
| Special leaves that are counted   | the standing numbers up to u            | `primepi.py:_special_leaves_of` | `primepi-rs/src/lmo.rs:count`           |
| Special leaves that are looked up | π(u) − b + 1                            | `primepi.py:_special_leaves_of` | `primepi-rs/src/lmo.rs:look_up`         |
| Meissel's form with P2, in `lmo`  | π(x) = φ(x, c) + c − 1 − P2             | `primepi.py:lmo`                | `primepi-rs/src/lmo.rs:count_in_chunks` |
| P2                                | the sum over the primes q above y       | `primepi.py:_two_large_primes`  | `primepi-rs/src/lmo.rs:look_up`         |
| The estimate                      | x/ln x                                  | `primepi.py:x_over_ln`          | `primepi-rs/src/main.rs:x_over_ln`      |
| The prime number theorem (cited)  | π(x) / (x/ln x) tends to 1              | —                               | —                                       |

The code departs from the formulas in three places. `_phi` takes away all terms that are 1 at once. `lmo` counts its leaves that are 1 all at once too. And the code for `meissel` is Legendre's formula with the lookup rule, not the [form with P2](REFERENCE.md#meissels-form-with-p2).

## Outside work

### References

1. OEIS [A006880](https://oeis.org/A006880): number of primes below 10^n. The published counts to compare with.
2. H. Riesel, _Prime Numbers and Computer Methods for Factorization_, Birkhäuser, DOI 10.1007/978-0-8176-8298-9. Its first chapter counts primes with the formulas of Legendre and Meissel. The book also treats the prime number theorem.
3. E. Meissel, "Ueber die Bestimmung der Primzahlenmenge innerhalb gegebener Grenzen", _Mathematische Annalen_ 2 (1870) 636-642, DOI 10.1007/BF01444045. Meissel's formula.
4. J. C. Lagarias, V. S. Miller and A. M. Odlyzko, "Computing π(x): the Meissel-Lehmer method", _Mathematics of Computation_ 44 (1985) 537-560, DOI 10.1090/S0025-5718-1985-0777285-5. The method `lmo`, and the history of the counts with their errors.
5. M. Deléglise and J. Rivat, "Computing π(x): the Meissel, Lehmer, Lagarias, Miller, Odlyzko method", _Mathematics of Computation_ 65 (1996) 235-245, DOI 10.1090/S0025-5718-96-00674-6. A refined form of the method, for a reader who wants more speed.
6. D. H. Lehmer, "On the exact number of primes less than a given limit", _Illinois Journal of Mathematics_ 3 (1959) 381-388, DOI 10.1215/ijm/1255455259. The count up to 10^10 with an IBM 701, and where Meissel went wrong.
7. J. Peetre, "Outline of a scientific biography of Ernst Meissel (1826-1895)", _Historia Mathematica_ 22 (1995) 154-178, DOI 10.1006/hmat.1995.1015. The life of the school director. Lehmer calls him an astronomer, and the paper of 1985 repeats it; Peetre explains the mistake.

## Our results

### Performance

One count, π(10^N) alone, on one thread, with the peak memory of the whole process. Memory is given in MiB (2^20 bytes, about a million) and GiB (1024 MiB). Measured on `workstation` (AMD Ryzen 9 7950X) on 2026-12-30. Most other READMEs of this repository were measured on another machine, `claude`, so do not compare their times with these. A dash marks a size that was not timed.

| Language | N  | `legendre` | `table` | `meissel` | `lmo` |
| -------- | -- | ---------- | ------- | --------- | ----- |
| Python | 10 | 14.7 s, 13 MiB | 0.84 s, 20 MiB | 0.66 s, 40 MiB | 0.073 s, 20 MiB |
| Python | 12 | — | 23.7 s, 96 MiB | — | 1.29 s, 128 MiB |
| Rust | 10 | 0.36 s, 3 MiB | 0.021 s, 4 MiB | 0.027 s, 24 MiB | 0.003 s, 2 MiB |
| Rust | 12 | 29.6 s, 7 MiB | 0.53 s, 17 MiB | 1.34 s, 479 MiB | 0.039 s, 3 MiB |

All sizes, the runs with threads, the whole runs and the way of measuring are under [How we measured](REFERENCE.md#how-we-measured).

## How to run it

The two programs here are part of the [math repository](../README.md). All options, limits, messages and exit codes are in the [reference](REFERENCE.md#usage), and so is how to [build and test](REFERENCE.md#build-and-test) the programs.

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

In each row, `x/ln x` is a simple estimate of π(x), where ln is the natural logarithm, and `error` says how far off it is; the [columns](REFERENCE.md#the-columns) are explained in the reference. `sieved to` is work that the steps do not count; [Steps](REFERENCE.md#steps) explains both. Both programs also print the time of each row. They do so on standard error, a second output that programs use for messages. It is not shown here.

Rust: run `bash install_deps.sh` in `primepi-rs/` once, then `make primepi` there. The command `./target/release/primepi 6 --show` prints the same lines.
