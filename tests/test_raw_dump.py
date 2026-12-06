"""Tests for ``tools/raw_dump.py`` with a simulated radio (invented data)."""

import raw_dump
import rt950link


def test_main_writes_the_raw_dump(radio, tmp_path, capsys):
    """The file holds all segments, decoded, and the port is closed."""
    out = tmp_path / "raw.bin"
    assert raw_dump.main(["/dev/null", str(out)]) == 0
    assert out.stat().st_size == rt950link.RAW_DUMP_SIZE
    assert radio.closed
    assert radio.written[-1] == rt950link.END
    assert "Wrote 35456 bytes" in capsys.readouterr().out


def test_failed_read_writes_no_file(radio, tmp_path, capsys):
    """A missing answer gives exit status 1 and no file."""
    radio.dead.add(0x9000)
    out = tmp_path / "raw.bin"
    assert raw_dump.main(["/dev/null", str(out)]) == 1
    assert not out.exists()
    assert radio.closed
    assert "Read failed" in capsys.readouterr().err
