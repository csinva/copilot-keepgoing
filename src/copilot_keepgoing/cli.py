"""Command-line interface for copilot-keepgoing.

Two ways to invoke it:

1. Implicit (wrap copilot, pass its args straight through)::

       copilot-keepgoing --resume          # == `copilot --resume`, but nonstop

2. Explicit (wrap any command; put wrapper options before ``--``)::

       copilot-keepgoing --idle 15 --message "Keep going" -- copilot --resume
       copilot-keepgoing -- claude          # works for Claude Code too

Wrapper options are only parsed when they appear *before* a ``--`` separator,
so in implicit mode everything is forwarded to copilot untouched. In implicit
mode you can still configure behaviour through environment variables:

    KEEPGOING_IDLE, KEEPGOING_MESSAGE, KEEPGOING_MAX, KEEPGOING_SUBMIT_DELAY
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional, Sequence

from . import supervisor

DEFAULT_MESSAGE = "Continue with more iterations: be creative and ambitious."
DEFAULT_IDLE = 120.0
DEFAULT_COMMAND = "copilot"


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ[name])
    except (KeyError, ValueError):
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ[name])
    except (KeyError, ValueError):
        return default


def _split_argv(argv: Sequence[str]):
    """Split argv into (wrapper_args, target_command) around the first ``--``."""
    argv = list(argv)
    if "--" in argv:
        i = argv.index("--")
        return argv[:i], argv[i + 1 :]
    # Implicit mode: no wrapper flags, everything goes to the default command.
    return [], [DEFAULT_COMMAND, *argv]


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="copilot-keepgoing",
        description=(
            "Run an interactive coding agent (GitHub Copilot CLI by default) "
            "and automatically nudge it to continue whenever it stops."
        ),
        epilog=(
            "Examples:\n"
            "  copilot-keepgoing --resume\n"
            "  copilot-keepgoing --idle 15 -- copilot --resume\n"
            "  copilot-keepgoing -- claude\n\n"
            "In implicit mode (no '--'), all arguments are passed to 'copilot' "
            "and options can be set via KEEPGOING_* environment variables."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "-m", "--message",
        default=os.environ.get("KEEPGOING_MESSAGE", DEFAULT_MESSAGE),
        help='Text sent (then Enter) when the agent goes idle. Default: "%(default)s"',
    )
    p.add_argument(
        "-i", "--idle", type=float,
        default=_env_float("KEEPGOING_IDLE", DEFAULT_IDLE),
        metavar="SECONDS",
        help="Seconds of no output/input before nudging. Default: %(default)s",
    )
    p.add_argument(
        "-n", "--max-nudges", type=int,
        default=_env_int("KEEPGOING_MAX", 0),
        metavar="N",
        help="Stop nudging after N times (0 = unlimited). Default: %(default)s",
    )
    p.add_argument(
        "--submit-delay", type=float,
        default=_env_float("KEEPGOING_SUBMIT_DELAY", 0.15),
        metavar="SECONDS",
        help="Pause between typing the message and pressing Enter, which some "
             "TUIs need to register the paste. Default: %(default)s",
    )
    p.add_argument(
        "--newline", action="store_true",
        help=r"Submit with '\n' instead of '\r' (try this if Enter is ignored).",
    )
    p.add_argument(
        "-v", "--verbose", action="store_true",
        help="Print a status line each time a nudge is sent.",
    )
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    parser = _build_parser()

    # Show wrapper help if asked before any command is given.
    if not argv or (argv[0] in ("-h", "--help") and "--" not in argv):
        parser.parse_args(["--help"])  # exits

    wrapper_args, command = _split_argv(argv)
    args = parser.parse_args(wrapper_args)

    if not command:
        parser.error("no command to run (nothing after '--')")

    try:
        return supervisor.run(
            command=command,
            message=args.message,
            idle_seconds=args.idle,
            max_nudges=args.max_nudges,
            submit_delay=args.submit_delay,
            enter=b"\n" if args.newline else b"\r",
            verbose=args.verbose,
        )
    except FileNotFoundError:
        sys.stderr.write(f"copilot-keepgoing: command not found: {command[0]}\n")
        return 127
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
