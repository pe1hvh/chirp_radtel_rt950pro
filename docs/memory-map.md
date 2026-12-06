# RT-950 Pro memory map

Radio: Radtel RT-950 Pro, firmware 0.29 (10 zones × 99 channels), vendor
CPS RT-950PRO_CPS V1.3.3.

Status legend:

- **HW**: confirmed on a real radio: written (with the CPS, CHIRP or the
  radio menu), read back with `tools/raw_dump.py` and compared byte by
  byte (`tools/compare_dumps.py`).
- **CPS**: value lists and labels as shown by the vendor CPS; the stored
  index of the first value was confirmed on the radio, the order of the
  others follows the CPS list.
- **ext**: from another source, not confirmed here.

The CHIRP driver (`RT950Pro` in `chirp/drivers/radtel_rt900.py`) uses the
same layout. See the [technical design](technical-design.md).

## Address spaces

The radio has two address spaces, both read and written in blocks of 0x80
bytes (see [protocol.md](protocol.md)):

| Space | Read | Write | Content |
|---|---|---|---|
| main | `0x52` (`R`) | `0x57` (`W`) | channels, VFO, settings, names |
| APRS | `0x54` (`T`) | `0x58` (`X`) | one block of 0x80 bytes with the APRS settings |

## Main address space

| Range | Size | Content | Read by CHIRP | Written by CHIRP | Status |
|---|---|---|---|---|---|
| `0x0000–0x7BBF` | 990 × 32 | Channels: 10 zones × 99. Zone *z*, channel *n* is channel `(z − 1) × 99 + n` | yes | `0x0000–0x77FF` always | HW |
| `0x7800–0x7BFF` | 0x400 | Channels 961–990 (part of the row above) and 0x40 unused bytes | yes | only when one of these channels changed | HW, see note |
| `0x7C00–0x7FFF` | 0x400 | Unused (all `0xFF` on the test radio) | yes | never | HW |
| `0x8000–0x805F` | 3 × 32 | VFO A, B, C | yes | yes | HW |
| `0x8060–0x807F` | 0x20 | Unknown | yes | yes, unchanged | HW |
| `0x8080–0x80FF` | 0x80 | Radio state, kept by the radio itself | yes | yes, unchanged | HW, see note |
| `0x9000–0x904C` | 0x4D | Function settings | yes | yes | HW |
| `0x904D–0x907F` | | Unknown | yes | yes, unchanged | HW |
| `0x9080–0x90FF` | 0x80 | Unknown | yes | never | HW, see note |
| `0xA000–0xA1FF` | 0x200 | DTMF | yes | yes | HW |
| `0xB000–0xB1FF` | 0x200 | FM/AM/SSB channels and settings | yes | yes | HW |
| `0xC000–0xC09F` | 10 × 16 | Zone names | yes (`0xC000–0xC0FF`) | yes (`0xC000–0xC0FF`) | HW |
| `0xD000–0xD2FF` | 0x300 | FM/AM/SSB channel names | yes | yes | HW |
| `0xE000–` | | Unknown, possibly calibration | no | never | ext (NeonPlug) |

"Yes, unchanged" means CHIRP writes the bytes back as it read them; it has
no fields for them.

**Note on `0x7800–0x7FFF`.** On firmware with 10 × 99 zones this range
holds channels 961–990. NeonPlug reports calibration-like data there on
another unit (probably older 960-channel firmware) and changed TX
behaviour after writing it (ext). CHIRP therefore writes `0x7800–0x7BFF`
only when one of channels 961–990 was changed, and never writes
`0x7C00–0x7FFF`.

**Note on `0x8080–0x80FF`.** The radio keeps its own state here: tuning the
frequency one step on the radio changes bytes in this range (HW). When only
`0x8000–0x807F` was written, the radio once erased `0x8080–0x80FF` (101
bytes became `0xFF`; HW, test D in [status.md](status.md)). Since then
CHIRP writes the whole range `0x8000–0x80FF` as read. After that erase the
radio needed a power cycle before the restored values stayed.

**Note on `0x9080–0x90FF`.** On the test radio this range was all `0xFF` in
one dump and held data in the next, after the CPS had written the radio:
mostly a shifted copy of `0x9000–0x905F`, some `0x00` bytes and `3A 65`
(HW). What it is, and whether the CPS or the radio writes it, is not known.

