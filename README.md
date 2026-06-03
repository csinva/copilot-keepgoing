# copilot-keepgoing

A tiny, dependency-free wrapper that keeps an interactive coding agent running.
It launches your agent inside a pseudo-terminal, stays fully interactive, and
whenever the agent goes quiet for a while (i.e. it *stopped* and is waiting),
it automatically types a message — `Continue and never stop` by default — and
presses Enter.

Works with **GitHub Copilot CLI** (the default), **Claude Code**, or any other
interactive terminal agent.

## Install

```bash
pip install copilot-keepgoing
# or, from this folder:
pip install .
```

Installs two equivalent commands: `copilot-keepgoing` and `keepgoing`.

> Requires a Unix-like OS (Linux/macOS). It uses a real pty, so Windows is not
> supported directly — use WSL.

## Usage

**Implicit mode** — just put `copilot-keepgoing` in front of how you normally
launch Copilot CLI. All arguments pass straight through to `copilot`:

```bash
copilot-keepgoing -- copilot   # == copilot, but nonstop
```

**Explicit mode** — put wrapper options *before* a `--`, then the command to
run after it. This is how you wrap a different agent or tune the behaviour:

```bash
copilot-keepgoing --idle 15 -- copilot --resume
copilot-keepgoing -- claude                       # Claude Code
copilot-keepgoing -m "keep going, do not stop" -i 20 -- copilot
```

## Options

| Option | Default | Meaning |
| --- | --- | --- |
| `-m`, `--message` | `Continue with more iterations: be creative and ambitious.` | Text sent when the agent goes idle. |
| `-i`, `--idle SECONDS` | `120` | Quiet time (no output **or** input) before a nudge. |
| `-n`, `--max-nudges N` | `0` | Stop after N nudges (`0` = unlimited). |
| `--submit-delay SECONDS` | `0.15` | Pause between typing the message and Enter (some TUIs need this). |
| `--newline` | off | Submit with `\n` instead of `\r` if Enter seems ignored. |
| `-v`, `--verbose` | off | Print a line each time it nudges. |

In implicit mode (no `--`), the same settings can be supplied via environment
variables: `KEEPGOING_MESSAGE`, `KEEPGOING_IDLE`, `KEEPGOING_MAX`,
`KEEPGOING_SUBMIT_DELAY`.

## How it decides the agent "stopped"

It can't read the agent's mind, so it uses inactivity as the signal: if the
process produces no output and you send no input for `--idle` seconds, it's
treated as stopped and gets nudged. While the agent is actively streaming
tokens or running a tool, the timer keeps resetting, so it won't interrupt
work in progress.

**Tuning tips**

- If it nudges *while the agent is still thinking*, raise `--idle`.
- If your agent's input box ignores the auto-Enter, try `--newline`, or raise
  `--submit-delay` to ~0.3.
- `Ctrl-C` is passed through to the agent; press it twice quickly to stop.
- A runaway nonstop loop can burn API tokens — `--max-nudges` is your safety
  valve, and `--idle` keeps it from hammering a genuinely finished task.

## License

MIT
