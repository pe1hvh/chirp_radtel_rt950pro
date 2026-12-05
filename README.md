# CHIRP driver for the Radtel RT-950 Pro

A [CHIRP](https://chirpmyradio.com) driver for the Radtel RT-950 Pro with full
support for the radio's **10 zones × 99 channels**, including zone names.

**Documentation:** <https://pe1hvh.github.io/chirp_radtel_rt950pro>

> **Experimental.** A driver bug can mis-program your radio. Always keep a
> backup (CPS `.dat` and a CHIRP `.img`) before writing to the radio.

## Status

| Function | Read | Write |
|---|---|---|
| 990 channels (10 zones × 99) | ✅ | ✅ |
| Zone names | ✅ | ✅ |
| Tones: CTCSS, DCS normal and inverted, CHIRP `Cross` | ✅ | ✅ |
| VFO, function, DTMF, modulation settings | ✅ | ✅ |
| APRS settings | ✅ | ✅ |

Tested on hardware: Radtel RT-950 Pro, firmware **0.29** (10 × 99 zones),
cross-checked against the vendor CPS **RT-950PRO_CPS v1.3.3**.
Zones were introduced in firmware 0.24; older 960-channel firmware is not
supported for writing channels 961–990.

APRS writes use command `0x58` (confirmed on hardware, first reported by
NeonPlug); `0x55`, used by earlier drivers, gets no acknowledgement. The APRS
block is only written when you change an APRS setting.

## What it looks like in CHIRP

What CHIRP shows follows the radio setting **Channel Divide** (in CHIRP
under **Settings → Function Settings**; in the vendor CPS above the channel
list), with the same two choices as the CPS:

- **Zone CH Mode**: each zone is its own memory tab, named after the zone,
  with channels 1–99: `Memories (1 VHF-LOCAL)`, `Memories (2 UHF-LOCAL)`, …
- **All CH Mode**: one memory list with channels 1–990. The zones follow
  each other (channel 100 is zone 2, channel 1) and empty channels stay
  empty; nothing is moved up.

The channels in the radio are the same in both modes; only the view
differs. When you change Channel Divide, CHIRP says the settings must be
refreshed and rebuilds the view at once from the open image; you do not
need to save or reopen the file. Zone names are edited under
**Settings → Zone Names** (max. 12 characters) in both modes.

CHIRP places this list of tabs on the right. `tools/chirp_list_left.py` can
move it to the left, but it modifies your CHIRP installation (see the script).

## ⚠ Before you write: firmware and backup

- This driver supports firmware with **990 channels (10 zones × 99)**, introduced
  with vendor CPS v1.2.1 (2025-11-29). Older firmware used 960 channels
  (15 zones × 64). Check *Menu → About* and update the radio first.
- On 960-channel firmware the channel memory ends at 0x77FF. NeonPlug reported
  calibration-like data at 0x7800–0x7FFF on one radio. Writing 990 channels
  would overwrite 0x7800–0x7BBF. This has not been verified independently.
- **Always download from the radio first and save the .img as a backup**
  before uploading anything. Keep that file: it is the only way to restore
  the radio if something goes wrong.

## Installation

Developer mode is not needed for either option.

### Option 1 — Load from the CHIRP issue (any platform)

The driver is attached to
[CHIRP issue #12180](https://chirpmyradio.com/issues/12180).

1. In CHIRP: **Help → Load module from issue…**
2. Enter issue number **12180**.
3. Pick the newest `radtel_rt950pro.py` from the list.
4. CHIRP warns that the author is not a recognised CHIRP developer; choose
   **Yes** to load it anyway.

The module is only loaded for the current CHIRP session: repeat this each time
you start CHIRP. CHIRP only offers this while the issue is open.

### Option 2 — Copy into CHIRP's driver directory (Linux/macOS, pipx)

CHIRP loads every driver file in its `drivers` directory at start-up, so after
copying the RT-950 Pro simply appears in the radio list:

```
cp radtel_rt950pro.py ~/.local/share/pipx/venvs/chirp/lib/python3.*/site-packages/chirp/drivers/
```

> **After a CHIRP update the driver may be gone.** The file is not part of
> CHIRP's package: a reinstall, or an update that moves CHIRP to a new Python
> version, removes it. Check after every update and copy it again if needed.
> Remove the file once CHIRP ships its own RT-950 Pro driver.

This does not work with the Windows installer build of CHIRP, which does not
scan the driver directory; use option 1 there.

### Then

*Radio → Download from radio*, vendor **Radtel**, model **RT-950 Pro**.

## Safety measures in the driver

- Only data that was read from the radio is written back. Images made with
  older versions of this driver never write zone names.
- `0x7800–0x7BFF` (channels 961–990) is only written when one of those
  channels changed; nothing past `0x7BFF` is ever written. Another project
  reports calibration-like data in this area on some units.
- `0x9080–0x90FF`, whose meaning is unknown, is never written.
- The APRS block is only written when an APRS setting changed.
- A failed write names the command and address, e.g.
  `No ACK for write cmd 0x57 address 0xC000`.

## Documentation

The technical documentation of the driver is published at
**<https://pe1hvh.github.io/chirp_radtel_rt950pro>** as one page with two
parts:

- **Documents**: the functional and technical design (`docs/fto.md`) and the
  description of how CHIRP and the driver interact (`docs/chirp-interface.md`),
  with their diagrams. Names in code font link to the API reference.
- **API reference**: every class, function, method, field and constant,
  public and private, with their parameters and return values, including the
  byte layouts of the channel record, VFO entry, modulation block and clone
  protocol.

The menu lists the documents and their chapters first, then the program
structure: the six driver layers (channel
records → settings sections → settings API → image → transport → CHIRP
integration), their sections, and per class the constructor, fields,
properties and methods. Public objects have an open lock, private ones a
closed lock (yellow: methods and functions; orange: classes, properties,
fields and constants). "Hide private" shows only the public API.

The page is generated by `docs/build.py` from the Markdown documents in
`docs/` and the Google-style docstrings in `radtel_rt950pro.py` (pdoc plus the
layer grouping), and rebuilt by GitHub Actions (`.github/workflows/docs.yml`)
on every push to `main` or `develop`; `develop` is published under
`/develop/`. The workflow first checks that every class, function, method,
parameter, return value and yield is documented (pydocstyle, pylint and
pydoclint) and stops if not; the build stops on a broken link between the
documents. To build it locally:

```
pip install "pdoc>=16,<17"
python docs/build.py        # HTML in ./site
```

## Repository layout

| Path | Content |
|---|---|
| `radtel_rt950pro.py` | the driver (single file, as CHIRP expects) |
| `docs/memory-map.md` | confirmed memory map |
| `docs/protocol.md` | clone protocol and timing |
| `docs/status.md` | development status, sources, risks and known bugs |
| `docs/chirp-interface.md` | how CHIRP and the driver interact, with sequence diagrams |
| `docs/fto.md` | functional and technical design of the driver |
| `docs/diagrams/` | SVG diagrams used by the two documents above |
| `docs/build.py` | builds the documentation, grouped by driver layer |
| `docs/templates/` | pdoc template: menu, locks, layer headings |
| `.github/workflows/docs.yml` | builds and publishes the API documentation |
| `tools/find_zone_names.py` | read-only scan of the radio for known text |
| `tools/raw_dump.py` | read-only dump of the radio's clone image, XOR-decoded but not re-encoded |
| `tools/ident_dump.py` | read-only: shows every byte of the radio's handshake answers and searches them for the firmware version |
| `tools/check_docstrings.py` | reports every module, class and function without a docstring, nested ones included |
| `tools/make_sample_image.py` | sample `.img` with two invented zones |
| `tools/make_chirp_pr.py` | puts the driver (with a GPLv3 header) and a neutral test image into a CHIRP checkout, for a pull request |
| `tools/chirp_list_left.py` | optional CHIRP patch: zone list on the left |
| `tools/seqsvg.py` | renders sequence diagrams as SVG (used by `make_diagrams.py`) |
| `tools/make_diagrams.py` | generates the sequence diagrams in `docs/diagrams` |
| `tools/make_fto_diagrams.py` | generates the structure diagrams in `docs/diagrams` |
| `tests/` | tests against the CHIRP source tree |

## Tests

```
git clone https://github.com/kk7ds/chirp ~/src/chirp
CHIRP_SRC=~/src/chirp python3 -m pytest tests
```

The tests use a neutral, invented two-zone channel set (`tests/sample.py`).

The driver also passes CHIRP's own checks. To run them, put it into a CHIRP
checkout and run CHIRP's test environments there:

```
python3 tools/make_chirp_pr.py ~/src/chirp
cd ~/src/chirp
tox -e style
tox -e unit
tox -e driver -- -k RT-950
```

## Origin and credits

- **Nathan G. Barguss, 2E0NBS** — original driver,
  [NathanBarguss/Chirp_Radtel-RT-950-Pro](https://github.com/NathanBarguss/Chirp_Radtel-RT-950-Pro)
  (MIT); this repository starts from upstream commit `254d2cd`.
- **[NeonPlug](https://github.com/infamy/NeonPlug)** (MIT) — APRS write
  command `0x58`, ACK timing, and the warning about `0x7800–0x7FFF`
  (facts only, no code).
- **CHIRP's RT-920 driver** — the idea of fixed 10 × 99 zones; no code taken.
- Discussion: [CHIRP issue #12180](https://chirpmyradio.com/issues/12180).

## License

MIT — see [LICENSE](LICENSE). Copyright © 2025 Nathan G. Barguss (2E0NBS),
© 2026 PE1HVH.

73 de PE1HVH
