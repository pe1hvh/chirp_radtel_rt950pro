# Radtel RT-950 Pro: documentation and measurement tools

Documentation of the Radtel RT-950 Pro's memory and clone protocol, and the
read-only tools used to measure them, for the RT-950 Pro driver in
[CHIRP](https://chirpmyradio.com).

The driver itself is part of CHIRP's `radtel_rt900.py` (class `RT950Pro`,
a subclass of the RT-920 driver). It is developed in the fork
[pe1hvh/chirp](https://github.com/pe1hvh/chirp), branch
`radtel-rt950pro-zonetabs`, and is not yet merged into CHIRP. See
[docs/functional-design.md](docs/functional-design.md).

> This repository held a standalone driver, `radtel_rt950pro.py`, up to
> version 0.2.0. It is no longer maintained; the CHIRP driver replaces it.

Tested on: Radtel RT-950 Pro, firmware **0.29** (10 zones × 99 channels),
cross-checked against the vendor CPS **RT-950PRO_CPS V1.3.3**.

## Documents

The documents are also published as a website:
**<https://pe1hvh.github.io/chirp_radtel_rt950pro>** (branch `develop` under
`/develop/`).

| Document | Content |
|---|---|
| [docs/functional-design.md](docs/functional-design.md) | functional design: what the driver does — tabs, zones and Channel Divide, settings, safety rules, use before it is in CHIRP |
| [docs/technical-design.md](docs/technical-design.md) | technical design: classes and hooks, zone tabs, read and write ranges, identification, settings, testing |
| [docs/memory-map.md](docs/memory-map.md) | memory map: channels, VFO, settings, DTMF, FM/AM/SSB, zone names, APRS |
| [docs/protocol.md](docs/protocol.md) | clone protocol: handshake, XOR key, blocks, timing and write order |
| [docs/status.md](docs/status.md) | tests on the radio, sources, risks and open points |
| [CHANGELOG.md](CHANGELOG.md) | changes per version |

The site also has API pages, generated from the source: the RT-950 Pro
classes in CHIRP's `radtel_rt900.py` (inheritance, methods, constants) and
every tool below.

## Tools

All tools only read: `tools/rt950link.py` has no write command. They need
Python 3.10 or newer; the tools that talk to the radio also need pyserial,
for example from CHIRP's own Python
(`~/.local/share/pipx/venvs/chirp/bin/python`). Close CHIRP and the CPS
first, so the serial port is free.

| Tool | Purpose |
|---|---|
| `tools/rt950link.py` | read-only clone protocol (handshake, block reads, XOR), used by the tools below |
| `tools/raw_dump.py` | reads the whole radio and saves it unchanged (35456 bytes): the reference for every test |
| `tools/compare_dumps.py` | `img`: a raw dump against a CHIRP image, segment by segment; `raw`: two raw dumps, every differing byte by radio address |
| `tools/ident_dump.py` | shows every byte of the handshake answers and searches them for a firmware version |
| `tools/find_zone_names.py` | searches the memory CHIRP does not read for known text |
| `tools/check_docstrings.py` | reports every module, class and function without a docstring |
| `tools/chirp_list_left.py` | optional: moves CHIRP's list of memory tabs to the left (changes the CHIRP installation) |

### Finding where a setting is stored

```
python tools/raw_dump.py /dev/ttyUSB0 before.bin
# change one setting with the CPS and write it to the radio
python tools/raw_dump.py /dev/ttyUSB0 after.bin
python3 tools/compare_dumps.py raw before.bin after.bin
```

### Checking what CHIRP reads and writes

```
python tools/raw_dump.py /dev/ttyUSB0 radio.bin
# in CHIRP: download from the radio and save as chirp.img
python3 tools/compare_dumps.py img radio.bin chirp.img
```

After an upload from CHIRP, a new raw dump compared with the one before
(`compare_dumps.py raw`) shows exactly which bytes CHIRP changed.

Raw dumps and CHIRP images hold your own channels; `.gitignore` keeps
`*.img`, `*.dat` and `rt950pro-raw-*.bin` out of git.

## Tests

The tests use a simulated radio with invented data; no radio is needed.

```
python3 -m pytest tests
```

GitHub Actions (`.github/workflows/checks.yml`) runs the docstring checks
(`tools/check_docstrings.py`, pydocstyle, pydoclint), pylint and the tests
on every push.

`.github/workflows/docs.yml` builds the website with `docs/build.py` from
`README.md`, `docs/*.md` and `CHANGELOG.md` on every push to `main` or
`develop`, and publishes it on GitHub Pages. The build stops on a link to a
missing document. To build it locally:

```
pip install markdown
python3 docs/build.py        # HTML in ./site
``` CHIRP's own tests of the driver run in the fork
([docs/technical-design.md](docs/technical-design.md), *B5. Testing*).

## Credits

- **Nathan G. Barguss, 2E0NBS**: the original experimental driver,
  [NathanBarguss/Chirp_Radtel-RT-950-Pro](https://github.com/NathanBarguss/Chirp_Radtel-RT-950-Pro)
  (MIT), where the standalone driver started.
- **[NeonPlug](https://github.com/infamy/NeonPlug)**: APRS write command
  `0x58`, ACK timing, and the warning about `0x7800–0x7FFF` (facts only).
- **KM6ZJE**: offsets of the CPS V1.3.x settings from the CPS.
- **CHIRP's RT-900 family driver**: the base of the CHIRP driver.
- Discussion: [CHIRP issue #12180](https://chirpmyradio.com/issues/12180).

## License

GNU General Public License version 3 or later, the licence of CHIRP; see
[LICENSE](LICENSE). Copyright © 2026 PE1HVH.

73' de PE1HVH
