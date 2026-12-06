# Changelog

## 0.3.1 — 2026-12-06

### Changed
- Site menu: every group (Functional, Technical, Driver API, Tools,
  History) folds open and closed; the group of the current page is open.
  Every page folds open to its contents: the chapters of a document
  (two heading levels) and the layers with their classes and functions of
  an API page. *Expand all* / *Collapse all* above the menu.

## 0.3.0 — 2026-12-06

This repository now holds documentation and measurement tools only. The
standalone driver `radtel_rt950pro.py` is replaced by the RT-950 Pro driver
in CHIRP's `radtel_rt900.py` (class `RT950Pro`, a subclass of the RT-920
driver), developed in the fork pe1hvh/chirp, branch
`radtel-rt950pro-zonetabs`. Versions 0.1.0–0.2.0 below describe the
standalone driver.

### Added
- `docs/functional-design.md` (part A: purpose, users, functions — tabs,
  zones and Channel Divide, settings, band rules —, safety rules, use
  before the merge, out of scope) and `docs/technical-design.md` (part B:
  constraints, classes and hooks in `RT900BT`, zone tabs, read and write
  ranges, identification, channels and settings, testing, known issues),
  as the functional and technical design of the standalone driver was.
- `tools/rt950link.py`: read-only implementation of the clone protocol
  (handshake, block reads, XOR), without CHIRP; it has no write command.
- `tools/compare_dumps.py`: compares a raw dump with a CHIRP image, or two
  raw dumps byte by byte by radio address.
- `.github/workflows/checks.yml`: docstring checks, pylint and the tests on
  every push.
- `docs/build.py` and `.github/workflows/docs.yml`: the website on GitHub
  Pages is now built from the Markdown documents (`README.md` as start
  page, `docs/*.md`, `CHANGELOG.md`), with one menu; the build stops on a
  broken link. The old address `radtel_rt950pro.html` forwards to the start
  page.
- API pages on the site, generated from the source by `docs/apidoc.py`
  (no import, so CHIRP is not needed): the RT-950 Pro classes in CHIRP's
  `radtel_rt900.py` (taken from the fork by the docs workflow) with the
  inheritance, what each method overrides, the inherited members, the
  constants with their comments and the hooks in `RT900BT`; and one page
  per tool. Contents menu per page with locks for public and private,
  counts, Expand all / Collapse all / Hide private.
- Site menu in groups: *Functional* (functional design, status),
  *Technical* (technical design, memory map, protocol), *Driver API* and
  *Tools* (each tool with a short description); each layer of the driver
  API page links to its chapter in the technical design.
- Tests for all tools with a simulated radio (`tests/conftest.py`).

### Changed
- `tools/raw_dump.py`, `tools/ident_dump.py` and `tools/find_zone_names.py`
  use `tools/rt950link.py` instead of the standalone driver. The raw dump
  layout is unchanged (35456 bytes), so older dumps can still be compared.
- `docs/memory-map.md`: complete map as used by the CHIRP driver: channel
  record bits, VFO area `0x8000–0x80FF` and the radio's own state at
  `0x8080`, all function settings, DTMF (speeds, code groups), FM/AM/SSB at
  `0xB000` and names at `0xD000`, APRS fields with the CPS lists, and the
  CPS display of the steps 10/50/100/500 Hz.
- `docs/protocol.md`: the `M` step is required before the `SEND` frame;
  key selection, CHIRP's fixed key, fingerprint check, timing and write
  order of CHIRP.
- `docs/status.md`: tests A–E of the CHIRP driver on the radio, sources,
  risks and open points.
- `README.md` rewritten for the documentation repository.
- Licence: GNU GPL version 3 or later, as CHIRP (`LICENSE` is CHIRP's
  `COPYING`); was MIT. The MIT-licensed code of the original driver is no
  longer in the repository.

### Removed
- The standalone driver `radtel_rt950pro.py` and its tests.
- `docs/chirp-interface.md`, `docs/fto.md`, `docs/diagrams/` and the
  generated API documentation of the standalone driver (pdoc,
  `docs/templates/`).
- `docs/rt950pro-chirp-geheugenkaart.md` (an older Dutch copy of
  `docs/status.md`).
- `tools/make_chirp_pr.py`, `tools/make_sample_image.py`,
  `tools/make_diagrams.py`, `tools/make_fto_diagrams.py`,
  `tools/seqsvg.py`: only used for the standalone driver.

