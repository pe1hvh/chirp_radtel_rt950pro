#!/usr/bin/env python3
"""Read-only serial link to the Radtel RT-950 Pro clone protocol.

A small, self-contained implementation of the part of the clone protocol
that the measurement tools in this directory need: the handshake, reading
0x80-byte blocks from the main address space (command ``R``, 0x52) and the
APRS address space (command ``T``, 0x54), and ending the session (``E``).
It has no write command, so it cannot change the radio's memory.

It does not depend on CHIRP. It is an independent reference: dumps made
with it are compared with what the CHIRP driver reads and writes.

Structure:

1. Protocol constants: handshake, commands, block size, XOR keys.
2. Raw dump layout: the segments of a raw dump file, in file order.
3. Link: handshake, block reads and the XOR decoding.
4. Serial port: opening the cable with pyserial.

Protocol (measured on the radio, see ``docs/protocol.md``):

1. Send ``PROGRAMBT9000U``; the radio answers ACK (0x06).
2. Send ``F``; the radio answers 16 bytes.
3. Send ``M``; the radio answers 12 bytes with the model (``RT-950`` plus
   spaces). Without this step the radio does not answer the ``SEND`` frame.
4. Send the 25-byte ``SEND`` frame; it selects one of 20 four-byte XOR
   keys. The radio answers ACK.
5. Read blocks: ``cmd addr_hi addr_lo 0x80``; the radio answers the 4
   header bytes and 0x80 data bytes (the echo is not checked here). Data is
   XOR-encoded; CHIRP's RT-900 family code leaves blocks at 0xF000 and above
   unencoded, which this module does not do.
6. Send ``E`` to end the session.
"""

import random
from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

__all__ = [
    "__version__",
    "HANDSHAKE",
    "ACK",
    "END",
    "CMD_READ",
    "CMD_READ_APRS",
    "BLOCK_SIZE",
    "HEADER_SIZE",
    "XOR_KEYS",
    "Segment",
    "RAW_DUMP_SEGMENTS",
    "RAW_DUMP_SIZE",
    "segment_table",
    "LinkError",
    "Link",
    "select_key",
    "xor_block",
    "open_port",
]

__version__ = "0.3.0"
"""Version of the tools in this repository."""

# ===========================================================================
# 1. Protocol constants
# ===========================================================================

HANDSHAKE = b"PROGRAMBT9000U"
"""Magic string that puts the radio into clone mode."""

ACK = b"\x06"
"""Single-byte acknowledgement sent by the radio."""

END = b"E"
"""Command that ends a clone session."""

CMD_READ = 0x52
"""Read command (``R``) for the main address space 0x0000-0xFFFF."""

CMD_READ_APRS = 0x54
"""Read command (``T``) for the separate APRS address space."""

BLOCK_SIZE = 0x80
"""Payload size in bytes of every read block."""

HEADER_SIZE = 4
"""Block header: command, address high byte, address low byte, length."""

XOR_KEYS: Tuple[bytes, ...] = (
    b"BHT ", b"CO 7", b"A ES", b" EIY", b"M PQ",
    b"XN Y", b"RVB ", b" HQP", b"W RC", b"MS N",
    b" SAT", b"K DH", b"ZO R", b"C SL", b"6RB ",
    b" JCG", b"PN V", b"J PK", b"EK L", b"I LZ",
)
"""The 20 four-byte XOR keys; the ``SEND`` frame selects one by index."""

# ===========================================================================
# 2. Raw dump layout
# ===========================================================================


@dataclass(frozen=True)
class Segment:
    """A contiguous region of the radio, read in 0x80-byte blocks."""

    command: int
    """Read command: :data:`CMD_READ` or :data:`CMD_READ_APRS`."""

    start: int
    """Start address in the radio (in the APRS space for the APRS block)."""

    length: int
    """Length in bytes; a multiple of :data:`BLOCK_SIZE`."""

    name: str
    """Short description used in tables and comparisons."""


RAW_DUMP_SEGMENTS: Tuple[Segment, ...] = (
    Segment(CMD_READ, 0x0000, 0x8000, "channels"),
    Segment(CMD_READ, 0x8000, 0x0100, "VFO A/B/C and radio state"),
    Segment(CMD_READ, 0x9000, 0x0100, "function settings"),
    Segment(CMD_READ, 0xA000, 0x0200, "DTMF"),
    Segment(CMD_READ, 0xB000, 0x0200, "FM/AM/SSB parameters"),
    Segment(CMD_READ, 0xD000, 0x0300, "FM/AM/SSB names"),
    Segment(CMD_READ_APRS, 0x0000, 0x0080, "APRS"),
    Segment(CMD_READ, 0xC000, 0x0100, "zone names"),
)
"""Layout of a raw dump file: these segments concatenated in this order.

The order and lengths are those of the raw dumps made since driver 0.1.8,
so older dump files can be compared with new ones.
"""

