# sq: perfect squares

[![sq.py](https://github.com/brujack/math/actions/workflows/sq-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/sq-py.yml)
[![sq-rs](https://github.com/brujack/math/actions/workflows/sq-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/sq-rs.yml)
![python](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/sq/python.json)
![rust](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/sq/rust.json)

One morning in London, after breakfast, Charles Babbage led his guests into the drawing room and [showed them a machine](https://www.gutenberg.org/ebooks/57532). They were three: Dr Lloyd and Dr Robinson from Ireland, and Professor Malthus. The machine was made of wheels with numbers on them, and all that it could do was add.

He set it to work. The wheels showed 1. Then 2. Then 3. The machine went on counting, one more each time, and it was not very exciting. Would it ever do anything else? Babbage had them look at how it was built, and they agreed: before it reached 999,990 it could show nothing but the counting numbers.

And after that? Babbage knew. He told them beforehand what would happen at a million.

Lady Byron saw the same machine in June 1833, and she noticed something stranger. "It raised several Nos. to the 2nd & 3rd powers", she wrote to Dr William King [[1](#references), [2](#references)]. The 2nd power of 7 is 7 · 7 = 49: its square. But the machine could not multiply. It could only add.

How do you make squares out of adding?

**What you need:** adding and multiplying, about grade 5. One part uses powers of ten.

This is one of four lessons that anybody can begin by hand: sq, [collatz](../collatz/README.md), [amicable](../amicable/README.md) and [perfect-numbers](../perfect-numbers/README.md). Read them in any order.

To run the program at once, go to [How to run it](#how-to-run-it).

## What it computes

Our program writes such squares in a list: every square of at most ten digits, each with the number that was squared, its _root_. There are 99,999 of them, from `1 | 1` to `9999800001 | 99999`. ([Why just these](REFERENCE.md#where-the-list-ends).)

## How it works

### Dots

**Try it first:** write down 1, 4, 9, 16, 25, 36. Under each gap write how much it takes from one to the next. What do you see?

<details>
<summary>The gaps</summary>

3, 5, 7, 9, 11: the odd numbers, one after the other.

</details>

Is that luck? Lay it out with dots.

```text
o o o x
o o o x
o o o x
x x x x
```

The nine circles are 3 · 3. The seven crosses go around them like a corner, and now it is 4 · 4. A corner always has as many dots on one side as the square is wide, as many on the other, and one in the angle: 3 + 3 + 1. The next one needs 4 + 4 + 1, which is two dots more, and so it goes on. It has to, for every square, however large.

### A book full of mistakes

Why did anybody want a machine for this? In Babbage's time a ship found its way with a book of printed tables, thousands of numbers that people had worked out by hand, copied by hand and set in type by hand. At every one of these steps somebody could slip. Babbage tells of nineteen mistakes in a book of logarithms. The Nautical Almanac printed the corrections. One of them was wrong, and a correction of the correction was printed, and that one needed another ([_Passages from the Life of a Philosopher_](https://www.gutenberg.org/ebooks/57532)).

A wheel does not slip. So he wanted wheels that could make tables, and wheels can add.

## Ways to solve it

### Three wheels

Now you can build a machine that does this. You need three numbers. The first is always 2. The second is the corner, and the third is the square. Turn the handle: add the corner to the square, then add the 2 to the corner.

```text
the 2   corner   square
  2        1        0
  2        3        1
  2        5        4
  2        7        9
  2        9       16
```

Two additions, and there is the next square. The handle goes round, the squares come out, and nobody has multiplied anything.

**Try it first:** turn the handle three more times. The next squares are 25, 36 and 49; do the wheels agree?

One wheel more gives the third powers.

**Try it first:** write down 1, 8, 27, 64, 125. Write the gaps, then the gaps between the gaps, and go on.

<details>
<summary>The gaps of the gaps</summary>

The gaps are 7, 19, 37, 61. Their gaps are 12, 18, 24. And their gaps are 6 and 6: always 6. So set four wheels to 6, 6, 1 and 0. At each turn add the third to the fourth, the second to the third, and the first to the second. The fourth wheel shows 1, 8, 27, 64, and on.

</details>

That is what Lady Byron had seen: the 2nd powers and the 3rd, and nothing inside but adding.

### And your computer?

One sensible way: take 1, 2, 3 and so on, and multiply each by itself. We raced both. To write out the 99,999 squares, multiplying takes 0.061 seconds and Babbage's adding 0.064; without the writing the adding needs a third more. In our small Python programs, two additions cost more than one multiplication. What was the only way for these wheels is a detour here. (How we timed it: [Our results](#our-results).)

There is a third way that nobody should take: ask every number below ten thousand million whether it is a square. That would take about 16 minutes, an estimate. Only one number in a hundred thousand is a square, so nearly every question is wasted.

### What happened at a million

Back to the drawing room. Babbage has put the machine forward to 999,990, and it goes on counting, always one more than before. Anybody who saw only the numbers would bet on one more, for ever. Then the million came. "After the millionth term", he wrote, "a new law was taken up." The next number was not one more. The machine had broken its rule.

But nothing was out of order. Babbage had set the wheels that way before they began to count, and had said so. He wanted to show that a machine can be made to change its rule when its maker chooses. It shows us something more: you can watch a rule hold a million times and still not know it. (How long would you count before you were sure? He asks that himself, in chapter 2 of [_The Ninth Bridgewater Treatise_](https://archive.org/details/ninthbridgewatai00babb).)

So how do we know that all 99,999 squares in our list are right? Not because the first thousand look right. We know it because of the corner: one side, the other side, and one dot in the angle. He could tell his wheels to stop obeying after a million. Nobody can tell the dots.

## How this program does it

Both programs, in Python and in Rust, take the direct way. They walk k = 1, 2, 3, ... and write `k² | k` while k² is below L = 10^10, the first number with eleven digits. That makes 99,999 lines. The Rust program needs 100,000 multiplications, because it also has to try k = 100,000 to see that its square is too large. The Python program does nearly every multiplication twice, once to test the square and once to write it: 199,999 in all. Because the test is k² < L, no number has to be turned into text to count its digits.

Python's whole numbers can be as large as the memory holds, so `k * k` never overflows. Rust uses 64-bit numbers and checks each multiplication with `checked_mul`; the largest square here is far below the limit. Python holds the whole text, about 1.8 MB, before it writes the file. Rust writes line by line through a small buffer. Both always write the file, and print the list only with `--show`.

### From math to code

Each step of the mathematics has a place in both programs. The letters are explained in the [reference](REFERENCE.md#where-the-list-ends).

<details>
<summary>The table</summary>

| Step                             | Mathematics                         | Python                   | Rust                                |
| -------------------------------- | ----------------------------------- | ------------------------ | ----------------------------------- |
| Digit limit D = 10^N             | D from the input N                  | `sq.py:main`             | `sq-rs/src/main.rs:try_run` |
| Exclusive bound L = 10^D         | m has at most D digits iff m < L    | `sq.py:generate_squares` | `sq-rs/src/lib.rs:generate_squares` |
| Iterate roots and stop at k² ≥ L | S increasing, stop at first failure | `sq.py:generate_squares` | `sq-rs/src/lib.rs:generate_squares` |
| Write each line `k² \| k`        | output of S(1), ..., S(K)           | `sq.py:main`             | `sq-rs/src/lib.rs:generate_squares` |
| Count the squares                | count equals K                      | `sq.py:main`             | `sq-rs/src/lib.rs:generate_squares` |
| Format the count with commas     | none, presentation only             | `sq.py:main`             | `sq-rs/src/lib.rs:fmt_int` |
| Accept only N = 1 (argument)     | practical limit                     | `sq.py:get_exponent`     | `sq-rs/src/main.rs:try_run` |
| Accept only N = 1 (prompt)       | practical limit                     | `sq.py:get_exponent`     | `sq-rs/src/main.rs:try_run` |
| Largest root (analysis, no code) | k² < 10^D iff k < 10^(D/2); K = 10^(D/2) − 1 for even D | — | — |

</details>

## Outside work

### References

1. Dorothy Stein, _Ada: A Life and a Legacy_, MIT Press, 1985, chapter 2. ISBN 0-262-19242-X. It prints Lady Byron's letter to Dr William King of 21 June 1833.
2. Christopher Hollings, Ursula Martin and Adrian Rice, "The early mathematical education of Ada Lovelace", _BSHM Bulletin_ 32 (2017), 221-234. doi 10.1080/17498430.2017.1325297. It gives the place of the letter in the Bodleian Library.
3. OEIS [A000290](https://oeis.org/A000290), "The squares: a(n) = n^2."
4. G. H. Hardy and E. M. Wright, _An Introduction to the Theory of Numbers_, 6th ed., Oxford University Press, 2008. ISBN 978-0-19-921986-5.

## Our results

The three ways, as small Python programs, with the list written to a file. Look at the two columns on the right: they stay close together at every size.

| Squares below | Asking every number         | Multiplying | Adding odd numbers |
| ------------- | --------------------------- | ----------- | ------------------ |
| 10^7          | 0.97 s                      | —           | —                  |
| 10^10         | about 16 minutes, estimated | 0.061 s     | 0.064 s            |
| 10^12         | —                           | 0.61 s      | 0.65 s             |
| 10^14         | —                           | 6.1 s       | 6.4 s              |

These times are from Python 3.14.8 on one core of host `claude`, median of three runs, on 2026-12-31. A dash means: not timed. Compare them with each other only. The programs of this project are other code, so their times do not compare with these. All sizes and the counts of the work are in the [reference](REFERENCE.md#the-ways-compared).

### Performance

The programs of this project at N = 1, median of three runs on host `claude`:

| Implementation | N   | Time     | Output file |
| -------------- | --- | -------- | ----------- |
| Python         | 1   | 0.10 s   | 1,842,635 B |
| Rust           | 1   | < 0.01 s | 1,842,635 B |

More in the [reference](REFERENCE.md#how-we-measured).

## How to run it

### Quick start

Python, from the `sq/` directory:

```bash
python3 sq.py 1
```

```text
Perfect Square Generator (Python)
========================================
Generating all perfect squares with up to 10^1 = 10 digits

Found 99,999 perfect squares with up to 10^1 digits
Saved to sq_1e1.txt
```

Rust, from `sq/sq-rs/` after `make sq`:

```bash
./target/release/sq 1
```

```text
Perfect Square Generator (Rust)
========================================
Generating all perfect squares with up to 10^1 = 10 digits

Found 99,999 perfect squares with up to 10^1 digits
Saved to sq_1e1.txt
```

Each run writes `sq_1e1.txt` (1,842,635 bytes) in the current directory; its first lines are `1 | 1`, `4 | 2`, `9 | 3` and its last is `9999800001 | 99999`.

Every option, the exit codes, the tests and the measurements are in the [reference](REFERENCE.md). Back to the [project index](../README.md).
