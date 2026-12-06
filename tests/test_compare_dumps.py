"""Tests for ``tools/compare_dumps.py`` with invented files."""

import compare_dumps
import rt950link

APRS_POS = 0x8900
"""Position of the APRS block in a raw dump."""

ZONE_POS = 0x8980
"""Position of the zone names (radio 0xC000) in a raw dump."""


def make_raw():
    """Return an invented raw dump.

    Returns:
        bytes: :data:`rt950link.RAW_DUMP_SIZE` bytes.
    """
    return bytes((i * 13) & 0xFF for i in range(rt950link.RAW_DUMP_SIZE))


def image_of(raw):
    """Build the CHIRP image that holds the same data as ``raw``.

    Args:
        raw: A raw dump.

    Returns:
        bytearray: Image with each segment at its CHIRP image offset.
    """
    img = bytearray(b"\xff" * (compare_dumps.APRS_IMAGE_OFFSET + 0x80))
    pos = 0
    for seg in rt950link.RAW_DUMP_SEGMENTS:
        offset = compare_dumps.image_offset(seg)
        img[offset:offset + seg.length] = raw[pos:pos + seg.length]
        pos += seg.length
    return img


def test_identical_image(tmp_path, capsys):
    """Same data gives OK for every segment and exit status 0."""
    raw = make_raw()
    (tmp_path / "r.bin").write_bytes(raw)
    (tmp_path / "c.img").write_bytes(bytes(image_of(raw)) + b"metadata")
    assert compare_dumps.main(["img", str(tmp_path / "r.bin"), str(tmp_path / "c.img")]) == 0
    out = capsys.readouterr().out
    assert out.count("OK") == 8 and "Result: identical" in out


def test_image_difference_in_aprs():
    """A changed APRS byte is reported in the APRS line."""
    raw = make_raw()
    img = image_of(raw)
    img[compare_dumps.APRS_IMAGE_OFFSET + 0x1E] ^= 1
    lines, total = compare_dumps.compare_img(raw, bytes(img))
    assert total == 1
    assert lines[6] == "APRS      128 bytes  DIFFERENT: 1 bytes, first at +0x1E"


def test_raw_against_raw_lists_addresses(tmp_path, capsys):
    """Differences are listed by radio address; APRS as APRS+offset."""
    one = make_raw()
    two = bytearray(one)
    two[0x8207] ^= 0x01  # radio 0xA007: the DTMF segment starts at 0x8200
    two[APRS_POS + 0x28] ^= 0x02
    two[ZONE_POS + 3] ^= 0x04
    lines = compare_dumps.compare_raw(one, bytes(two))
    assert lines[0] == f"0xA007     {one[0x8207]:02X} -> {two[0x8207]:02X}"
    assert any(line.startswith("APRS+0x28") for line in lines)
    assert any(line.startswith("0xC003") for line in lines)
    (tmp_path / "a.bin").write_bytes(one)
    (tmp_path / "b.bin").write_bytes(bytes(two))
    assert compare_dumps.main(["raw", str(tmp_path / "a.bin"), str(tmp_path / "b.bin")]) == 1
    assert "Differing bytes: 3" in capsys.readouterr().out


def test_wrong_size_is_reported(tmp_path, capsys):
    """A file of the wrong size gives exit status 2 and a message."""
    (tmp_path / "short.bin").write_bytes(b"\x00" * 10)
    assert compare_dumps.main(["raw", str(tmp_path / "short.bin"),
                               str(tmp_path / "short.bin")]) == 2
    assert "expected 35456" in capsys.readouterr().err


def test_short_image_is_reported(tmp_path, capsys):
    """An image without the APRS block gives exit status 2."""
    (tmp_path / "r.bin").write_bytes(make_raw())
    (tmp_path / "c.img").write_bytes(b"\xff" * 0xD300)
    assert compare_dumps.main(["img", str(tmp_path / "r.bin"), str(tmp_path / "c.img")]) == 2
    assert "too short" in capsys.readouterr().err
