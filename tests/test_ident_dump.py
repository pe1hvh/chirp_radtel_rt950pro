"""Tests for ``tools/ident_dump.py`` with a simulated radio (invented answers)."""

import pytest

import ident_dump
import rt950link
from conftest import F_ANSWER, M_ANSWER


def test_identify_records_all_answers_and_ends_session(radio):
    """Every answer is recorded; only the handshake and E are sent."""
    exchanges = ident_dump.identify(radio)
    rx = [data for direction, data in exchanges if direction == "RX"]
    assert rx == [rt950link.ACK, F_ANSWER, M_ANSWER, rt950link.ACK]
    assert radio.written[:3] == [rt950link.HANDSHAKE, b"F", b"M"]
    assert radio.written[3][:4] == b"SEND" and len(radio.written[3]) == 25
    assert radio.written[-1] == rt950link.END
    assert len(radio.written) == 5  # no read or write commands


def test_find_version_reports_answer_and_offset():
    """A version in ASCII is found with answer number and offset."""
    exchanges = [("TX", b"M"), ("RX", M_ANSWER)]
    hits = ident_dump.find_version(exchanges, "9.87")
    assert "answer 1 offset 8: ASCII (39 2E 38 37)" in hits


def test_find_version_bcd_and_binary():
    """BCD and binary forms are found; a leading ``ver`` is ignored."""
    exchanges = [("RX", b"\x00\x00\x29\xff"), ("RX", b"\x1d\x00")]
    hits = ident_dump.find_version(exchanges, "ver0.29")
    assert "answer 1 offset 1: BCD major minor (00 29)" in hits
    assert "answer 2 offset 0: binary minor major (1D 00)" in hits


def test_version_patterns_rejects_bad_input():
    """Text that is not ``major.minor`` is refused."""
    with pytest.raises(ValueError):
        ident_dump.version_patterns("abc")


def test_main_prints_answers(radio, capsys):
    """The output shows every transfer and the version hit."""
    assert ident_dump.main(["/dev/null", "--expect", "9.87"]) == 0
    out = capsys.readouterr().out
    assert "RX answer 3 (12 bytes): 52 54 2D 39 35 30 00 56 39 2E 38 37  |RT-950.V9.87|" in out
    assert "TX SEND key frame (25 bytes)" in out
    assert "TX E (end) (1 bytes)" in out
    assert "answer 3 offset 8: ASCII" in out


def test_empty_expect_is_refused(radio):
    """An empty ``--expect`` is a usage error."""
    with pytest.raises(SystemExit) as exc:
        ident_dump.main(["/dev/null", "--expect", ""])
    assert exc.value.code == 2


def test_version_patterns_rejects_non_ascii_digits():
    """Non-ASCII digits are refused."""
    with pytest.raises(ValueError):
        ident_dump.version_patterns("٣.٢")