RAW_DUMP_SIZE = sum(segment.length for segment in RAW_DUMP_SEGMENTS)
"""Size of a raw dump file in bytes (35456)."""


def segment_table(segments: Sequence[Segment] = RAW_DUMP_SEGMENTS) -> List[str]:
    """Describe where each radio segment lands in a raw dump file.

    Args:
        segments: Segments in file order.

    Returns:
        One line per segment: file offset, read command, radio address and
        length in hexadecimal, e.g.
        ``file 0x08000  cmd 0x52  radio 0x8000  len 0x0100``.
    """
    lines = []
    offset = 0
    for seg in segments:
        lines.append(
            f"file 0x{offset:05X}  cmd 0x{seg.command:02X}  "
            f"radio 0x{seg.start:04X}  len 0x{seg.length:04X}"
        )
        offset += seg.length
    return lines


# ===========================================================================
# 3. Link
# ===========================================================================


class LinkError(RuntimeError):
    """The radio did not answer as expected (missing ACK, timeout, short data)."""


def select_key(frame: bytes) -> bytes:
    """Return the XOR key that a ``SEND`` frame selects.

    Byte 4 of the frame is a code 0x10-0x14 or 0x20-0x24. Code 0x1n selects
    ``frame[5 + 2n]``, code 0x2n selects ``frame[6 + 2n]``; that byte is the
    index into :data:`XOR_KEYS`.

    Args:
        frame: The 25-byte ``SEND`` frame.

    Returns:
        The selected 4-byte key.

    Raises:
        ValueError: If the code or the selected index is out of range.
    """
    code = frame[4]
    if 0x10 <= code <= 0x14:
        position = 5 + 2 * (code - 0x10)
    elif 0x20 <= code <= 0x24:
        position = 6 + 2 * (code - 0x20)
    else:
        raise ValueError(f"Invalid SEND code 0x{code:02X}")
    index = frame[position]
    if index >= len(XOR_KEYS):
        raise ValueError(f"Invalid key index {index}")
    return XOR_KEYS[index]


def xor_block(data: bytes, key: bytes) -> bytes:
    """Decode (or encode) a block with the session key.

    The operation is its own inverse. Bytes 0x00 and 0xFF, bytes equal to
    the key byte or its complement, and positions where the key byte is a
    space (0x20) are left unchanged. Key byte *i mod 4* is used for byte *i*.

    Args:
        data: Block payload as received.
        key: The 4-byte session key.

    Returns:
        The decoded payload, same length as ``data``.
    """
    out = bytearray(data)
    for i, value in enumerate(out):
        k = key[i % len(key)]
        if k != 0x20 and value not in (0x00, 0xFF) and value not in (k, k ^ 0xFF):
            out[i] = value ^ k
    return bytes(out)


Trace = Callable[[str, bytes], None]
"""Callback ``trace(direction, data)``; direction is ``"TX"`` or ``"RX"``."""


