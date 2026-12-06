"""Tests for ``tools/rt950link.py`` with a simulated radio (invented data)."""

import random

import pytest

import rt950link
from conftest import M_ANSWER, SimRadio, pattern


def test_select_key_follows_the_code_rule():
    """Code 0x1n takes frame[5 + 2n], code 0x2n takes frame[6 + 2n]."""
    frame = bytearray(25)
    frame[0:4] = b"SEND"
    frame[5:24] = bytes(range(19))
    frame[4] = 0x12
    assert rt950link.select_key(bytes(frame)) == rt950link.XOR_KEYS[4]
    frame[4] = 0x23
    assert rt950link.select_key(bytes(frame)) == rt950link.XOR_KEYS[7]


def test_select_key_of_chirps_fixed_frame_is_co7():
    """The fixed frame of CHIRP's RT-900 family driver selects ``CO 7``."""
    frame = b"SEND \x01\x01" + b"\x00" * 18
    assert len(frame) == 25
    assert rt950link.select_key(frame) == b"CO 7"


def test_select_key_rejects_bad_code():
    """A code outside 0x10-0x14 / 0x20-0x24 is refused."""
    with pytest.raises(ValueError):
        rt950link.select_key(b"SEND\x15" + b"\x00" * 20)


def test_xor_block_rules_and_inverse():
    """0x00, 0xFF, the key byte, its complement and space key bytes stay."""
    key = b"A ES"
    data = bytes((0x00, 0x41, 0xFF, 0x53, 0x41 ^ 0xFF, 0x10, 0x10, 0x10))
    out = rt950link.xor_block(data, key)
    assert out[0] == 0x00 and out[2] == 0xFF and out[3] == 0x53
    assert out[1] == 0x41  # equal to the key byte
    assert out[4] == 0x41 ^ 0xFF  # complement of the key byte
    assert out[5] == 0x10  # key byte is a space
    assert out[6] == 0x10 ^ ord("E")
    assert rt950link.xor_block(out, key) == data


def test_handshake_and_read_segments():
    """The link decodes what the radio encodes, in raw dump order."""
    sim = SimRadio()
    link = rt950link.Link(sim, rng=random.Random(1))
    assert link.handshake() == M_ANSWER.decode("ascii", "ignore").strip("\x00 ")
    data = link.read_segments()
    link.end()
    assert len(data) == rt950link.RAW_DUMP_SIZE == 35456
    assert data[:0x80] == pattern(rt950link.CMD_READ, 0)
    aprs_pos = 0x8000 + 0x100 + 0x100 + 0x200 + 0x200 + 0x300
    assert data[aprs_pos:aprs_pos + 0x80] == pattern(rt950link.CMD_READ_APRS, 0)
    assert sim.written[-1] == rt950link.END


def test_link_sends_no_write_command():
    """Only the handshake, read headers and E are sent."""
    sim = SimRadio()
    link = rt950link.Link(sim)
    link.handshake()
    link.read_segments()
    link.end()
    for data in sim.written[4:-1]:
        assert len(data) == 4 and data[0] in (0x52, 0x54) and data[3] == 0x80
    with pytest.raises(rt950link.LinkError):
        link.read_block(0x57, 0x0000)


def test_read_before_handshake_is_refused():
    """A block cannot be read without a session key."""
    with pytest.raises(rt950link.LinkError):
        rt950link.Link(SimRadio()).read_block(rt950link.CMD_READ, 0)


def test_timeout_raises_link_error():
    """A block without an answer raises LinkError."""
    link = rt950link.Link(SimRadio(dead={0x0080}))
    link.handshake()
    link.read_block(rt950link.CMD_READ, 0)
    with pytest.raises(rt950link.LinkError):
        link.read_block(rt950link.CMD_READ, 0x0080)


def test_trace_sees_every_transfer():
    """The trace callback receives TX and RX in order."""
    seen = []
    link = rt950link.Link(SimRadio(), trace=lambda d, b: seen.append((d, b)))
    link.handshake()
    assert [d for d, _ in seen] == ["TX", "RX"] * 4


def test_segment_table_offsets():
    """The table lists file offsets of the raw dump layout."""
    table = rt950link.segment_table()
    assert table[1] == "file 0x08000  cmd 0x52  radio 0x8000  len 0x0100"
    assert table[6] == "file 0x08900  cmd 0x54  radio 0x0000  len 0x0080"
    assert table[7] == "file 0x08980  cmd 0x52  radio 0xC000  len 0x0100"