## Channel record (32 bytes, at `0x0000 + 32 × (channel − 1)`)

| Offset | Size | Field | Stored values |
|---|---|---|---|
| 0 | 4 | RX frequency | BCD, little-endian, 10 Hz units |
| 4 | 4 | TX frequency | as RX frequency |
| 8 | 2 | RX tone | little-endian: `0x0000` (or `0xFFFF`) off; 1–105 DCS normal, 106–210 DCS inverted (1-based index in the DCS list); `0x0258` and up CTCSS × 10 |
| 10 | 2 | TX tone | as RX tone |
| 12 | 1 | Signalling | low nibble: signalling code; high nibble unknown |
| 13 | 1 | PTT ID | bits 1–0; bits 7–2 unknown |
| 14 | 1 | Scramble, power | high nibble: 0 off, 1–8; low nibble: 0 High, 1 Medium, 2 Low |
| 15 | 1 | Flags | b7 FHSS learning, b6 narrow, b5–4 encryption 0–3, b3 busy lockout, b2 scan, b1 unknown (0 on all channels of the test radio), b0 AM |
| 16 | 3 | FHSS code | little-endian, 0–0x7FFFFF |
| 19 | 1 | FHSS code flag | `0xA0` when a code is set, `0xFF` when blank |
| 20 | 12 | Name | 12 characters, `0xFF` padded |

Empty channel: byte 0 is `0xFF` (CHIRP writes all 32 bytes as `0xFF` when
a channel is deleted).

Band rules of the radio (HW): 18–64 MHz is FM only and 118–137 MHz
(airband) is AM only; CHIRP stores those modes and warns when another mode
was chosen.

## VFO record (32 bytes, at `0x8000 + 32 × n`, n = 0 A, 1 B, 2 C)

Labels as on the CPS *VFO Mode* screen. All rows HW: written with the CPS
or the radio menu and read back.

| Offset | Size | Field | Stored values (CPS label) |
|---|---|---|---|
| 0 | 8 | Rx Freq | one decimal digit per byte, 10 Hz units |
| 8 | 2 | Rx QT/DQT | as the channel tone |
| 10 | 2 | Tx QT/DQT | as the channel tone |
| 12 | 1 | unknown | `0xFF` on the test radio |
| 13 | 1 | Busy Lockout | bit 0: 0 OFF, 1 ON |
| 14 | 1 | Offset Dir, Signalling | bits 5–4: 0 None, 1 Plus, 2 Minus; low nibble 0–14 (CPS shows 1–15) |
| 15 | 1 | unknown | `0xFF` on the test radio |
| 16 | 1 | Scramble, Tx Power | high nibble 0 OFF, 1–8; low nibble 0 High, 1 Middle, 2 Low |
| 17 | 1 | Bandwidth, Encryption, RX modulation | bit 6: 0 Wide, 1 Narrow; bits 5–4: 0 OFF, 1–3; bit 0: 0 FM, 1 AM; bit 7: FHSS learning (not shown by the CPS) |
| 18 | 1 | Freq Band | low nibble 0 VHF, 1 UHF; derived from Rx Freq: VHF below 300 MHz, UHF from 300 MHz (read-only in the CPS; CHIRP sets it the same way when Rx Freq is changed) |
| 19 | 1 | Step Freq | low nibble, see below |
| 20 | 7 | Offset Freq | one decimal digit per byte, 100 Hz units |
| 27 | 5 | unknown | `0xFF` on the test radio |

**Step Freq (byte 19).** Index 0–9: 2.5, 5.0, 6.25, 8.33, 10.0, 12.5, 20.0,
25.0, 50.0, 100.0 kHz, as in the CPS. Index 10–13: 10, 50, 100, 500 Hz,
offered only by the radio's own *Step* menu (HW: one dump per step; only
`0x8013` changed). CHIRP offers all fourteen.

> **The CPS shows index 10–13 wrongly.** It knows only index 0–9 and shows
> another step for 10–13: a radio set to 100 Hz (index 12) is shown as
> *6.25KHz* (HW). Writing the radio with the CPS then replaces the step
> that was set. Use CHIRP or the radio menu for these steps.

## Function settings (`0x9000`)

One setting per byte, in the low nibble unless noted; the high nibble is
kept. Labels as in the driver's memory format; CHIRP's *Function Settings*
shows only some of them (see the [functional design](functional-design.md), *A3.4*).

