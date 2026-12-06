# Technical design: the RT-950 Pro in CHIRP

Part B of the design: how the driver does what the
[functional design](functional-design.md) describes. Every class, method
and constant is listed on the generated [Driver API](../api/radtel_rt900.html)
page; the memory layout is in [memory-map.md](memory-map.md) and the clone
protocol in [protocol.md](protocol.md).

## B1. Constraints

- **Part of CHIRP.** The driver lives in CHIRP's
  `chirp/drivers/radtel_rt900.py` and follows CHIRP's rules: GPLv3, the
  style check `tox -e style` (cpep8, flake8, mypy; 79 characters per
  line), the driver tests `tox -e driver` with a test image, and no copy
  of an existing driver. The explanation lives in these documents; the
  code has short docstrings and `#` comments, as the rest of CHIRP.
- **Subclass of the RT-920.** The RT-950 Pro uses the clone protocol and
  most of the memory layout of the RT-920, so `RT950Pro` reuses CHIRP's
  `RT920` and only adds or overrides what differs.
- **Other radios unchanged.** Changes to the shared code of the RT-900
  family are hooks whose defaults keep the RT-900, RT-910, RT-920 and
  BJ7800 drivers as they were.
- **Firmware 0.29.** Layout and identification are those of firmware 0.29
  (10 zones × 99 channels), checked against the vendor CPS V1.3.3.

## B2. Architecture

### B2.1 Classes

| Class | Bases | Role |
|---|---|---|
| `RT950Pro` | `RT920` | The radio: clone session, memory format, channels, settings and the list of sub-devices |
| `RT950ProVhfUhf` | `RT950Pro` | Sub-device *Memories (VHF/UHF)*: all 990 channels, with banks in Zone CH Mode |
| `RT950ProZone` | `RT950Pro` | Sub-device for one zone: memories 1–99 mapped to channel `_zone × 99 + n` |
| `RT950ProFM` | `RT920FM`, `RT950Pro` | Sub-device *FM Broadcast*: the RT-920 FM list on the RT-950 Pro memory format |
| `RT950ProAM` | `RT920AM`, `RT950Pro` | Sub-device *AM Broadcast* |
| `RT950ProHF` | `RT920HF`, `RT950Pro` | Sub-device *HF* (SSB) |

`RT920` and `RT920FM/AM/HF` are CHIRP's RT-920 classes, `RT900BT` the base
of the whole RT-900 family. All sub-devices share the image of `RT950Pro`;
a change in one tab is a change in that image.

### B2.2 Hooks in RT900BT

| Hook | Default | RT-950 Pro |
|---|---|---|
| `_download_ranges` | `None`: read `0` to `_memsize` in one pass | read only the listed ranges |
| `_write_pause` | `0` | 50 ms after each block at `0x8000` and up |
| `_model_ident` | `None`: no `M` step | send `M`, expect `RT-950` |
| `_get_upload_ranges()` | `_ranges` | adds channels 961–990 only when changed |
| `_download_extra()` | nothing | reads the APRS block (`T`) |
| `_upload_extra()` | nothing | writes the APRS block (`X`) when changed |

The module functions `_enter_programming_mode`, `_read_block`,
`_write_block`, `do_download` and `do_upload` call these hooks.

### B2.3 Zone tabs

`get_features()` sets `has_dynamic_subdevices`, and the setting Channel
Divide is marked volatile (`set_volatile(True)`), as in CHIRP's Kenwood
TK-x180 driver: when it changes, CHIRP asks for the sub-devices again.
`get_sub_devices()` returns, in Zone CH Mode only, one new subclass of
`RT950ProZone` per zone, made with `type()`, with `_zone` (0–9) and
`VARIANT` (*Zone n name*) set. `RT950ProZone` overrides `get_memory`,
`set_memory` and `get_raw_memory` to translate memory *n* to radio channel
`_zone × 99 + n`, and reports memory bounds 1–99 without banks, settings or
sub-devices. Banks (`has_bank`) are also offered in Zone CH Mode only.

## B3. Download and upload

### B3.1 Image

The image is the radio's main address space at the radio addresses, with
the APRS block (its own address space) after it at offset `0xD300`; its
size is `0xD380`. Ranges that are not read stay `0xFF`. An image saved
before APRS support (size `0xD300`) is extended with an empty APRS block
in `process_mmap()`; that block is not uploaded and the APRS settings are
not shown.

