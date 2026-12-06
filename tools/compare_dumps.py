#!/usr/bin/env python3
"""Compare RT-950 Pro raw dumps with each other or with a CHIRP image.

Reads files only; never opens a serial port.

Structure:

1. Layout: raw dump positions and CHIRP image positions.
2. Comparisons: raw dump against CHIRP image, raw dump against raw dump.
3. Command line: argument parsing and ``main``.

Usage:

    python3 tools/compare_dumps.py img RAW_DUMP CHIRP_IMG
        Compare a raw dump (``tools/raw_dump.py``) with a CHIRP image of the
        same radio state, segment by segment, including the APRS block.
        Shows whether the CHIRP driver reads every byte the same way.

    python3 tools/compare_dumps.py raw RAW_DUMP_1 RAW_DUMP_2
        List every byte that differs between two raw dumps, by radio
        address (APRS bytes as ``APRS+0xNN``). Made before and after a
        change in the vendor CPS or in CHIRP, it shows which bytes the
        change touched.

A CHIRP image of the RT-950 Pro driver keeps every segment at its radio
address and the APRS block at :data:`APRS_IMAGE_OFFSET`; CHIRP's metadata
follows after the memory.
"""

import argparse
import sys
from pathlib import Path
from typing import Iterator, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rt950link  # noqa: E402  pylint: disable=wrong-import-position

__all__ = [
    "APRS_IMAGE_OFFSET",
    "CompareError",
    "read_raw",
    "byte_labels",
    "image_offset",
    "compare_img",
    "compare_raw",
    "main",
]

# ===========================================================================
# 1. Layout
# ===========================================================================

APRS_IMAGE_OFFSET = 0xD300
"""Position of the 0x80-byte APRS block in a CHIRP image of the driver."""


class CompareError(ValueError):
    """A file does not have the expected size."""


def read_raw(path: Path) -> bytes:
    """Read a raw dump and check its size.

    Args:
        path: File written by ``tools/raw_dump.py``.

    Returns:
        The file contents.

    Raises:
        CompareError: If the size is not :data:`rt950link.RAW_DUMP_SIZE`.
        OSError: If the file cannot be read.
    """
    data = Path(path).read_bytes()
    if len(data) != rt950link.RAW_DUMP_SIZE:
        raise CompareError(
            f"{path}: {len(data)} bytes, expected {rt950link.RAW_DUMP_SIZE}")
    return data


def _segment_label(segment: rt950link.Segment) -> str:
    """Return the short label of a segment.

    Args:
        segment: A segment of the raw dump layout.

    Returns:
        ``"APRS"`` for the APRS block, else the start address as ``0xNNNN``.
    """
    if segment.command == rt950link.CMD_READ_APRS:
        return "APRS"
    return f"0x{segment.start:04X}"


def image_offset(segment: rt950link.Segment) -> int:
    """Return where a segment starts in a CHIRP image.

    Args:
        segment: A segment of the raw dump layout.

    Returns:
        :data:`APRS_IMAGE_OFFSET` for the APRS block, else the radio address.
    """
    if segment.command == rt950link.CMD_READ_APRS:
        return APRS_IMAGE_OFFSET
    return segment.start


def byte_labels() -> Iterator[Tuple[int, str]]:
    """Yield the position and radio address label of every raw dump byte.

    Yields:
        ``(position in the raw dump, label)``; the label is ``0xNNNN`` for
        the main address space and ``APRS+0xNN`` for the APRS block.
    """
    position = 0
    for seg in rt950link.RAW_DUMP_SEGMENTS:
        for i in range(seg.length):
            if seg.command == rt950link.CMD_READ_APRS:
                yield position + i, f"APRS+0x{i:02X}"
            else:
                yield position + i, f"0x{seg.start + i:04X}"
        position += seg.length


# ===========================================================================
# 2. Comparisons
# ===========================================================================


def compare_img(raw: bytes, img: bytes) -> Tuple[List[str], int]:
    """Compare a raw dump with a CHIRP image, segment by segment.

    Args:
        raw: Raw dump contents (:data:`rt950link.RAW_DUMP_SIZE` bytes).
        img: CHIRP image contents.

    Returns:
        Report lines (one per segment, e.g. ``0x8000    256 bytes  OK`` or
        ``... DIFFERENT: 3 bytes, first at +0x1A``) and the total number of
        differing bytes.

    Raises:
        CompareError: If the image is too short to hold the APRS block.
    """
    if len(img) < APRS_IMAGE_OFFSET + 0x80:
        raise CompareError(
            f"CHIRP image has {len(img)} bytes; too short for the APRS block "
            f"at 0x{APRS_IMAGE_OFFSET:04X}")
    lines = []
    total = 0
    position = 0
    for seg in rt950link.RAW_DUMP_SEGMENTS:
        offset = image_offset(seg)
        diff = [i for i in range(seg.length)
                if raw[position + i] != img[offset + i]]
        label = _segment_label(seg)
        if diff:
            lines.append(f"{label:<7} {seg.length:5d} bytes  DIFFERENT: "
                         f"{len(diff)} bytes, first at +0x{diff[0]:X}")
        else:
            lines.append(f"{label:<7} {seg.length:5d} bytes  OK")
        total += len(diff)
        position += seg.length
    return lines, total


def compare_raw(one: bytes, two: bytes) -> List[str]:
    """List every byte that differs between two raw dumps.

    Args:
        one: First raw dump (the "before" state).
        two: Second raw dump (the "after" state).

    Returns:
        One line per differing byte, e.g. ``0xA007     01 -> 03``.
    """
    return [f"{label:<10} {one[pos]:02X} -> {two[pos]:02X}"
            for pos, label in byte_labels() if one[pos] != two[pos]]


# ===========================================================================
# 3. Command line
# ===========================================================================


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the comparison given on the command line and print the result.

    Args:
        argv: Arguments without the program name; ``None`` uses
            ``sys.argv[1:]``.

    Returns:
        0 when the files are identical, 1 when bytes differ, 2 when a file
        cannot be read or has the wrong size (argparse also exits with 2 on
        invalid arguments).
    """
    parser = argparse.ArgumentParser(
        description="Compare RT-950 Pro raw dumps and CHIRP images (read-only).")
    sub = parser.add_subparsers(dest="mode", required=True)
    img = sub.add_parser("img", help="raw dump against a CHIRP image")
    img.add_argument("raw", type=Path, help="raw dump from tools/raw_dump.py")
    img.add_argument("image", type=Path, help="CHIRP .img of the same radio state")
    raw = sub.add_parser("raw", help="raw dump against raw dump")
    raw.add_argument("first", type=Path, help="raw dump before the change")
    raw.add_argument("second", type=Path, help="raw dump after the change")
    args = parser.parse_args(argv)
    try:
        if args.mode == "img":
            lines, total = compare_img(read_raw(args.raw), args.image.read_bytes())
            print("\n".join(lines))
            print("Result:", "identical" if total == 0 else f"{total} bytes differ")
        else:
            lines = compare_raw(read_raw(args.first), read_raw(args.second))
            total = len(lines)
            print("\n".join(lines + [f"Differing bytes: {total}"]))
    except (CompareError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