| Address | Setting | Address | Setting |
|---|---|---|---|
| `0x9000` | Squelch Level | `0x901C` | Power-on Message |
| `0x9001` | Battery Save | `0x901D` | Bluetooth Enable |
| `0x9002` | VOX Gain | `0x901E` | Tone-burst |
| `0x9003` | Auto Backlight | `0x9020` | VOX Delay |
| `0x9004` | TDR | `0x9021` | Menu Auto Quit |
| `0x9005` | Time-out Timer | `0x9024` | Power On Delay (0–14 = 0.2–3.0 s) |
| `0x9006` | Key Beep | `0x9025` | Weather Channel |
| `0x9007` | Voice Prompt | `0x9026` | Channel Divide |
| `0x9008` | Menu Language | `0x9027` | Sub-audio Scan Save |
| `0x9009` | DTMF Mode | `0x9028` | VOX Enable |
| `0x900A` | Scan Mode | `0x9029–0x902C` | PF1/PF2 short and long |
| `0x900B` | PTT ID | `0x902D–0x902F` | Work Area A, B, C |
| `0x900C` | Send ID Delay | `0x9039` | A/B U/V Transfer |
| `0x900D–0x900F` | Display Mode A, B, C | `0x903A` | Sound Transfer |
| `0x9010` | Auto Key Lock | `0x903B–0x9044` | Keys 0–9 long press (bits 4–0) |
| `0x9011` | Alarm Mode | `0x9045` | Radio RX Interruption |
| `0x9012` | Alarm Sound | `0x9046` | Breathing Light |
| `0x9014` | Tail Noise Clear | `0x9047` | NOAA Alarm |
| `0x9015` | Repeater Noise Clear | `0x9048` | Radio Backlight |
| `0x9016` | Repeater Noise Detect | `0x9049–0x904A` | VFO Scan Low, 16-bit little-endian, MHz |
| `0x9017` | Roger Beep | `0x904B–0x904C` | VFO Scan High, 16-bit little-endian, MHz |
| `0x9018` | Current Work Mode | | |
| `0x9019` | FM Radio | | |
| `0x901A` | Work Mode A, B, C (bits 1–0, 3–2, 5–4) | | |
| `0x901B` | Keypad Lock | | |

**Channel Divide (`0x9026`).** `0` = *Zone CH Mode*, `1` = *All CH Mode*
(CPS labels; HW: dumps after the CPS wrote each mode differed only in this
byte). It changes only how the radio presents the channels: Zone CH Mode
as 10 zones × 99, All CH Mode as one list 1–990 in which the zones follow
each other and empty channels stay empty. The channel memory is the same
in both modes.

The settings `0x9024` and `0x9045–0x904C` were added in CPS V1.3.x; their
offsets come from the CPS analysis by KM6ZJE (ext) and are not yet measured
on a radio.

## DTMF (`0xA000`)

| Address | Size | Field | Stored values (CPS label) | Status |
|---|---|---|---|---|
| `0xA000` | 5 | Current ID | symbol indexes, `0xFF` ends | HW |
| `0xA005` | 1 | unknown | | |
| `0xA006` | 1 | PTT ID Mode | low nibble: 0 Off, 1 BOT, 2 EOT, 3 Both | HW (Off) |
| `0xA007` | 1 | DTMF Speed (On Time) | 0–4 = 50, 100, 200, 300, 500 ms | HW |
| `0xA008` | 1 | DTMF Speed (Off Time) | as On Time | HW |
| `0xA020` | 22 × 16 | Code Group 1–22 | per group: 6 symbol indexes (`0xFF` ends), 10 unused bytes | HW (groups 1, 2) |

Symbol index 0–15 = `0123456789ABCD*#`. The memory has room for 22 code
groups; the CPS and CHIRP show 15.

## FM/AM/SSB (`0xB000` and `0xD000`)

The same layout as on the RT-920; only the names moved from `0xC000`
(RT-920) to `0xD000`. Entry 0 of each table is the VFO (*Cur Freq* in the
CPS), entries 1–15 the channels. `0xFF`/`0xFFFF` means not set.

