"""Shared test helpers: paths and a simulated RT-950 Pro (invented data only)."""

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
"""Repository root."""

sys.path.insert(0, os.path.join(ROOT, "tools"))
import rt950link  # noqa: E402  pylint: disable=wrong-import-position

F_ANSWER = bytes(range(0x30, 0x40))
"""Invented 16-byte answer to ``F``: ``"0123456789:;<=>?"``."""

M_ANSWER = b"RT-950\x00V9.87"
"""Invented 12-byte answer to ``M``."""


def pattern(command, address):
    """Return invented, address-dependent block data.

    Args:
        command: Read command of the block.
        address: Start address of the block.

    Returns:
        0x80 bytes that differ per block and include 0x00, 0xFF and
        key-like bytes, so the XOR rules are exercised.
    """
    return bytes((command + address // 0x80 + i * 7) & 0xFF for i in range(0x80))


class SimRadio:
    """Answers like the radio; records everything written to it.

    ``memory`` maps ``(command, address)`` to 0x80 plain bytes; blocks that
    are not in it are generated with :func:`pattern`. Addresses in
    ``dead`` get no answer, as a radio that stops answering.
    """

    def __init__(self, memory=None, dead=()):
        """Create the radio.

        Args:
            memory: Optional plain block data by ``(command, address)``.
            dead: Addresses of blocks that get no answer.
        """
        self.memory = dict(memory or {})
        """Plain block data by ``(command, address)``."""
        self.dead = set(dead)
        """Addresses that get no answer."""
        self.written = []
        """Every write, as bytes, in order."""
        self.key = None
        """Key selected by the SEND frame."""
        self.closed = False
        """True after :meth:`close`."""
        self._out = bytearray()

    def write(self, data):
        """Accept a command and queue the radio's answer.

        Args:
            data: Bytes sent by the tool.

        Returns:
            The number of bytes accepted.
        """
        data = bytes(data)
        self.written.append(data)
        if data == rt950link.HANDSHAKE:
            self._out += rt950link.ACK
        elif data == b"F":
            self._out += F_ANSWER
        elif data == b"M":
            self._out += M_ANSWER
        elif data[:4] == b"SEND":
            self.key = rt950link.select_key(data)
            self._out += rt950link.ACK
        elif len(data) == 4 and data[0] in (rt950link.CMD_READ, rt950link.CMD_READ_APRS):
            address = (data[1] << 8) | data[2]
            if address not in self.dead:
                plain = self.memory.get((data[0], address), pattern(data[0], address))
                self._out += data + rt950link.xor_block(plain, self.key)
        return len(data)

    def read(self, size):
        """Return up to ``size`` queued bytes.

        Args:
            size: Maximum number of bytes.

        Returns:
            The bytes; empty when nothing is queued (a timeout).
        """
        chunk = bytes(self._out[:size])
        del self._out[:size]
        return chunk

    def close(self):
        """Mark the port as closed."""
        self.closed = True


@pytest.fixture
def radio(monkeypatch):
    """Patch :func:`rt950link.open_port` to return one :class:`SimRadio`.

    Args:
        monkeypatch: pytest's monkeypatch fixture.

    Returns:
        The simulated radio the tools will talk to.
    """
    sim = SimRadio()
    monkeypatch.setattr(rt950link, "open_port", lambda device, timeout=3.0: sim)
    return sim
