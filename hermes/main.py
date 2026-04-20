"""
Hermes Linux Super Agent — CLI entry point.

Usage:
    python -m hermes.main                     # interactive REPL
    python -m hermes.main "system status"     # single command
    python -m hermes.main -c "ls -la /"       # confirmed (sudo-allowed)
"""

import argparse
import logging
import sys

from hermes.orchestrator import orchestrator

logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s  %(name)s  %(message)s",
)


BANNER = r"""
  _   _
 | | | | ___ _ __ _ __ ___   ___  ___
 | |_| |/ _ \ '__| '_ ` _ \ / _ \/ __|
 |  _  |  __/ |  | | | | | |  __/\__ \
 |_| |_|\___|_|  |_| |_| |_|\___||___/

 Linux Super Agent  —  type 'help' for commands, 'exit' to quit
"""


def repl(confirmed: bool = False) -> None:
    print(BANNER)
    while True:
        try:
            line = input("hermes> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            break

        if not line:
            continue
        if line.lower() in ("exit", "quit", "q"):
            print("Bye.")
            break

        response = orchestrator.handle(line, confirmed=confirmed)
        print(response)
        print()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="hermes",
        description="Hermes Linux Super Agent",
    )
    parser.add_argument("command", nargs="*", help="Command to run (omit for REPL)")
    parser.add_argument("-c", "--confirmed", action="store_true",
                        help="Confirm sudo/root operations")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Enable debug logging")
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if args.command:
        cmd = " ".join(args.command)
        result = orchestrator.handle(cmd, confirmed=args.confirmed)
        print(result)
        sys.exit(0 if result and not result.startswith("[BLOCKED]") else 1)
    else:
        repl(confirmed=args.confirmed)


if __name__ == "__main__":
    main()
