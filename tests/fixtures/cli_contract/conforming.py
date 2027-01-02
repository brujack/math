"""Stub CLI that follows the contract and has a large-run threshold."""

import argparse
import sys

SMOKE_SIZE = 2
LARGE_RUN_THRESHOLD: int | None = 5


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Contract stub with a threshold.")
    parser.add_argument("size", nargs="?", type=int)
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    if args.smoke:
        args.size, args.show = SMOKE_SIZE, False
    elif args.size is None:
        if sys.stdin is None or not sys.stdin.isatty():
            parser.error("SIZE is required when stdin is not a terminal")
        args.size = ask_size()
    return args


def ask_size() -> int:
    try:
        return int(input("SIZE: "))
    except EOFError:
        sys.exit("no input; pass SIZE as an argument")
    except ValueError:
        # Text that is no number, or an answer that is not text at all.
        sys.exit("that is not a size")


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if (
        LARGE_RUN_THRESHOLD is not None
        and args.size >= LARGE_RUN_THRESHOLD
        and not args.yes
    ):
        print(
            f"Error: {args.size} is a large run; pass --yes to proceed.",
            file=sys.stderr,
        )
        sys.exit(1)
    lines = [f"result {i}" for i in range(1, args.size + 1)]
    with open("out.txt", "w") as handle:
        handle.write("".join(line + "\n" for line in lines))
    if args.show:
        print("\n".join(lines))
    print(f"Wrote {len(lines)} results to out.txt")


if __name__ == "__main__":
    main()
