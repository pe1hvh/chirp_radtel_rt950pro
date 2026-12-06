#!/usr/bin/env python3
"""Read the RT-950 Pro and save the memory exactly as read. READ-ONLY.

Uses only :mod:`rt950link`, which has no write command. The output is the
reference against which the CHIRP driver is checked: compare it with a
CHIRP image (``tools/compare_dumps.py img``) or with another dump
(``tools/compare_dumps.py raw``).

Structure:

1. Constants: default file name pattern.
2. Dump: read the radio and write the file.
3. Command line: argument parsing and ``main``.

Usage (with CHIRP's Python, which has pyserial; close CHIRP and the vendor
CPS first so the serial port is free):

    ~/.local/share/pipx/venvs/chirp/bin/python tools/raw_dump.py /dev/ttyUSB0
    ~/.local/share/pipx/venvs/chirp/bin/python tools/raw_dump.py /dev/ttyUSB0 raw.bin

The output file is the segments of :data:`rt950link.RAW_DUMP_SEGMENTS`
concatenated in order (35456 bytes).
"""

import argparse
import sys
import time
from pathlib import Path
from typing import Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rt950link  # noqa: E402  pylint: disable=wrong-import-position

__all__ = ["DEFAULT_NAME", "dump", "main"]

# ===========================================================================
# 1. Constants
# ===========================================================================

DEFAULT_NAME = "rt950pro-raw-%Y%m%d-%H%M%S.bin"
"""Default output file name, a :func:`time.strftime` pattern (local time)."""

# ===========================================================================
# 2. Dump
# ===========================================================================


def dump(port, out_path: Path) -> int:
    """Read the radio over an open port and write the raw dump.

    Runs the handshake (prints the model), reads all segments of
    :data:`rt950link.RAW_DUMP_SEGMENTS`, ends the session with ``E`` and
    writes the file only after the complete read succeeded.

    Args:
        port: Open serial port (``read``/``write``).
        out_path: Output file; overwritten if it exists.

    Returns:
        Number of bytes written.

    Raises:
        rt950link.LinkError: On a missing ACK, a timeout or short data.
            If the handshake fails, ``E`` is not sent.
        OSError: If the port fails (serial errors are OSError subclasses)
            or the file cannot be written.
    """
    link = rt950link.Link(port)
    print(f"Radio model: {link.handshake()}")
    try:
        data = link.read_segments()
    finally:
        link.end()
    out_path.write_bytes(data)
    return len(data)


# ===========================================================================
# 3. Command line
# ===========================================================================


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse the command line, read the radio and report the result.

    Args:
        argv: Arguments without the program name; ``None`` uses
            ``sys.argv[1:]``.

    Returns:
        Exit status: 0 on success, 1 when the port cannot be opened or the
        read or write failed
        (argparse exits with 2 on invalid arguments).
    """
    parser = argparse.ArgumentParser(
        description="Read the RT-950 Pro and save the raw memory (read-only).")
    parser.add_argument("port", help="serial port of the cable, e.g. /dev/ttyUSB0")
    parser.add_argument(
        "output", nargs="?",
        help="output file (default: " + DEFAULT_NAME.replace("%", "%%") + ")")
    args = parser.parse_args(argv)
    out_path = Path(args.output or time.strftime(DEFAULT_NAME))
    print(f"Tool version: {rt950link.__version__}")
    try:
        port = rt950link.open_port(args.port)
        try:
            size = dump(port, out_path)
        finally:
            port.close()
    except (rt950link.LinkError, OSError) as exc:
        print(f"Read failed: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {size} bytes to {out_path}")
    for line in rt950link.segment_table():
        print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