## 0.2.0 — 2026-12-05

Ready for submission to CHIRP: the driver passes CHIRP's style check
(flake8, 79 characters), mypy, `tools/check_commit.sh` and CHIRP's own
driver tests (`tests/test_drivers.py`). The code was reformatted; its
behaviour changes only in the first four points under Changed.

### Added
- `tools/make_chirp_pr.py`: copies the driver into a CHIRP checkout with a
  GPLv3 header (CHIRP accepts no other licence text) and writes the
  neutral sample set as `tests/images/Radtel_RT-950_Pro.img`. The code is
  copied unchanged.
- `tests/test_chirp_requirements.py`: tests for the changes CHIRP's checks
  require.

### Changed
- `validate_memory` warns where `set_memory` changes the mode because of
  the band rules: AM at 18-64 MHz is stored as FM, FM/NFM at 118-137 MHz
  (airband) as AM. The band rules themselves are unchanged; CHIRP now
  shows the change instead of the driver making it silently.
- Channel names keep leading spaces; only trailing spaces are removed
  (CHIRP's driver tests compare names as `filter_name(name).rstrip()`).
- The cross mode `Tone->` is no longer offered: it is the same as tone
  mode `Tone` and was read back as `Tone`.
- `RT950ProZoneRadio` derives from the registered `RT950ProDriver` (was
  `RT950ProRadio`), so CHIRP can find the registered parent of the zone
  sub-devices.
- Line length 79 characters (was 100), as CHIRP requires; type
  annotations adjusted for CHIRP's mypy check.

## 0.1.9 — 2026-12-04

Seven settings added in vendor CPS v1.3.x, under Function Settings in CHIRP,
and the VFO steps 10, 50, 100 and 500 Hz.

### Added
- *Power On Delay* (byte `0x9024`, 0.2–3.0 s in steps of 0.2 s),
  *Radio RX Interruption* (`0x9045`), *Breathing Light* (`0x9046`),
  *NOAA Alarm* (`0x9047`), *Radio Backlight* (`0x9048`) and the VFO scan
  range *VFO Scan Low* / *VFO Scan High* (`0x9049–0x904C`, 16-bit
  little-endian, whole MHz, 18–999). Offsets and encodings from the vendor
  CPS v1.3.3 as analysed by KM6ZJE (pull request kk7ds/chirp#1776).
  Like all settings, they are only written when edited; an unset value
  (`0xFF`) is kept.
- VFO *Step Freq* choices 10Hz, 50Hz, 100Hz and 500Hz (index 10-13).
  The radio's *Step* menu offers them, the vendor CPS v1.3.3 does not.
  Measured on a radio (firmware 0.29): raw dumps after setting VFO-A to
  each step differ from a 2.5KHz dump only in byte `0x8013`, which holds
  10, 11, 12 and 13. With the 10 Hz step the VFO frequency is stored to
  10 Hz (145.50001 MHz), which the driver already handled. Tested on the
  radio with the driver: read back correctly, and a step set in CHIRP and
  uploaded is taken over by the radio.
- `tests/test_function_settings_cps133.py`, `tests/test_vfo_steps.py`.

### Changed
- An integer setting whose stored value lies outside its range is shown
  as the nearest limit; CHIRP used to log an error and show the field
  empty. The stored value is kept unless the setting is edited.

### Known issues
- The offsets of the seven function settings are not yet measured on a
  radio.

## 0.1.8 — 2026-11-15

Bug fix: channels whose frequency fits none of CHIRP's tuning steps can be
pasted, edited and imported again (issue 12180).

### Fixed
- CHIRP refused a channel frequency that none of the steps 2.5, 5, 6.25,
  8.33, 10, 12.5 and 25 kHz reaches, e.g. UK CB channel 1 at 27.60125 MHz
  (10 kHz raster with a 1.25 kHz offset), with "Unable to find a supported
  tuning step". A paste of such a table left gaps. Reading these channels
  from the radio was not affected. The radio stores frequencies in 10 Hz
  units and has no per-channel tuning step, so `get_features()` now sets
  `has_nostep_tuning` and no longer sets `valid_tuning_steps`.

### Added
- `RT950ProRadio.validate_memory()`: adds an error for an RX or TX
  frequency that is not a multiple of 10 Hz, so CHIRP reports it in the
  editor instead of `set_memory()` failing on it.
- `tests/test_tuning_step.py`.

### Not changed
- The VFO setting *Step Freq* still offers 2.5–100 kHz (index 0–9). A
  report mentions extra steps of 10, 50, 100 and 500 Hz on the radio; their
  stored index is not measured yet. An unknown index is shown as
  `Unknown (n)` and kept unless the setting is edited.

## 0.1.7 — 2026-10-24

The vendor setting *Channel Divide* (Zone CH Mode / All CH Mode) in CHIRP,
with the memory view following it.

### Added
- *Channel Divide* under Function Settings, with the CPS labels and order:
  Zone CH Mode, All CH Mode. Measured on a real radio (firmware 0.29,
  CPS V1.3.3): byte `0x9026` is `0` for Zone CH Mode and `1` for All CH
  Mode; switching the mode in the CPS changed no other byte. A value that
  is not set (`0xFF`) is kept unless the setting is edited.
- The memory view follows the setting. Zone CH Mode: ten zone tabs of 99
  channels, as before. All CH Mode: one list of channels 1–990, the zones
  one after the other; empty channels stay empty and are not moved up.
  `0xFF` or an unknown value shows the zones.
- Changing Channel Divide in CHIRP rebuilds the view at once (CHIRP's
  volatile settings and `has_dynamic_subdevices`); saving and reopening is
  not needed. CHIRP versions without `has_dynamic_subdevices` show the new
  view after the image is reopened.
- `CHANNEL_DIVIDE_ZONE` and `CHANNEL_DIVIDE_ALL` in the public API.
- `tests/test_channel_divide.py`.

### Changed
- `divide_channel` is a list setting with the values 0 and 1 instead of a
  boolean.
- `get_features()` sets `has_dynamic_subdevices`; `has_sub_devices` is
  `False` and `get_sub_devices()` returns no zones in All CH Mode.

## 0.1.6 — 2026-10-19

Clean-up release: split channels shown as split, a clear error without
CHIRP, a stricter docstring check and a handshake tool. No change to what
is written to the radio.

### Added
- `tools/ident_dump.py`: runs only the driver's handshake (handshake
  string, `F`, `M`, `SEND` key frame, `E`; no memory read or written) and
  prints every answer in hex and ASCII. With `--expect 0.29` it searches the
  answers for that firmware version in ASCII, BCD and binary form. The
  firmware version is not in the clone image read by `raw_dump.py`.
- `tests/test_ident_dump.py`: tests for the tool with a simulated radio.
- `docs/protocol.md`: measured handshake answers of a radio with firmware
  0.29. The `F` answer probably holds the band limits in BCD (136–174,
  400–520, 200–260 MHz; inference); the firmware version is in none of the
  answers.
- `tools/check_docstrings.py`: reports every module, class and function
  without a docstring, nested functions and the CHIRP stand-ins included
  (pydocstyle, pylint and pydoclint each miss some of them). Run in the
  GitHub Action and by `tests/test_check_docstrings.py`.
- `HAVE_CHIRP` and `VALID_BANDS` in the public API.
- `tests/test_cleanup.py`: tests for the split display and the run without
  CHIRP.

### Changed
- A channel whose RX and TX lie in different bands of `VALID_BANDS` (CHIRP's
  `chirp_common.is_split`) is shown as `split` with the TX frequency, e.g.
  RX 145.5 / TX 435.0 MHz. Before, it was shown as `+` with a large offset.
  Writing is unchanged; a split channel whose RX and TX lie in different
  bands now also reads back as split (within one band it reads back as `+`
  or `-`). The bands are the driver's, not the amateur bands: 136–174 and
  174–400 MHz are one band each, so RX 145 / TX 222 MHz is shown as split.
- Without CHIRP (documentation builds) `get_features`, `get_settings`,
  `get_memory` and `set_memory` raise a `RadioError` saying CHIRP is needed, instead of an
  `AttributeError`. All CHIRP stand-ins are documented; the pylint
  exception for their missing docstrings is gone.
- The GitHub Action checks the docstrings of `docs/build.py` and
  `tools/*.py` too, and runs `tools/check_docstrings.py`. Missing
  docstrings added in `tools/chirp_list_left.py`, `tools/find_zone_names.py`
  and `docs/build.py`.

### Fixed
- `tools/find_zone_names.py`: the usage text printed without arguments no
  longer shows a double backslash at the line continuation.

### Removed
- The unused `_ToneInfo` class (known issue 5) and the unreachable `split`
  branch of `_apply_offset` (replaced by the band check above).

## 0.1.5 — 2026-10-19

Bug fixes from tests on a real radio with the original CPS (V1.3.3,
firmware 0.29): values were set in the CPS, written to the radio and read
back raw, so every value below is the radio's own encoding. Also fixes the
known bugs listed in `docs/status.md`, except the unused `_ToneInfo`.
Uploads from CHIRP were checked the same way: only the edited bytes change.

### Added
- `tools/raw_dump.py`: reads the radio and saves the clone image as read
  (XOR-decoded, otherwise unchanged; read-only). Uses only the transport
  layer, so unlike a `.img` saved by CHIRP the bytes have not passed through
  the driver's encoders. Comparing both files from the same radio state shows
  which bytes the driver changes without an edit.
- `tests/test_radio_values.py`: regression tests for the values measured on
  the radio (neutral, invented frequencies).
- `tests/test_known_issues.py`: tests for the known issues fixed in this
  release.
- CHIRP `Cross` tone mode with all of CHIRP's cross modes. A channel with
  an RX tone only, a TX DCS only, two different CTCSS tones, two different
  DCS codes or mixed CTCSS/DCS is shown as `Cross` and written back unchanged. In the
  memory grid CHIRP asks for the cross mode after `Cross` is chosen; the
  memory's *Properties* dialog sets all tone fields at once.
- `docs/memory-map.md`: VFO record table, the global modulation parameters
  and a note on `0x9080–0x90FF`.

### Changed
- VFO settings now show the fields of the CPS *VFO Mode* screen, with its
  labels, choices and order: Rx Freq, Rx QT/DQT, Tx QT/DQT, Busy Lockout,
  Offset Dir, Signalling, Tx Power, Scramble, Bandwidth, Encryption,
  RxModulation, Freq Band, Step Freq, Offset Freq. The groups are named
  VFO-A to VFO-C. Rx and Tx QT/DQT are new in the settings.
- Learn FHSS and the offset direction "Split" are no longer shown for the
  VFOs (the CPS does not offer them); their stored values are kept.
- A stored VFO value the CPS does not offer is shown as `Unknown (<value>)`
  and is left unchanged when settings are applied. Exceptions: Tx Power
  above Low is read as Low, and an unknown DCS index (see Known issues).
- Freq Band is read-only (VHF/UHF), as in the CPS, and follows Rx Freq when
  that is edited: VHF below 300 MHz, UHF from 300 MHz (boundary measured
  with the CPS).
- Broadcast/Modulation settings use the CPS labels and lists: Work Mode
  (VFO Mode, CH Mode), Modulation Mode (FM, AM, LSB, USB, CW), AM and SSB
  Step Freq, AM and SSB Rx Gain (AGC, 0dB, −1dB to −35dB). A value that is
  not set is shown as `Not set` and kept. Current channels are 0-14.
- Settings apply runs only the callbacks of settings that were changed.
- Of the function segment only `0x9000–0x907F` is written; `0x9080–0x90FF`,
  whose meaning is unknown and which the radio changes, is left to the
  radio. An upload is one block shorter.
- Busy Lockout is an OFF/ON list instead of a checkbox, and Bandwidth lists
  Wide first, as in the CPS.

### Fixed
- VFO power was always read as High. Changing any other setting then wrote
  High back, so a Low or Middle VFO became High.
- VFO step: only 6 of the radio's 10 steps were known and from 8.33 kHz on
  the labels were wrong. Applying settings changed a VFO on 20, 25, 50 or
  100 kHz to 2.5 kHz. Now 2.5, 5.0, 6.25, 8.33, 10.0, 12.5, 20.0, 25.0, 50.0
  and 100.0 kHz (stored 0-9).
- VFO band was set to 0 on every settings apply; the radio stores 0 VHF and
  1 UHF.
- VFO Signalling showed the stored value (0-15); the CPS shows it plus one
  and the radio stores 0-14. Now 1-15 as in the CPS.
- VFO Scramble offered 0-9; the radio knows OFF and 1-8.
- Channel encryption 3 was reset to 0 when a channel was edited; the radio
  knows 0-3.
- Ranges of settings without a CHIRP field, as the CPS lists them: PF1
  Short/Long 0-7, PF2 Short/Long 0-6 (were 0-31), Timed Beacon Time 0-9
  (was 0-60), Radio Symbol 0-4 (was 0-99).
- Zone names of more than 10 characters failed to load in the settings
  ("must be between 0 and 10 chars") and the field was left out. The CPS and
  the radio use up to 12 characters; the driver now does too. A longer
  name written by other software (the slot holds 16 bytes) also loads and
  is kept unless it is edited.
- DCS polarity: the radio's inverted DCS (`I`) is shown as CHIRP's reverse
  polarity `R` and `R` is written as `I`. Before, an inverted DCS channel
  showed an invalid polarity and `R` could not be saved.
- RX-only tones and mixed CTCSS/DCS were lost when such a channel was
  edited (now CHIRP `Cross`, see Added).
- Applying settings turned values that were not set (`0xFF`) into defaults,
  for example after merely opening the settings and applying one edit.
- Unset modulation fields (`0xFF`) were written as `0x00` on every upload;
  the modulation and APRS encoders now write only edited fields, so unusual
  stored bytes are kept.
- An edited channel record lost the high nibbles of bytes 12 and 13.
- `set_memory` modified CHIRP's frozen memory object for a DTCS memory with
  TX code 0.
- A modulation channel name or APRS custom message in GB2312 could be cut
  inside a two-byte character.
- A negative DTMF code group index was accepted.

### Known issues
- A VFO tone with a DCS index the driver does not know is shown as OFF;
  choosing OFF then does not clear it.

## 0.1.4 — 2026-10-19

### Added
- `__version__` in `radtel_rt950pro.py` (and a `Version` line in the header
  comment), so a downloaded copy of the driver shows which version it is.
  It equals the latest entry in this changelog and the release tag
  `v<version>` on GitHub; 0.1.3 is the first tagged release (`v0.1.3`).
- The documentation page shows the version after the module name in its
  heading, e.g. `radtel_rt950pro (v0.1.4)`. `docs/build.py` passes the
  driver's `__version__` to the template; without it no version is shown.

### Changed
- Template `docs/templates/module.html.jinja2`: replaces pdoc's
  `module_name()` heading with one that adds the version.

## 0.1.3 — 2026-10-19

Documentation only. The driver's code is unchanged.

### Added
- `docs/chirp-interface.md`: how CHIRP and the driver interact — entry
  points, declared features, download, wire protocol, opening images,
  zones as sub-devices, memory and tone mapping, settings, saving and
  upload — with nine sequence diagrams (`docs/diagrams/seq-*.svg`).
  Verified against the CHIRP source (kk7ds/chirp `0a9be8e`).
- `docs/fto.md`: functional and technical design — functions, safety
  rules, layers, data model, per-layer design, write plan, error mapping,
  logging, tests — with layer, class and write-plan diagrams
  (`docs/diagrams/fto-*.svg`).
- Five observations from the interface analysis, documented in
  `docs/chirp-interface.md` §15 (not fixed): APRS/channel 961-990
  snapshots are not refreshed after an upload; memory comments are not
  found after a zone rename; read progress text past channel 990; repeated
  payload builds in `sync_out()`; the developer Browser tab shows stale
  bytes after an edit and its own edits are lost.

- The documentation page (`radtel_rt950pro.html`) now shows both documents
  above the API reference, with a *Documents* group in the side menu.
  `docs/build.py` converts the Markdown with pdoc's markdown2 settings, gives
  headings GitHub-style anchors per document (`design-…`, `interface-…`),
  links names in code font to the API, sends links to other Markdown files to
  GitHub for the built branch (`--branch`, default the current git branch),
  copies `docs/diagrams` next to the page (click opens full size), stops on
  a broken link between documents, and links each API layer heading to its
  design chapter.
- Diagram generators in `tools/`: `seqsvg.py` (renders sequence diagrams as
  SVG), `make_diagrams.py` (the nine sequence diagrams) and
  `make_fto_diagrams.py` (the three structure diagrams). They regenerate all
  12 files in `docs/diagrams` byte-identical; `docs/fto.md` B13 describes how
  to run them. Standard library only.

### Changed
- README: repository layout lists the new documents; the documentation
  section describes the combined page and the `develop` build.
- Template `docs/templates/module.html.jinja2`: *Documents* menu group,
  document sections, *API reference* heading, table and diagram styling.
- Workflow `.github/workflows/docs.yml`: sets `DOCS_BRANCH` (main /
  develop) per build, so links from the documents to GitHub point to the
  branch that was built. An environment variable instead of `--branch`, so
  the older `build.py` on main ignores it until develop is merged.
- Workflow `.github/workflows/docs.yml`: the docstring check also runs
  pylint's missing-docstring checks with no exemption for names starting
  with `_`. pydocstyle only checks the names in `__all__`, so a private (or
  unlisted) class, function or method without a docstring passed unnoticed.
  Nested functions are still not checked. README and `docs/fto.md` B13
  describe the check.

### Fixed
- `docs/memory-map.md`: the channel name is GB2312, not ASCII, as in the
  code (`ChannelRecord`, `_encode_name`).

### Known issues (found while checking the page, not fixed)
- Already in 0.1.2: pdoc gives docstring section headings the same `id` on
  every object (`returns`, `arguments`, `raises`, `warning`, `yields`,
  `byte-layout`), and one link points to `#_CloneModeRadio` (a CHIRP
  stand-in that is not documented).

## 0.1.2 — 2026-10-18

Documentation only. The driver's code is unchanged: an AST comparison with
all docstrings removed shows no difference, and the tests pass.

### Added
- Every documented object has a meaningful docstring: all classes,
  functions, methods, fields, instance attributes and constants, public and
  private, with every parameter, return value and yield described (377
  objects). The 23 instance attributes that had none now have one.
- Two independent reviews checked all docstrings against the code; their
  51 findings were corrected or completed (see Fixed).
- `docs/build.py`: builds the documentation grouped by driver layer and
  section, taken from the banner comments in the source; private objects
  are documented as well.
- New pdoc template (`docs/templates/module.html.jinja2`):
  - side menu "Driver layers" with layers 1-6, their sections, and per
    class Constructor, Fields, Properties and Methods;
  - public objects first with an open lock, private ones after a dashed
    line with a closed lock; yellow locks for methods and functions,
    orange for classes, properties, fields and constants; a legend;
  - item counts per layer and section, with a breakdown on hover;
  - "Expand all", "Collapse all" and "Hide private" buttons; the menu
    opens and highlights the entry of the current anchor;
  - a heading with a one-line description per layer on the page.
- The docs workflow checks docstrings (pydocstyle, pydoclint) before
  building and stops on a missing parameter, return value or yield.

### Changed
- Workflow builds with `python docs/build.py`; pdoc pinned to 16.x.
- README: documentation section describes menu, locks and local build.
- `.gitignore`: `site/`, `doclint.txt`.

### Fixed
- Docstrings that did not match the code, among others: the module
  docstring's read-modify-write and 0x7BC0-0x7FFF claims, `LOG`,
  `_encode_name`, `encode_vfo_section`, `encode_function_section`,
  `encode_dtmf_section`, `encode_aprs_section`, `parse_aprs_section`,
  `_build_write_plan`, `RT950ProRadio._memsize`, `set_memory`, `sync_in`,
  `_build_vfo_group`, `_update_tones_from_memory`, `get_dtmf_code_group`.
- Literal `::` after "Memory layout" and "Byte layout" in the rendered page.
- Example zone names in docstrings are neutral.

### Known issues (found in the review, documented in the code, not fixed)
- VFO power is always decoded as HIGH (`parse_vfo_section`); editing any
  other VFO field writes High power back.
- `encode_modulation_sections` turns unset (0xFF) fields into 0x00 without
  any edit (144 bytes for an all-0xFF block); the block is part of every
  upload.
- `set_memory` modifies CHIRP's (frozen) memory object for a DTCS memory
  with TX code 0.
- Range/mask mismatches: `key_side1/2_short/long` (0-31 allowed, 4 bits
  stored), APRS `timed_beacon_time` (0-60) and `radio_symbol` (0-99) (4 bits
  stored); channel encryption 3 offered in CHIRP but reset to 0.
- `encode_aprs_section` normalises out-of-range stored values; an edited
  channel record loses the high nibbles of bytes 12-13.

## 0.1.1 — 2026-10-18

Code quality and documentation. Channel, settings and clone behaviour are
unchanged: an old/new comparison through CHIRP (read, memories, zones,
settings, write plan) gives byte-identical results.

### Added
- Docstrings (Google style) for every class, function, method and module
  constant, including private and nested helpers. Byte layouts of the
  channel record, VFO entry, modulation block and clone protocol are
  documented in the code.
- Module docstring with the memory map and the layer structure of the
  driver.
- GitHub Actions workflow `.github/workflows/docs.yml`: renders the
  Google-style docstrings with pdoc on every push to `main` and publishes
  the API documentation on GitHub Pages. A pdoc template override
  (`docs/templates/module.html.jinja2`) titles the pages "Radtel RT-950 Pro
  driver for CHIRP" and groups the side menu into collapsible sections
  (Classes, Functions, Variables) with expandable classes, "Expand all" /
  "Collapse all" buttons, and a menu that opens at the current anchor.
- README links to the published documentation:
  <https://pe1hvh.github.io/chirp_radtel_rt950pro>.
- `docs/status.md`: development status, sources, risks and known bugs
  (English; replaces the Dutch `docs/rt950pro-chirp-geheugenkaart.md`).

### Changed
- One `__all__` listing the complete public API. Previously six `__all__`
  lists overwrote each other and pydoc showed only `RT950ProRadio`.
- The module imports without CHIRP and without pyserial, so pydoc and
  documentation builds work anywhere. `CloneSerialTransport.open()` now
  raises `CloneTransportError` when pyserial is missing and no
  `serial_class` is given.
- pylint score 10.00/10 (default settings, 100-character lines; was 9.07).
  Deliberate `except Exception` blocks carry an inline reason; design-size
  checks are disabled module-wide with a justification.
- pydocstyle (Google convention) reports no issues.

### Fixed
- `CloneSerialTransport` without a logger raised `NameError`
  (`get_logger` did not exist).
- `Callable` was used without being imported.
- Removed dead code: an unused `settings` stand-in with seven
  self-assignments and the never-read attribute `_channel_write_bytes`.
- Outdated comments still referred to APRS write command `0x55`.
- Side menu of the documentation did not collapse: the template in the
  repository was the title-only version.
- README named the vendor CPS `RT-950_CPS`; it is `RT-950PRO_CPS`.

### Known issues
- Applying settings resets the VFO frequency band to 0: the band list
  value is read as an integer (`_apply_vfo_freq_band`).
- Inverted DCS: the radio uses polarity `I`, CHIRP uses `R`. An inverted
  code from the radio gives an invalid CHIRP polarity (`IN`); `R` from
  CHIRP raises `ValueError` when encoding.
- RX-only tones and mixed CTCSS/DCS are lost when such a channel is edited
  (no CHIRP `Cross` mode).
- Applying settings turns unset (0xFF) values into defaults, so the APRS
  block is written even when nothing was changed by the user.

## 0.1.0 — 2026-10-15

First release of this repository, based on the driver by Nathan G. Barguss
(2E0NBS), upstream commit `254d2cd`.
Tested on an RT-950 Pro with firmware 0.29; cross-checked against vendor
CPS RT-950PRO_CPS v1.3.3.

### Added
- 990 channels in 10 zones × 99 (was 960); each zone is its own CHIRP tab
  with channels 1–99.
- Zone names at `0xC000` (10 × 16 bytes): read, shown as tab names, editable
  under Settings → Zone Names, written back.
- APRS write with command `0x58` (was `0x55`, which the radio does not ACK),
  confirmed on hardware; only when APRS settings changed; 30 s ACK time-out.
- Per-block ACK time-outs and pauses for flash commits.
- Error messages name the command and address of a failed block.
- Raw memory view for CHIRP's developer-mode Browser tab.
- Tests with a neutral two-zone sample set; tools for scanning the radio
  and for building a sample image.

### Fixed
- APRS custom message with NUL padding (as stored by the CPS) caused a CHIRP
  settings error.
- Edits were not stored in a saved `.img` (memory map was not refreshed).
- "Illegal set on attribute" warning: the driver modified CHIRP's frozen
  memory object.

### Safety
- `0x7800–0x7BFF` only written when channels 961–990 changed; nothing past
  `0x7BFF` written.
- Images from older driver versions never write zone names; 960-channel
  images never write past `0x7800`.
