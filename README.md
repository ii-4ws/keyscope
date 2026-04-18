# keyscope

Cross-platform keystroke monitoring framework with window-context correlation, AES-GCM encrypted storage, and structured logging. Built for authorized security research and penetration testing.

> **Authorized Use Only.** This tool is intended for use in authorized security assessments, penetration testing engagements, and educational research. Unauthorized interception of keystrokes is illegal under the Computer Fraud and Abuse Act (18 U.S.C. § 1030), the UK Computer Misuse Act 1990, and equivalent legislation worldwide. Always obtain written authorization before deploying this tool.

## Why this exists

The original course project was 28 lines of Python across two files — `keyboard.on_press` dumping raw text to a file, and a `pynput` variant writing cleartext over SMB. No context, no encryption, no structure. Any EDR flags these libraries within seconds.

keyscope is a ground-up rewrite that does keystroke monitoring properly:

| Feature | Original (28 lines) | keyscope |
|---|---|---|
| Capture method | `pip install keyboard` / `pynput` | OS-native: `evdev` (Linux), `SetWindowsHookExW` (Windows) |
| Window context | None — keystrokes are contextless | Active window title + PID per keystroke |
| Output format | Raw text appended to file | Structured JSON-lines with timestamps |
| Encryption | None — plaintext on disk + plaintext SMB | AES-256-GCM with PBKDF2 key derivation |
| Clipboard | No | Change detection with SHA-256 dedup |
| Configuration | Hardcoded paths | YAML config with sensible defaults |
| Platform support | Separate scripts per OS | Unified CLI with platform auto-detection |
| Log rotation | Single file, grows forever | Size-based and time-based rotation |
| Analysis | Open file in notepad | Built-in viewer with search, filter, stats |
| Testability | None | 63 tests with mocked backends |
| Error handling | Crashes silently | Graceful degradation + proper shutdown |

## Architecture

```
                    ┌──────────────────────────────┐
                    │          Monitor             │
                    │       (orchestrator)          │
                    │                              │
                    ├──────────┬──────────┬─────────┤
                    │ Capture  │ Context  │Clipboard│
                    │ Backend  │ Tracker  │ Watcher │
                    ├──────────┼──────────┼─────────┤
                    │ evdev    │ xdotool  │ xclip   │  ← Linux
                    │ WinHook  │ Win32API │ Win32   │  ← Windows
                    │ pynput   │ (fallbk) │(fallbk) │  ← Fallback
                    └──────────┴────┬─────┴─────────┘
                                    │
                              ┌─────▼──────┐
                              │  KeyEvent  │ → Structured JSON
                              │  (model)   │ → AES-GCM encrypt
                              └─────┬──────┘ → Rotating files
                                    │
                              ┌─────▼──────┐
                              │   Viewer   │ → Decrypt + search
                              │   (CLI)    │ → Filter + stats
                              └────────────┘
```

One `Monitor` orchestrator wires everything. Capture backends are pluggable — the CLI auto-detects the platform and picks the right one, or you override with `--backend`.

## Install

```sh
pip install -e ".[dev]"
```

Requires Python 3.11+. On Linux, `xdotool` and `xclip` are needed for window context and clipboard monitoring:

```sh
sudo apt install xdotool xclip
```

## Usage

### Capture

```sh
# Linux (evdev backend, requires root)
sudo keyscope capture --passphrase 'my-secret-key'

# Any platform (pynput fallback, no root needed)
keyscope capture --backend pynput --passphrase 'my-secret-key'

# Custom output directory, no clipboard
keyscope capture --output-dir /tmp/logs --no-clipboard
```

Encrypted `.enc` files appear in the output directory. Press `Ctrl+C` to stop — the session summary prints on shutdown.

### View

```sh
# View all captured events
keyscope view --passphrase 'my-secret-key'

# Filter by window title
keyscope view --filter-window Firefox --passphrase 'my-secret-key'

# Session statistics
keyscope view --stats --passphrase 'my-secret-key'

# Export to JSON
keyscope view --export-json output.json --passphrase 'my-secret-key'

# Filter by time range
keyscope view --filter-after 2026-01-15T10:00:00 --passphrase 'my-secret-key'
```

### Configuration

Create `~/.config/keyscope/config.yaml` or pass `--config path/to/config.yaml`:

```yaml
backend: auto
output_dir: ./keyscope_logs
rotation_size_mb: 5
rotation_age_minutes: 60
clipboard_poll_seconds: 2
clipboard_enabled: true
log_level: INFO
```

## What's inside

- **`capture/evdev_backend.py`** — Reads directly from `/dev/input/event*` via the `evdev` library. Enumerates keyboard devices, translates scancodes, tracks modifier state. This is the showcase — it demonstrates OS-level input understanding, not library wrapping.

- **`capture/win32_backend.py`** — Installs a low-level keyboard hook via `ctypes` calling `SetWindowsHookExW(WH_KEYBOARD_LL, ...)`. Translates virtual key codes, tracks modifiers. No third-party dependency on Windows.

- **`capture/pynput_backend.py`** — Cross-platform fallback using `pynput`. Works everywhere, runs without root. The "easy" path — exists for portability.

- **`context/window.py`** — Resolves active window title and PID per keystroke. Linux: `xdotool`. Windows: `GetForegroundWindow` + `GetWindowTextW` via ctypes.

- **`context/clipboard.py`** — Background thread polls clipboard every N seconds, emits events on SHA-256 content change. Linux: `xclip`. Windows: Win32 clipboard API via ctypes.

- **`crypto.py`** — AES-256-GCM with PBKDF2-HMAC-SHA256 key derivation (480,000 iterations). Each log file gets its own random salt. Passphrase never stored.

- **`storage/writer.py`** — Encrypted JSON-lines writer. Each event line is independently AES-GCM encrypted and base64-encoded. File header stores salt and encrypted session metadata. Rotation by size (default 5MB) or age (default 1 hour).

- **`viewer.py`** — Decrypts and analyzes captured logs. Filters by time range, window title, or keyword. Computes session stats: keystrokes, duration, keys/min, top windows.

## Design notes

**Why OS-level APIs instead of pynput/keyboard?** The `keyboard` and `pynput` pip packages are well-known to behavioral EDR products. A professional assessment tool should use the same APIs the OS provides — `evdev` on Linux reads directly from the input subsystem, `SetWindowsHookExW` is the standard Win32 low-level keyboard hook. Understanding these APIs is the point.

**Why encrypt at rest?** Captured keystrokes are sensitive data. Storing them in plaintext — as the original project did — is irresponsible even in a lab environment. AES-256-GCM with per-file salts and a user-supplied passphrase means the logs are useless without the key.

**Why window correlation?** Keystrokes without context are forensically useless. Knowing that the user typed `hunter2` is meaningless without knowing it was typed into the GitHub login page. Window title + PID per keystroke turns raw capture into actionable intelligence.

**Why structured JSON?** The original project appended characters to a text file — no timestamps, no metadata, no way to analyze programmatically. JSON-lines with ISO 8601 timestamps enable filtering, statistics, and integration with analysis tooling.

## Running tests

```sh
make test      # pytest
make lint      # ruff
make typecheck # mypy
```

63 tests covering crypto round-trips, storage rotation, event filtering, backend mocking, and configuration parsing.

## References

- Microsoft, *LowLevelKeyboardProc callback function*. Win32 API documentation.
- Linux kernel, *Input event codes*. `linux/input-event-codes.h`.
- NIST SP 800-132, *Recommendation for Password-Based Key Derivation* (PBKDF2).
- NIST SP 800-38D, *Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM)*.

## License

MIT. See `LICENSE`.
