#!/usr/bin/env python3
"""Scan the RT-950 Pro for known text outside the raw dump segments.

READ-ONLY: uses only :mod:`rt950link`, which has no write command.

Written to find where the radio keeps its zone names (found at ``0xC000``);
it works for any text: set a value in the vendor CPS, write it to the radio,
then search for it here.

Structure:

1. Ranges: the address ranges that are scanned.
2. Scan: read the blocks, search them and format the dump.
3. Command line: argument parsing and ``main``.

Usage (with CHIRP's Python, which has pyserial; close CHIRP and the CPS):

    ~/.local/share/pipx/venvs/chirp/bin/python tools/find_zone_names.py /dev/ttyUSB0 ZONEA ZONEB

The scan stops at the first block the radio does not answer; the radio then
needs a power cycle. Every block that is not all ``0xFF`` or all ``0x00`` is
written as hex and ASCII to ``rt950_dump_YYYYMMDD_HHMMSS.txt``.
"""

import argparse
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rt950link  # noqa: E402  pylint: disable=wrong-import-position

__all__ = ["RANGES", "ScanResult", "scan", "dump_lines", "main"]

# ===========================================================================
# 1. Ranges
# ===========================================================================

RANGES: Tuple[Tuple[int, int, int], ...] = (
    (rt950link.CMD_READ, 0x8100, 0x9000),
    (rt950link.CMD_READ, 0x9100, 0xA000),
    (rt950link.CMD_READ, 0xA200, 0xB000),
    (rt950link.CMD_READ, 0xB200, 0xD000),
    (rt950link.CMD_READ, 0xD300, 0x10000),
    (rt950link.CMD_READ_APRS, 0x0080, 0x1000),
)
"""Scanned ranges as ``(read command, start, end)``; ``end`` is exclusive.

The gaps between the segments of a raw dump, plus the zone names at
0xC000-0xC0FF (inside 0xB200-0xD000; scanned before they were added to the
raw dump), and the APRS space after its first block.
"""

Block = Tuple[int, int]
"""Key of a block: ``(read command, address)``."""

# ===========================================================================
# 2. Scan
# ===========================================================================


@dataclass
class ScanResult:
    """What a scan found."""

    blocks: Dict[Block, bytes] = field(default_factory=dict)
    """Decoded data of every block read, by ``(command, address)``."""

    found: List[Tuple[int, int, bytes]] = field(default_factory=list)
    """Hits as ``(command, address of the first byte, text)``."""

    stopped: Optional[Tuple[int, int, str]] = None
    """``(command, address, error)`` of the block that failed, or ``None``."""


def scan(read_block: Callable[[int, int], bytes], needles: Sequence[bytes],
         ranges: Sequence[Tuple[int, int, int]] = RANGES) -> ScanResult:
    """Read every block of ``ranges`` and search it for ``needles``.

    A text that crosses a block boundary is not found. Only the first
    occurrence of each text per block is reported.

    Args:
        read_block: Function ``read_block(command, address)`` returning the
            0x80 decoded bytes, normally :meth:`rt950link.Link.read_block`.
        needles: Texts to search for, as bytes.
        ranges: ``(command, start, end)`` ranges to read.

    Returns:
        The blocks read, the hits and, when a read failed, where it stopped.
    """
    result = ScanResult()
    for command, start, end in ranges:
        for address in range(start, end, rt950link.BLOCK_SIZE):
            try:
                data = read_block(command, address)
            except rt950link.LinkError as exc:
                result.stopped = (command, address, str(exc))
                return result
            result.blocks[(command, address)] = data
            for needle in needles:
                position = data.find(needle)
                if position >= 0:
                    result.found.append((command, address + position, needle))
    return result


def dump_lines(blocks: Dict[Block, bytes]) -> List[str]:
    """Format the blocks that hold data as hex and ASCII, 16 bytes per line.

    Args:
        blocks: Decoded blocks by ``(command, address)``.

    Returns:
        Lines like ``52 C000  41 42 ...  AB...``, sorted by command and
        address; blocks that are all ``0xFF`` or all ``0x00`` are left out.
    """
    lines = []
    for (command, address), data in sorted(blocks.items()):
        if data in (b"\xff" * len(data), b"\x00" * len(data)):
            continue
        for i in range(0, len(data), 16):
            row = data[i:i + 16]
            text = "".join(chr(b) if 32 <= b < 127 else "." for b in row)
            lines.append(f"{command:02X} {address + i:04X}  {row.hex(' ')}  {text}")
    return lines


# ===========================================================================
# 3. Command line
# ===========================================================================


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Scan the radio for the texts on the command line and write the dump.

    Args:
        argv: Arguments without the program name; ``None`` uses
            ``sys.argv[1:]``.

    Returns:
        0 when the scan completed, 1 when the port could not be used, the
        handshake failed or the scan stopped early.

    Raises:
        UnicodeEncodeError: If a search text is not ASCII.
        OSError: If the dump file cannot be written.
    """
    parser = argparse.ArgumentParser(
        description="Search RT-950 Pro memory for known text (read-only).")
    parser.add_argument("port", help="serial port of the cable, e.g. /dev/ttyUSB0")
    parser.add_argument("text", nargs="+", help="ASCII text to search for")
    args = parser.parse_args(argv)
    needles = [text.encode("ascii") for text in args.text]
    try:
        port = rt950link.open_port(args.port, timeout=2.0)
    except (rt950link.LinkError, OSError) as exc:
        print(f"Cannot open {args.port}: {exc}", file=sys.stderr)
        return 1
    try:
        link = rt950link.Link(port)
        print("Radio:", link.handshake())
        result = scan(link.read_block, needles)
        link.end()
    except (rt950link.LinkError, OSError) as exc:
        print(f"Radio did not answer: {exc}", file=sys.stderr)
        return 1
    finally:
        port.close()
    out = Path(time.strftime("rt950_dump_%Y%m%d_%H%M%S.txt"))
    out.write_text("\n".join(dump_lines(result.blocks)) + "\n", encoding="ascii")
    if result.stopped:
        command, address, error = result.stopped
        print(f"Stopped at cmd 0x{command:02X} address 0x{address:04X}: {error}")
        print("Power-cycle the radio before using CHIRP again.")
    for command, address, needle in result.found:
        print(f"FOUND cmd 0x{command:02X} address 0x{address:04X} {needle.decode()}")
    if not result.found:
        print("Search strings not found in the scanned ranges.")
    print("Dump (non-empty blocks only):", out)
    return 1 if result.stopped else 0


if __name__ == "__main__":
    sys.exit(main())
