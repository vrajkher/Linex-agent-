"""
Hermes Linux Super Agent — CLI entry point.

Usage:
    hermes                          # interactive REPL
    hermes "system status"          # single command
    hermes -c "sudo apt-get update" # confirmed (sudo-allowed)
    hermes --no-monitor             # disable background monitor
    hermes --evolve                 # print self-evolution report and exit
    hermes -v                       # verbose/debug logging
"""

import argparse
import logging
import sys
import os

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%H:%M:%S",
)

BANNER = r"""
  _   _
 | | | | ___ _ __ _ __ ___   ___  ___
 | |_| |/ _ \ '__| '_ ` _ \ / _ \/ __|
 |  _  |  __/ |  | | | | | |  __/\__ \
 |_| |_|\___|_|  |_| |_| |_|\___||___/

 Linux Super Agent  v1.1.0
 Type 'help' for commands  |  'exit' to quit
"""

_SEPARATOR = "─" * 55


def _print_response(resp: str) -> None:
    print(resp)
    print()


def repl(orch, confirmed: bool = False) -> None:
    print(BANNER)
    ai_status = "AI:ON" if orch._ai.available else "AI:OFF"
    mon_status = "MON:ON" if orch.monitor.running else "MON:OFF"  # type: ignore
    print(f"  [{ai_status}]  [{mon_status}]  [{orch.short_mem.__class__.__name__}]")
    print()

    while True:
        try:
            line = input("hermes> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nShutting down...")
            _shutdown(orch)
            break

        if not line:
            continue
        if line.lower() in ("exit", "quit", "q", "bye"):
            _shutdown(orch)
            break

        _print_response(orch.handle(line, confirmed=confirmed))


def _shutdown(orch) -> None:
    try:
        from hermes.monitor import monitor
        monitor.stop()
    except Exception:
        pass
    print("Bye.")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="hermes",
        description="Hermes Linux Super Agent — autonomous Linux AI agent",
    )
    parser.add_argument("command", nargs="*",
                        help="Command to execute (omit for interactive REPL)")
    parser.add_argument("-c", "--confirmed", action="store_true",
                        help="Confirm sudo/root operations without prompting")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Enable debug logging")
    parser.add_argument("--no-monitor", action="store_true",
                        help="Disable background system monitor daemon")
    parser.add_argument("--evolve", action="store_true",
                        help="Print self-evolution analysis report and exit")
    parser.add_argument("--leaderboard", action="store_true",
                        help="Print skill usage leaderboard and exit")
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logging.getLogger("hermes").setLevel(logging.DEBUG)

    # Lazy import after logging is configured
    from hermes.orchestrator import orchestrator
    from hermes.monitor import monitor
    from hermes.self_evolution import analyzer

    if args.no_monitor:
        monitor.stop()

    if args.evolve:
        print(analyzer.analyze())
        sys.exit(0)

    if args.leaderboard:
        print(analyzer.skill_leaderboard())
        sys.exit(0)

    if args.command:
        cmd = " ".join(args.command)
        result = orchestrator.handle(cmd, confirmed=args.confirmed)
        print(result)
        monitor.stop()
        sys.exit(0 if not result.startswith(("[BLOCKED]", "[ERROR]")) else 1)
    else:
        repl(orchestrator, confirmed=args.confirmed)


if __name__ == "__main__":
    main()