class Link:
    """A read-only clone session on an open serial port.

    Use :meth:`handshake` first, then :meth:`read_block` or
    :meth:`read_segments`, and :meth:`end` last. The link never sends a
    write command.
    """

    def __init__(self, port, trace: Optional[Trace] = None,
                 rng: Optional[random.Random] = None) -> None:
        """Wrap an open serial port.

        Args:
            port: Object with ``read(size)`` and ``write(data)``, normally a
                ``serial.Serial`` opened by :func:`open_port`.
            trace: Optional callback that receives every transfer as sent
                and received (before XOR decoding).
            rng: Random generator for the ``SEND`` frame; a new
                :class:`random.Random` when omitted.
        """
        self.port = port
        """The serial port (``read``/``write``)."""
        self.trace = trace
        """Callback for every transfer, or ``None``."""
        self.rng = rng or random.Random()
        """Random generator for the ``SEND`` frame."""
        self.key: Optional[bytes] = None
        """XOR key of this session; ``None`` until :meth:`handshake` succeeded."""
        self.f_answer = b""
        """The 16 bytes the radio sent after ``F``."""
        self.model = ""
        """Model string from the ``M`` answer, spaces and NULs stripped."""

    def _write(self, data: bytes) -> None:
        """Send bytes and pass them to the trace callback.

        Args:
            data: Bytes to send.

        Raises:
            LinkError: If the port accepted fewer bytes than given.
        """
        if self.trace:
            self.trace("TX", bytes(data))
        written = self.port.write(data)
        if written is not None and written != len(data):
            raise LinkError(f"Short write: {written} of {len(data)} bytes")

    def _read(self, size: int) -> bytes:
        """Read exactly ``size`` bytes and pass them to the trace callback.

        Args:
            size: Number of bytes to read.

        Returns:
            The bytes read.

        Raises:
            LinkError: If the port timed out before ``size`` bytes arrived.
        """
        data = bytearray()
        while len(data) < size:
            chunk = self.port.read(size - len(data))
            if not chunk:
                break
            data.extend(chunk)
        if self.trace and data:
            self.trace("RX", bytes(data))
        if len(data) != size:
            raise LinkError(f"Timeout: received {len(data)} of {size} bytes")
        return bytes(data)

    def _send_frame(self) -> bytes:
        """Build and send a random ``SEND`` frame.

        Returns:
            The frame that was sent.

        Raises:
            LinkError: If the port accepted fewer bytes than given.
        """
        frame = bytearray(25)
        frame[0:4] = b"SEND"
        frame[4] = (self.rng.randint(1, 2) << 4) | self.rng.randint(0, 4)
        for index in range(19):
            frame[5 + index] = self.rng.randint(0, len(XOR_KEYS) - 1)
        self._write(bytes(frame))
        return bytes(frame)

    def handshake(self) -> str:
        """Run the handshake and select the XOR key.

        Returns:
            The model string, e.g. ``"RT-950"``.

        Raises:
            LinkError: If an ACK is missing, an answer is short or the model
                string is empty.
        """
        self._write(HANDSHAKE)
        if self._read(1) != ACK:
            raise LinkError("Handshake ACK not received")
        self._write(b"F")
        self.f_answer = self._read(16)
        self._write(b"M")
        self.model = self._read(12).decode("ascii", "ignore").strip("\x00 ")
        if not self.model:
            raise LinkError("Radio did not return a model identifier")
        frame = self._send_frame()
        if self._read(1) != ACK:
            raise LinkError("Encryption ACK not received")
        self.key = select_key(frame)
        return self.model

    def read_block(self, command: int, address: int) -> bytes:
        """Read and decode one 0x80-byte block.

        Args:
            command: :data:`CMD_READ` or :data:`CMD_READ_APRS`.
            address: Start address of the block.

        Returns:
            The 0x80 decoded data bytes.

        Raises:
            LinkError: If the handshake was not done, the command is not a
                read command, or the answer is short.
        """
        if self.key is None:
            raise LinkError("Handshake not done")
        if command not in (CMD_READ, CMD_READ_APRS):
            raise LinkError(f"Not a read command: 0x{command:02X}")
        self._write(bytes((command, (address >> 8) & 0xFF, address & 0xFF, BLOCK_SIZE)))
        answer = self._read(HEADER_SIZE + BLOCK_SIZE)
        return xor_block(answer[HEADER_SIZE:], self.key)

    def read_segments(self, segments: Sequence[Segment] = RAW_DUMP_SEGMENTS,
                      progress: Optional[Callable[[int, int], None]] = None) -> bytes:
        """Read segments in order and return their data concatenated.

        Args:
            segments: Regions to read, in file order.
            progress: Optional callback ``progress(done, total)`` in blocks.

        Returns:
            The decoded data of all segments, in order.

        Raises:
            LinkError: As raised by :meth:`read_block`.
        """
        blocks = list(_blocks(segments))
        data = bytearray()
        for done, (command, address) in enumerate(blocks, start=1):
            data.extend(self.read_block(command, address))
            if progress:
                progress(done, len(blocks))
        return bytes(data)

    def end(self) -> None:
        """End the clone session with ``E``.

        Raises:
            LinkError: If the port accepted fewer bytes than given.
        """
        self._write(END)


def _blocks(segments: Iterable[Segment]) -> Iterable[Tuple[int, int]]:
    """Yield ``(command, address)`` for every block of ``segments``.

    Args:
        segments: Regions in order.

    Yields:
        The read command and start address of each 0x80-byte block.
    """
    for seg in segments:
        for address in range(seg.start, seg.start + seg.length, BLOCK_SIZE):
            yield seg.command, address


# ===========================================================================
# 4. Serial port
# ===========================================================================


def open_port(device: str, timeout: float = 3.0):
    """Open the programming cable at 115200 baud, 8N1.

    Args:
        device: Serial device, e.g. ``/dev/ttyUSB0`` or ``COM3``.
        timeout: Read and write timeout in seconds.

    Returns:
        An open ``serial.Serial``.

    Raises:
        LinkError: If pyserial is not installed.
        OSError: If the port cannot be opened (``serial.SerialException``
            is a subclass).
    """
    try:
        import serial  # pylint: disable=import-outside-toplevel
    except ImportError as exc:  # pyserial is optional for the offline tools
        raise LinkError(
            "pyserial is not installed; use CHIRP's Python "
            "(~/.local/share/pipx/venvs/chirp/bin/python)") from exc
    return serial.Serial(device, baudrate=115200, timeout=timeout,
                         write_timeout=timeout)
