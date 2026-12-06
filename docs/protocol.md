# RT-950 Pro clone protocol

115200 baud, 8N1, over the USB programming cable. All facts on this page
were measured on one RT-950 Pro with firmware 0.29 unless noted. A
read-only implementation is in `tools/rt950link.py`.

## Session

| Step | Sent | Answer |
|---|---|---|
| 1 | `PROGRAMBT9000U` | `0x06` (ACK) |
| 2 | `F` | 16 bytes |
| 3 | `M` | 12 bytes: model `RT-950` padded with spaces |
| 4 | 25-byte `SEND` frame | `0x06` |
| 5 | block reads and writes | see *Blocks* |
| 6 | `E` | none; ends the session |

**Step 3 is required.** Without `M` the radio does not answer the `SEND`
frame (measured on 2026-12-05). The CHIRP drivers of the RT-900/910/920 do
not send `M`; for the RT-950 Pro the base class got the option
`_model_ident`, which sends `M` and checks that the answer starts with
`RT-950`. The answer does not say "Pro".

## Handshake answers

Measured on 2026-10-19 with `tools/ident_dump.py`.

| Command | Answer (hex) | ASCII |
|---|---|---|
| `PROGRAMBT9000U` | `06` | |
| `F` | `01 36 01 74 04 00 05 20 02 00 02 60 01 03 30 04` | |
| `M` | `52 54 2D 39 35 30 20 20 20 20 20 20` | `RT-950      ` |
| `SEND` frame | `06` | |

CHIRP checks the `F` answer: bytes 0–7 against `_fingerprint` right after
`F` (refused with *unknown identification string*), and bytes 8–15 against
`_fingerprint2` after the `SEND` frame (refused with *unknown secondary
identification string*); both are set to the values above.

Interpretation of the `F` answer (inference, not confirmed by Radtel or
the CPS): the first twelve bytes read as three pairs of BCD frequencies in
MHz, which match the bands of the radio:

| Bytes | BCD | Probable meaning |
|---|---|---|
| 0–3 | `0136` `0174` | VHF band 136–174 MHz |
| 4–7 | `0400` `0520` | UHF band 400–520 MHz |
| 8–11 | `0200` `0260` | 200–260 MHz band |
| 12–15 | `01 03 30 04` | unknown |

The firmware version is in none of the answers (searched as ASCII `0.29`,
`029` and `29`, BCD `00 29`, binary `00 1D`, `1D 00` and `1D`), and not in
the memory read with `0x52`/`0x54` either. Whether the `F` answer differs
between firmware versions, and so could tell the old 960-channel firmware
from the 990-channel firmware, has not been tested.

## The `SEND` frame and the XOR key

The frame selects one of 20 four-byte keys:

```
BHT   CO 7  A ES   EIY  M PQ  XN Y  RVB    HQP  W RC  MS N
 SAT  K DH  ZO R  C SL  6RB    JCG  PN V  J PK  EK L  I LZ
```

Bytes 0–3 are `SEND`. Byte 4 is a code `0x10–0x14` or `0x20–0x24`; code
`0x1n` selects the key whose index is in `frame[5 + 2n]`, code `0x2n` the
one in `frame[6 + 2n]`. The other bytes are free; byte 24 is `0x00`.

CHIRP always sends the same frame, `SEND` + `0x20` + `01 01` + zeros, which
selects index 1, `CO 7`. `tools/rt950link.py` sends a random frame, as the
vendor CPS does; the radio accepts both.

Data bytes are XOR-ed with the key, key byte *i* mod 4 for data byte *i*,
except data bytes `0x00`, `0xFF`, the key byte itself and its complement;
a key byte `0x20` (space) leaves the data byte unchanged. The operation is
its own inverse.

## Blocks

Header: `cmd, addr_hi, addr_lo, 0x80`.

| Command | Meaning | Answer |
|---|---|---|
| `0x52` (`R`) | read a block of the main space | the same 4 header bytes + 0x80 encoded data bytes |
| `0x57` (`W`) | write a block of the main space: header + 0x80 encoded bytes | `0x06` |
| `0x54` (`T`) | read the APRS block | as `0x52` |
| `0x58` (`X`) | write the APRS block | `0x06` |

`0x55`, used by earlier drivers for the APRS write, gets no ACK. The APRS
write with `0x58` was first reported by NeonPlug and confirmed here.

## Timing in CHIRP

The radio stores each written block in flash before it answers.

| Item | CHIRP value |
|---|---|
| Read timeout | at least 3 s |
| ACK timeout, main space | at least 10 s |
| Pause after each written block at `0x8000` and above | 50 ms |
| ACK timeout, APRS block | 30 s (a maximum; the ACK usually comes at once) |
| Pause after the APRS block | 0.6 s |

## Write order in CHIRP

Channels `0x0000–0x77FF` → channels 961–990 `0x7800–0x7BFF` (only when one
of them changed) → VFO `0x8000–0x80FF` → function settings
`0x9000–0x907F` → DTMF `0xA000–0xA1FF` → FM/AM/SSB `0xB000–0xB1FF` →
FM/AM/SSB names `0xD000–0xD2FF` → zone names `0xC000–0xC0FF` → APRS block
(`0x58`, only when changed) → `E`.

APRS is written last, as in the vendor CPS. CHIRP shows no separate
progress for the APRS block; after the progress bar is full the upload can
still wait for the APRS ACK.
