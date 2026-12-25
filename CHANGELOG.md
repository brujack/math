# Changelog


## Bug Fixes

- correct wrong trailing digits and u64 overflow (#316)

- truncate the last digit without gmpy2 (#319)

- judge what a README measurement run wrote, not its exit status (#320)

- publish coverage badges after a human merge too (#321)

- ask the remote what it holds before the secret scan (#325)

- run --smoke at N = 3, as the CLI spec says (#336)

- keep the result when stderr goes away (#343)

- make two crates' tests run on macOS again (#347)



## CI

- give each Rust test 75 s, not 45 (#346)



## Documentation

- mark pfactor PR2 done

- mention the pfactor teaching flags in the README

- drop a stale test count and coverage figure

- backlog what math#320 and math#321 leave open

- update the Rust CLI plan's index row after math#323

- update the Rust CLI plan's index row after math#324

- update the Rust CLI plan's index row after math#326

- update the Rust CLI plan's index row after math#327

- record perfect-numbers and two lessons in the Rust CLI plan

- update the Rust CLI plan's index row after math#331

- update the Rust CLI plan's index row after math#332

- update the Rust CLI plan after math#333

- update the Rust CLI plan after math#334 and math#335

- update the Rust CLI plan after math#337 and math#338

- update the Rust CLI plan after math#339 and math#340

- ADR-0058, one CLI contract for the Rust programs (#345)

- close the uniform Rust CLI plan



## Features

- scan pushed commits for secrets with gitleaks (#315)

- scan commit and tag messages for secrets on push (#318)

- check Rust CLIs against the shared contract (#323)

- adopt the shared CLI contract (#324)

- adopt the shared CLI contract (#326)

- adopt the shared CLI contract (#327)

- adopt the shared CLI contract (#330)

- adopt the shared CLI contract (#331)

- adopt the shared CLI contract (#332)

- adopt the shared CLI contract (#333)

- adopt the shared CLI contract (#334)

- adopt the shared CLI contract, fix NaN digits (#335)

- adopt the shared CLI contract (#337)

- adopt the shared CLI contract (#338)

- adopt the shared CLI contract (#339)

- adopt the shared CLI contract (#340)

- adopt the shared CLI contract (#341)

- adopt the shared CLI contract (#342)

- check the CLI contract in every crate's make test (#344)