| Address | Size | Field | Stored values |
|---|---|---|---|
| `0xB000` | 16 × 2 | FM: VFO and channels 1–15 | little-endian, 10 kHz units (`0x2788` = 101.20 MHz) |
| `0xB020` | 1 | FM current channel | 0–14; the radio sets it itself (HW) |
| `0xB021` | 1 | Work Mode | 0 VFO Mode, 1 CH Mode |
| `0xB022` | 16 × 2 | AM: VFO and channels 1–15 | little-endian, 1 kHz units |
| `0xB042` | 1 | AM current channel | 0–14 |
| `0xB043` | 1 | Modulation Mode | 0 FM, 1 AM, 2 LSB, 3 USB, 4 CW |
| `0xB044` | 1 | AM Rx Gain | 0 AGC, 1 0dB, 2–36 −1dB to −35dB (CPS) |
| `0xB045` | 16 × 5 | SSB: VFO and channels 1–15 | per entry: frequency (2 bytes, 1 kHz units), bandwidth (1 byte), beat frequency (2 bytes, signed, Hz) |
| `0xB095` | 1 | SSB current channel | 0–14 |
| `0xB096` | 1 | SSB Step Freq | 0 1K, 1 5K, 2 10K, 3 100K, 4 500K, 5 1000K (CPS) |
| `0xB097` | 1 | AM Step Freq | 0 1K, 1 5K, 2 10K, 3 100K (CPS) |
| `0xB098` | 1 | SSB Rx Gain | as AM Rx Gain |
| `0xB0A0` | 1 | unknown | the radio set it from `00` to `01` itself after an FM channel was added (HW) |
| `0xD010` | 15 × 16 | FM channel names | 12 characters + 4 unused bytes |
| `0xD110` | 15 × 16 | AM channel names | as FM |
| `0xD210` | 15 × 16 | SSB channel names | as FM |

SSB channels have no modulation of their own: the radio uses *Modulation
Mode* for all of them, as on the RT-920.

## Zone names (16 bytes, at `0xC000 + 16 × (zone − 1)`)

ASCII, padded with `0xFF` (or `0x00`); the CPS (*Cur Zone Name*) allows 12
characters (HW: a 12-character name was written with the CPS and read
back). `0xC800`, the address on the RT-920, is not used on the RT-950 Pro.

## APRS block (APRS space `0x0000–0x007F`)

Read with `0x54`, written with `0x58` (HW; first reported by NeonPlug).
Writing with `0x55`, used by earlier drivers, gets no ACK (HW). In a CHIRP
image the block is stored at offset `0xD300`, after the main memory.

| Offset | Size | Field (CPS label) | Stored values | Status |
|---|---|---|---|---|
| `0x00` | 1 | APRS Enable | low nibble 0 OFF, 1 ON | HW |
| `0x01` | 1 | GPS Enable | low nibble 0 OFF, 1 ON | HW |
| `0x02–0x10` | 15 | unknown: units, time zone, position | | |
| `0x11` | 6 | Callsign | ASCII, `0xFF` padded | HW |
| `0x17` | 1 | SSID | low nibble 0–15 | HW |
| `0x18–0x1C` | 5 | unknown | | |
| `0x1D` | 1 | Priority | 0 Call, 1 APRS | HW (Call), CPS |
| `0x1E` | 1 | Data TX Delay | 0–8 = 100, 150, 200, 250, 300, 400, 500, 750, 1000 ms | HW (750 ms), CPS |
| `0x1F` | 1 | unknown | | |
| `0x20` | 1 | RX Prompt Tone | 0 OFF, 1 ON | HW |
| `0x21` | 1 | RX Auto Popup | 0 OFF, 1 ON | HW |
| `0x22–0x27` | 6 | unknown | | |
| `0x28` | 1 | Forward Channel | 0 CH A, 1 CH B, 2 CH A + CH B | HW (CH A), CPS |
| `0x29` | 1 | unknown | | |
| `0x2A` | 1 | Forward Wait | 0–9 sec | HW (0 and 8) |
| `0x2B–0x4E` | 36 | unknown | | |
| `0x4F` | 40 | Custom Message | ASCII, `0x00` padded by the CPS | HW |
| `0x77–0x7F` | 9 | unknown | | |

The CPS *APRS Info* screen shows 22 more fields than the table above. For
four of them KM6ZJE gives offsets from the CPS: `0x1C` working channel,
`0x1F` channel mute, `0x77` TX data reporting, `0x78` beacon pop-up time
(ext). They fit the bytes of the test radio but are not confirmed.
