"""Tests for ``tools/find_zone_names.py`` with invented data."""

import find_zone_names
import rt950link


def test_scan_finds_text_and_stops_at_dead_block():
    """Hits carry the byte address; a failed read ends the scan."""
    blocks = {(0x52, 0x8100): b"\xff" * 0x10 + b"ZONE-A" + b"\xff" * 0x6A}

    def read_block(command, address):
        """Return invented blocks; the block at 0x8200 times out."""
        if address == 0x8200:
            raise rt950link.LinkError("Timeout")
        return blocks.get((command, address), b"\xff" * 0x80)

    result = find_zone_names.scan(read_block, [b"ZONE-A"])
    assert result.found == [(0x52, 0x8110, b"ZONE-A")]
    assert result.stopped == (0x52, 0x8200, "Timeout")
    assert find_zone_names.dump_lines(result.blocks)[1].startswith("52 8110  5a 4f 4e 45 2d 41")


def test_main_with_simulated_radio(radio, tmp_path, monkeypatch, capsys):
    """The scan runs over all ranges and writes the dump file."""
    monkeypatch.chdir(tmp_path)
    radio.memory[(0x54, 0x0100)] = b"TEST" + b"\x00" * 0x7C
    assert find_zone_names.main(["/dev/null", "TEST"]) == 0
    out = capsys.readouterr().out
    assert "FOUND cmd 0x54 address 0x0100 TEST" in out
    assert list(tmp_path.glob("rt950_dump_*.txt"))
    assert radio.closed and radio.written[-1] == rt950link.END
