window.BENCHMARK_DATA = {
  "lastUpdate": 1798795232380,
  "repoUrl": "https://github.com/brujack/math",
  "entries": {
    "Benchmark": [
      {
        "commit": {
          "author": {
            "name": "Bruce Jackson",
            "username": "brujack",
            "email": "bjackson@pobox.com"
          },
          "committer": {
            "name": "Bruce Jackson",
            "username": "brujack",
            "email": "bjackson@pobox.com"
          },
          "id": "03ce65d762c14481ca521fa6461c79580e5c232e",
          "message": "docs(spec): retier the notify spec and disposition round 1\n\nOperator decision via relayed architectural review: tier 3 is worth its\ntwo gating dispatches, and all fixes route to the backlog.\n\n- Base rate corrected from \"low\" to unmeasured. Low would license\n  shrinking the design against a known number; unmeasured does not.\n- Row 1 is hedged. The spec recorded the missing negative sample in its\n  Boundary section and then asserted termination as fact in the table.\n- Row 4 splits on artifact/**/mutants.out, which discriminates whether\n  the crate loop began. Upload elides empty directories, so status/\n  absent did not imply what the row claimed.\n- G1 and G2 are named gates, not follow-ups, and need two separate\n  dispatches -- a failing-baseline run cannot answer whether steps[] is\n  backfilled for a reaped job.\n- JOB_NAME removed; select(.name != \"notify\") leaves no duplicated\n  string. New case covers an empty selection.\n- Cases 1 and 10 deleted rather than pinning math#100 and the dedup\n  defect as intended behaviour.\n- --repo moved into the design section, marked contingent on extraction.\n- The gh mock edit is not purely additive; the third edit is named.\n\nDedup defect backlogged with its measurement.\n\nCo-Authored-By: Claude Opus 5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_01Po9r9o7kfJC6LP2x8yva42",
          "timestamp": "2026-08-31T22:59:50Z",
          "url": "https://github.com/brujack/math/commit/03ce65d762c14481ca521fa6461c79580e5c232e"
        },
        "date": 1788229390530,
        "tool": "cargo",
        "benches": [
          {
            "name": "factorial/n=100",
            "value": 70810,
            "range": "± 5106",
            "unit": "ns/iter"
          },
          {
            "name": "factorial/n=1000",
            "value": 127799,
            "range": "± 8257",
            "unit": "ns/iter"
          },
          {
            "name": "factorial/n=5000",
            "value": 334537,
            "range": "± 9988",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=100",
            "value": 200269163,
            "range": "± 30989",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=1000",
            "value": 200307021,
            "range": "± 48668",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=5000",
            "value": 200661466,
            "range": "± 214041",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=100",
            "value": 200264264,
            "range": "± 24626",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=1000",
            "value": 200297109,
            "range": "± 59334",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=5000",
            "value": 200510849,
            "range": "± 71920",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=100",
            "value": 11289,
            "range": "± 93",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=1000",
            "value": 142561,
            "range": "± 1676",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=5000",
            "value": 1796082,
            "range": "± 8158",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=1000",
            "value": 26468,
            "range": "± 759",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=10000",
            "value": 276879,
            "range": "± 697",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=100000",
            "value": 2818276,
            "range": "± 5568",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=10000",
            "value": 57132,
            "range": "± 285",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=100000",
            "value": 788722,
            "range": "± 3054",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=1000000",
            "value": 13011400,
            "range": "± 75091",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=10000",
            "value": 200257612,
            "range": "± 19609",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=100000",
            "value": 200256465,
            "range": "± 38306",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=1000000",
            "value": 200281287,
            "range": "± 118166",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=10000",
            "value": 838,
            "range": "± 4",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=1e19",
            "value": 6274,
            "range": "± 366",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=1e40",
            "value": 21349,
            "range": "± 108",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=1000",
            "value": 1457,
            "range": "± 48",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=10000",
            "value": 11636,
            "range": "± 121",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=100000",
            "value": 168837,
            "range": "± 403",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=10000",
            "value": 7041,
            "range": "± 47",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=100000",
            "value": 78452,
            "range": "± 264",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=1000000",
            "value": 847850,
            "range": "± 4441",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/pairs=10000",
            "value": 13513237,
            "range": "± 363768",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=1",
            "value": 3,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=2",
            "value": 5,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=3",
            "value": 20,
            "range": "± 0",
            "unit": "ns/iter"
          }
        ]
      },
      {
        "commit": {
          "author": {
            "name": "renovate[bot]",
            "username": "renovate[bot]",
            "email": "29139614+renovate[bot]@users.noreply.github.com"
          },
          "committer": {
            "name": "GitHub",
            "username": "web-flow",
            "email": "noreply@github.com"
          },
          "id": "5632d58102db34663d7347c516b6fc5840be139e",
          "message": "chore(deps): update orhun/git-cliff-action digest to a9a9552 (#133)\n\nCo-authored-by: renovate[bot] <29139614+renovate[bot]@users.noreply.github.com>",
          "timestamp": "2026-09-19T03:10:23Z",
          "url": "https://github.com/brujack/math/commit/5632d58102db34663d7347c516b6fc5840be139e"
        },
        "date": 1790821957319,
        "tool": "cargo",
        "benches": [
          {
            "name": "factorial/n=100",
            "value": 72173,
            "range": "± 2531",
            "unit": "ns/iter"
          },
          {
            "name": "factorial/n=1000",
            "value": 128441,
            "range": "± 3547",
            "unit": "ns/iter"
          },
          {
            "name": "factorial/n=5000",
            "value": 337143,
            "range": "± 5551",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=100",
            "value": 200356894,
            "range": "± 32248",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=1000",
            "value": 200437767,
            "range": "± 50300",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=5000",
            "value": 200586422,
            "range": "± 102384",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=100",
            "value": 200354770,
            "range": "± 28441",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=1000",
            "value": 200450140,
            "range": "± 57364",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=5000",
            "value": 200519501,
            "range": "± 38483",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=100",
            "value": 11501,
            "range": "± 77",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=1000",
            "value": 150530,
            "range": "± 527",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=5000",
            "value": 1937250,
            "range": "± 15744",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=1000",
            "value": 25229,
            "range": "± 59",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=10000",
            "value": 263863,
            "range": "± 2736",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=100000",
            "value": 2926246,
            "range": "± 21681",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=10000",
            "value": 62481,
            "range": "± 3262",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=100000",
            "value": 792543,
            "range": "± 7219",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=1000000",
            "value": 12238305,
            "range": "± 58261",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=10000",
            "value": 200332469,
            "range": "± 25797",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=100000",
            "value": 200336253,
            "range": "± 60755",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=1000000",
            "value": 200345014,
            "range": "± 129130",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=10000",
            "value": 849,
            "range": "± 3",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=1e19",
            "value": 6377,
            "range": "± 85",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=1e40",
            "value": 22671,
            "range": "± 51",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=1000",
            "value": 1463,
            "range": "± 14",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=10000",
            "value": 11718,
            "range": "± 48",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=100000",
            "value": 115859,
            "range": "± 3750",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=10000",
            "value": 7211,
            "range": "± 15",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=100000",
            "value": 79104,
            "range": "± 113",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=1000000",
            "value": 852174,
            "range": "± 2746",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/pairs=10000",
            "value": 15400860,
            "range": "± 40163",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=1",
            "value": 2,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=2",
            "value": 6,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=3",
            "value": 22,
            "range": "± 0",
            "unit": "ns/iter"
          }
        ]
      },
      {
        "commit": {
          "author": {
            "name": "Bruce Jackson",
            "username": "brujack",
            "email": "bjackson@pobox.com"
          },
          "committer": {
            "name": "Bruce Jackson",
            "username": "brujack",
            "email": "bjackson@pobox.com"
          },
          "id": "ea777b3ecdd8f6d93328896fd05a07fee9509b50",
          "message": "docs: index and close the shared push-content gate plan\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_01RMRWKJ7P5L99pNgDqK3B8t",
          "timestamp": "2026-11-01T02:11:54Z",
          "url": "https://github.com/brujack/math/commit/ea777b3ecdd8f6d93328896fd05a07fee9509b50"
        },
        "date": 1793499511615,
        "tool": "cargo",
        "benches": [
          {
            "name": "factorial/n=100",
            "value": 49683,
            "range": "± 3666",
            "unit": "ns/iter"
          },
          {
            "name": "factorial/n=1000",
            "value": 96865,
            "range": "± 10839",
            "unit": "ns/iter"
          },
          {
            "name": "factorial/n=5000",
            "value": 292024,
            "range": "± 5959",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=100",
            "value": 124852,
            "range": "± 26777",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=1000",
            "value": 168863,
            "range": "± 11813",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=5000",
            "value": 548465,
            "range": "± 19178",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=100",
            "value": 118794,
            "range": "± 27278",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=1000",
            "value": 165957,
            "range": "± 9446",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=5000",
            "value": 415705,
            "range": "± 19950",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=100",
            "value": 11284,
            "range": "± 64",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=1000",
            "value": 133468,
            "range": "± 674",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=5000",
            "value": 1736675,
            "range": "± 30507",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=1000",
            "value": 26379,
            "range": "± 1702",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=10000",
            "value": 276762,
            "range": "± 1956",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=100000",
            "value": 2861280,
            "range": "± 7176",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=10000",
            "value": 39065,
            "range": "± 678",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=100000",
            "value": 678617,
            "range": "± 5896",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=1000000",
            "value": 12614673,
            "range": "± 44658",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=10000",
            "value": 102577,
            "range": "± 3139",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=100000",
            "value": 315331,
            "range": "± 8914",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=1000000",
            "value": 1244336,
            "range": "± 102557",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=10000",
            "value": 761,
            "range": "± 4",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=1e19",
            "value": 6070,
            "range": "± 86",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=1e40",
            "value": 21606,
            "range": "± 98",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=1000",
            "value": 1433,
            "range": "± 10",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=10000",
            "value": 11248,
            "range": "± 89",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=100000",
            "value": 165216,
            "range": "± 1889",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=10000",
            "value": 6986,
            "range": "± 23",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=100000",
            "value": 76514,
            "range": "± 742",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=1000000",
            "value": 854288,
            "range": "± 7432",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/pairs=10000",
            "value": 13812681,
            "range": "± 452696",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=1",
            "value": 2,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=2",
            "value": 6,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=3",
            "value": 20,
            "range": "± 0",
            "unit": "ns/iter"
          }
        ]
      },
      {
        "commit": {
          "author": {
            "name": "Bruce Jackson",
            "username": "brujack",
            "email": "bjackson@pobox.com"
          },
          "committer": {
            "name": "Bruce Jackson",
            "username": "brujack",
            "email": "bjackson@pobox.com"
          },
          "id": "c01ebb2090b3add95c8b9dc92574532767511631",
          "message": "docs(plan): clique PR1\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_01RMRWKNLbgCEdpX8JR9dvP4",
          "timestamp": "2026-11-30T23:30:43Z",
          "url": "https://github.com/brujack/math/commit/c01ebb2090b3add95c8b9dc92574532767511631"
        },
        "date": 1796091525486,
        "tool": "cargo",
        "benches": [
          {
            "name": "factorial/n=100",
            "value": 39313,
            "range": "± 2445",
            "unit": "ns/iter"
          },
          {
            "name": "factorial/n=1000",
            "value": 76808,
            "range": "± 1476",
            "unit": "ns/iter"
          },
          {
            "name": "factorial/n=5000",
            "value": 251692,
            "range": "± 16121",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=100",
            "value": 104537,
            "range": "± 23830",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=1000",
            "value": 129166,
            "range": "± 8425",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=5000",
            "value": 440769,
            "range": "± 10032",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=100",
            "value": 97672,
            "range": "± 18808",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=1000",
            "value": 129390,
            "range": "± 7167",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=5000",
            "value": 331891,
            "range": "± 17957",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=100",
            "value": 8781,
            "range": "± 109",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=1000",
            "value": 109802,
            "range": "± 327",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=5000",
            "value": 1454035,
            "range": "± 33598",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=1000",
            "value": 19808,
            "range": "± 242",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=10000",
            "value": 216275,
            "range": "± 3800",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=100000",
            "value": 2199787,
            "range": "± 18054",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=10000",
            "value": 31710,
            "range": "± 669",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=100000",
            "value": 496301,
            "range": "± 6954",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=1000000",
            "value": 8553382,
            "range": "± 100704",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=10000",
            "value": 66044,
            "range": "± 5569",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=100000",
            "value": 182481,
            "range": "± 9925",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=1000000",
            "value": 1016846,
            "range": "± 41342",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=10000",
            "value": 595,
            "range": "± 6",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=1e19",
            "value": 4903,
            "range": "± 29",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=1e40",
            "value": 17925,
            "range": "± 648",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=1000",
            "value": 1165,
            "range": "± 27",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=10000",
            "value": 8892,
            "range": "± 65",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=100000",
            "value": 87021,
            "range": "± 4411",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=10000",
            "value": 5561,
            "range": "± 73",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=100000",
            "value": 61394,
            "range": "± 956",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=1000000",
            "value": 663843,
            "range": "± 4068",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/pairs=10000",
            "value": 12541907,
            "range": "± 38624",
            "unit": "ns/iter"
          },
          {
            "name": "descartes/fourth",
            "value": 10,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=1",
            "value": 2,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=2",
            "value": 5,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=3",
            "value": 18,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "zeta/z_1e4",
            "value": 259191,
            "range": "± 3927",
            "unit": "ns/iter"
          },
          {
            "name": "zeta/z_1e6",
            "value": 1336519,
            "range": "± 16242",
            "unit": "ns/iter"
          },
          {
            "name": "zeta/z_1e7",
            "value": 4063305,
            "range": "± 104864",
            "unit": "ns/iter"
          }
        ]
      },
      {
        "commit": {
          "author": {
            "name": "Bruce Jackson",
            "username": "brujack",
            "email": "bjackson@pobox.com"
          },
          "committer": {
            "name": "Bruce Jackson",
            "username": "brujack",
            "email": "bjackson@pobox.com"
          },
          "id": "83b9b3bfdcebc994ef29a28a4deb1b7a9957ee6e",
          "message": "docs(plan): mertens in Rust is done\n\nMark the plan Done (math#406), remove the shipped Backlog row, and add two\nrows: cut files after a failed write, and the untested terminal prompt.\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_01RMRWKKrwxsrbGKRqgYTc65",
          "timestamp": "2027-01-01T07:45:42Z",
          "url": "https://github.com/brujack/math/commit/83b9b3bfdcebc994ef29a28a4deb1b7a9957ee6e"
        },
        "date": 1798795230670,
        "tool": "cargo",
        "benches": [
          {
            "name": "factorial/n=100",
            "value": 39513,
            "range": "± 2017",
            "unit": "ns/iter"
          },
          {
            "name": "factorial/n=1000",
            "value": 77407,
            "range": "± 2026",
            "unit": "ns/iter"
          },
          {
            "name": "factorial/n=5000",
            "value": 238214,
            "range": "± 9672",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=100",
            "value": 97297,
            "range": "± 19709",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=1000",
            "value": 124197,
            "range": "± 9396",
            "unit": "ns/iter"
          },
          {
            "name": "pi/digits=5000",
            "value": 447214,
            "range": "± 13224",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=100",
            "value": 81120,
            "range": "± 11585",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=1000",
            "value": 118076,
            "range": "± 5252",
            "unit": "ns/iter"
          },
          {
            "name": "e/digits=5000",
            "value": 315749,
            "range": "± 17103",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=100",
            "value": 8783,
            "range": "± 288",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=1000",
            "value": 108960,
            "range": "± 1256",
            "unit": "ns/iter"
          },
          {
            "name": "fib/max_digits=5000",
            "value": 1456624,
            "range": "± 14802",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=1000",
            "value": 19128,
            "range": "± 470",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=10000",
            "value": 225531,
            "range": "± 1714",
            "unit": "ns/iter"
          },
          {
            "name": "collatz/limit=100000",
            "value": 2267701,
            "range": "± 15268",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=10000",
            "value": 47899,
            "range": "± 563",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=100000",
            "value": 610995,
            "range": "± 4887",
            "unit": "ns/iter"
          },
          {
            "name": "amicable/limit=1000000",
            "value": 9590300,
            "range": "± 45505",
            "unit": "ns/iter"
          },
          {
            "name": "clique/random_150_70_seed1",
            "value": 6925655,
            "range": "± 263261",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=10000",
            "value": 63690,
            "range": "± 5975",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=100000",
            "value": 169263,
            "range": "± 6278",
            "unit": "ns/iter"
          },
          {
            "name": "prime/limit=1000000",
            "value": 985879,
            "range": "± 43407",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=10000",
            "value": 596,
            "range": "± 10",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=1e19",
            "value": 5493,
            "range": "± 83",
            "unit": "ns/iter"
          },
          {
            "name": "perfect_numbers/limit=1e40",
            "value": 18889,
            "range": "± 516",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=1000",
            "value": 1235,
            "range": "± 22",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=10000",
            "value": 9863,
            "range": "± 70",
            "unit": "ns/iter"
          },
          {
            "name": "twin_primes/limit=100000",
            "value": 93274,
            "range": "± 585",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=10000",
            "value": 5566,
            "range": "± 62",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=100000",
            "value": 61377,
            "range": "± 680",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/sieve=1000000",
            "value": 664109,
            "range": "± 9258",
            "unit": "ns/iter"
          },
          {
            "name": "goldbach/pairs=10000",
            "value": 11268664,
            "range": "± 255293",
            "unit": "ns/iter"
          },
          {
            "name": "descartes/fourth",
            "value": 10,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=1",
            "value": 2,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=2",
            "value": 5,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "sq/max_digits=3",
            "value": 18,
            "range": "± 0",
            "unit": "ns/iter"
          },
          {
            "name": "pfactor/trial/2^127-1",
            "value": 61039,
            "range": "± 1111",
            "unit": "ns/iter"
          },
          {
            "name": "pfactor/prime/2^521-1",
            "value": 183335,
            "range": "± 3788",
            "unit": "ns/iter"
          },
          {
            "name": "pfactor/rho/19 digits",
            "value": 2015006,
            "range": "± 23427",
            "unit": "ns/iter"
          },
          {
            "name": "pfactor/ecm curve/71 digits",
            "value": 6987013,
            "range": "± 178211",
            "unit": "ns/iter"
          },
          {
            "name": "pfactor/ecm level 15/71 digits",
            "value": 71238217,
            "range": "± 1012698",
            "unit": "ns/iter"
          },
          {
            "name": "pfactor/factor list/2^999",
            "value": 517642,
            "range": "± 7716",
            "unit": "ns/iter"
          },
          {
            "name": "pfactor/run/2^128+1",
            "value": 369519399,
            "range": "± 3833340",
            "unit": "ns/iter"
          },
          {
            "name": "pfactor/run/10000 small numbers",
            "value": 24305261,
            "range": "± 208657",
            "unit": "ns/iter"
          },
          {
            "name": "zeta/z_1e4",
            "value": 257708,
            "range": "± 6034",
            "unit": "ns/iter"
          },
          {
            "name": "zeta/z_1e6",
            "value": 1339410,
            "range": "± 31222",
            "unit": "ns/iter"
          },
          {
            "name": "zeta/z_1e7",
            "value": 4020465,
            "range": "± 17915",
            "unit": "ns/iter"
          },
          {
            "name": "primepi/legendre/10^8",
            "value": 3574191,
            "range": "± 51609",
            "unit": "ns/iter"
          },
          {
            "name": "primepi/table/10^8",
            "value": 1519428,
            "range": "± 43540",
            "unit": "ns/iter"
          },
          {
            "name": "primepi/meissel/10^8",
            "value": 628922,
            "range": "± 11723",
            "unit": "ns/iter"
          },
          {
            "name": "primepi/lmo/10^8",
            "value": 256627,
            "range": "± 1339",
            "unit": "ns/iter"
          },
          {
            "name": "mertens/mobius/10^12+2^17",
            "value": 3827831,
            "range": "± 31412",
            "unit": "ns/iter"
          },
          {
            "name": "mertens/mertens/10^11",
            "value": 86902353,
            "range": "± 1118556",
            "unit": "ns/iter"
          }
        ]
      }
    ]
  }
}