`process_mmap()` also keeps a copy of channels 961–990 and of the APRS
block as read, to detect changes at upload.

### B3.2 Read and write ranges

| Range | Content | Read | Written |
|---|---|---|---|
| `0x0000–0x77FF` | channels 1–960 | yes | yes |
| `0x7800–0x7BFF` | channels 961–990 (and 0x40 unused bytes) | yes | only when changed |
| `0x7C00–0x7FFF` | unused | yes | never |
| `0x8000–0x80FF` | VFO A/B/C and the radio's own state | yes | yes, whole range |
| `0x9000–0x907F` | function settings | yes | yes |
| `0x9080–0x90FF` | unknown | yes | never |
| `0xA000–0xA1FF` | DTMF | yes | yes |
| `0xB000–0xB1FF` | FM/AM/SSB channels and settings | yes | yes |
| `0xC000–0xC0FF` | zone names | yes | yes |
| `0xD000–0xD2FF` | FM/AM/SSB names | yes | yes |
| APRS `0x00–0x7F` | APRS block | yes (`T`) | only when changed (`X`) |

The write order, the timeouts and the pauses are in
[protocol.md](protocol.md) (*Timing in CHIRP*, *Write order in CHIRP*).

### B3.3 Identification

`_enter_programming_mode()` checks the first 8 bytes of the `F` answer
against `_fingerprint`, sends `M` and checks the answer against
`_model_ident`, sets up the XOR key and then checks bytes 8–15 of the `F`
answer against `_fingerprint2`. Any mismatch stops the session before a
block is read or written.

## B4. Channels and settings

### B4.1 Channels

`RT950Pro` uses the channel code of `RT920`, with a memory format of its
own (`RT950PRO_MEM_FORMAT`). On top of it:

- `get_memory()` shows narrow AM as AM (the radio has no narrow AM);
- `set_memory()` sets the AM bit for the airband and clears it for
  18–64 MHz;
- `validate_memory()` warns when the chosen mode does not fit those bands;
- `get_features()` declares no tuning steps (`has_nostep_tuning`): the
  radio stores frequencies in 10 Hz units.

### B4.2 Settings

The settings are built per group (`_function_settings`, `_vfo_settings`,
`_dtmf_settings`, `_modulation_settings`, `_aprs_settings`). Two helpers
make the individual settings:

- `_map_setting()` returns a CHIRP `MemSetting` for a list stored as its
  index. A stored value outside the list is added as *Unknown (n)*, so it
  is shown and written back unchanged.
- `_int_setting()` returns a setting for an integer, shown clamped to its
  range and written only when changed.

CHIRP applies every setting when settings are stored. Integer, frequency,
tone, DTMF code and APRS text settings therefore have callbacks that write
only when `changed()`; list settings write back the value they were read
with, so their bytes stay the same. Channel Divide is volatile (B2.3).

The APRS group is offered only when the image holds an APRS block that is
not all `0xFF`.

## B5. Testing

| Level | What | Where |
|---|---|---|
| CHIRP style | `tox -e style` | fork |
| CHIRP driver tests | `tox -e driver -- -k RT-950` against `tests/images/Radtel_RT-950_Pro.img` (invented channels); every zone tab is tested as its own sub-device | fork |
| Radio tests | raw dumps before and after each change, compared byte by byte; restore with 0 differences | [status.md](status.md), tests A–E |
| Tools | read-only protocol and comparison tools, tested with a simulated radio | this repository, `tests/` |

Result of CHIRP's checks on 6 December 2026: style passed; driver tests
644 in total, 486 passed, 130 skipped, 14 xfailed, 14 xpassed, 0 failed.

A radio test runs as follows: `tools/raw_dump.py` before; download in
CHIRP and compare the image with the dump (`tools/compare_dumps.py img`);
make the change and upload; `tools/raw_dump.py` again and compare the two
dumps (`tools/compare_dumps.py raw`): only the bytes of the change may
differ; then restore the first image and check that 0 bytes differ.

## B6. Known issues and observations

- The vendor CPS shows the VFO steps 10, 50, 100 and 500 Hz as other
  steps and overwrites them when it writes the radio
  ([memory-map.md](memory-map.md), *Step Freq*).
- `0xB0A0` is set by the radio itself after an FM channel is added;
  meaning unknown.
- `0x9080–0x90FF` changes without CHIRP writing it; meaning unknown, never
  written.
- Whether the `F` answer differs between firmware versions is not known
  ([status.md](status.md), *Open*).
