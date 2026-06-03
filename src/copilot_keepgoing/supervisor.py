"""Run an interactive command inside a pseudo-terminal and keep it going.

The supervisor mirrors the child process to the real terminal (so it stays
fully interactive) while watching the stream for inactivity. When the child
has produced no output and received no input for ``idle_seconds``, it is
assumed to have *stopped* and is nudged with a message such as
``"Continue and never stop"`` followed by Enter.
"""

from __future__ import annotations

import errno
import fcntl
import os
import pty
import select
import signal
import struct
import sys
import termios
import time
from typing import List

try:
    import tty
except ImportError:  # pragma: no cover - non-unix
    tty = None


def _get_winsize(fd: int) -> bytes:
    try:
        return fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\x00" * 8)
    except OSError:
        return struct.pack("HHHH", 24, 80, 0, 0)


def _set_winsize(fd: int, packed: bytes) -> None:
    try:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, packed)
    except OSError:
        pass


def run(
    command: List[str],
    message: str = "Continue and never stop",
    idle_seconds: float = 10.0,
    max_nudges: int = 0,
    submit_delay: float = 0.15,
    enter: bytes = b"\r",
    verbose: bool = False,
) -> int:
    """Run *command* in a pty, nudging it with *message* when it goes idle.

    Returns the child's exit status.
    """
    if not command:
        raise ValueError("command must be a non-empty list")

    nudge_text = message.encode("utf-8", "replace")

    stdin_fd = sys.stdin.fileno()
    stdout_fd = sys.stdout.fileno()
    stdin_is_tty = os.isatty(stdin_fd)

    pid, master_fd = pty.fork()
    if pid == 0:
        # --- Child: become the target command. ---
        try:
            os.execvp(command[0], command)
        except OSError as exc:  # pragma: no cover - exercised via exit code
            sys.stderr.write(f"keepgoing: cannot run {command[0]!r}: {exc}\n")
            os._exit(127)

    # --- Parent: supervise. ---
    _set_winsize(master_fd, _get_winsize(stdout_fd))

    def _on_winch(_signum, _frame):
        _set_winsize(master_fd, _get_winsize(stdout_fd))

    old_winch = signal.signal(signal.SIGWINCH, _on_winch)

    old_term = None
    if stdin_is_tty and tty is not None:
        old_term = termios.tcgetattr(stdin_fd)
        tty.setraw(stdin_fd)

    last_event = time.monotonic()
    nudges = 0

    def _status(text: str) -> None:
        if verbose:
            os.write(stdout_fd, f"\r\n[keepgoing] {text}\r\n".encode())

    try:
        while True:
            try:
                rlist, _, _ = select.select([master_fd, stdin_fd], [], [], 0.5)
            except (OSError, select.error) as exc:  # noqa: UP024
                if getattr(exc, "args", [None])[0] == errno.EINTR:
                    continue
                raise

            if master_fd in rlist:
                try:
                    data = os.read(master_fd, 65536)
                except OSError:
                    data = b""
                if not data:
                    break  # pty closed -> child exited
                os.write(stdout_fd, data)
                last_event = time.monotonic()

            if stdin_fd in rlist:
                try:
                    data = os.read(stdin_fd, 65536)
                except OSError:
                    data = b""
                if data:
                    os.write(master_fd, data)
                    last_event = time.monotonic()

            now = time.monotonic()
            if now - last_event >= idle_seconds:
                if max_nudges and nudges >= max_nudges:
                    last_event = now  # stop nudging, keep mirroring
                    continue
                os.write(master_fd, nudge_text)
                if submit_delay > 0:
                    time.sleep(submit_delay)
                os.write(master_fd, enter)
                nudges += 1
                last_event = time.monotonic()
                _status(f"idle {idle_seconds:g}s -> nudge #{nudges}: {message}")
    finally:
        if old_term is not None:
            termios.tcsetattr(stdin_fd, termios.TCSAFLUSH, old_term)
        signal.signal(signal.SIGWINCH, old_winch)
        try:
            os.close(master_fd)
        except OSError:
            pass

    try:
        _, status = os.waitpid(pid, 0)
    except OSError:
        return 0
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    if os.WIFSIGNALED(status):
        return 128 + os.WTERMSIG(status)
    return 0
