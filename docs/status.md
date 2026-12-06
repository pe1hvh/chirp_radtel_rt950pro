# RT-950 Pro: status, sources and open points (updated 2026-12-06)

Radio: Radtel RT-950 Pro, firmware 0.29 (10 zones × 99 channels). Vendor
CPS: RT-950PRO_CPS V1.3.3 (20260622).

## Where the driver is

The RT-950 Pro driver is class `RT950Pro` in CHIRP's
`chirp/drivers/radtel_rt900.py`, a subclass of the RT-920 driver, in the
fork [pe1hvh/chirp](https://github.com/pe1hvh/chirp), branch
`radtel-rt950pro-zonetabs`. See [chirp-driver.md](chirp-driver.md). It is
not yet merged into CHIRP.

The standalone driver `radtel_rt950pro.py` that this repository held until
version 0.2.0 is no longer maintained; the CHIRP driver replaces it. Its
history is in the [CHANGELOG](../CHANGELOG.md) and in the git history of
this repository.

## Tests on the radio

All with one RT-950 Pro, firmware 0.29, CHIRP installed with pipx. Each
test compares raw dumps made with `tools/raw_dump.py` before and after,
with `tools/compare_dumps.py`.

| Test | Date | What | Result |
|---|---|---|---|
| A | 2026-12-05 | Handshake and read-only download | identical to the raw dump, after adding the `M` step |
| B | 2026-12-05 | Read, write without changes, write one channel and one VFO step | 0 bytes differ without changes; one unexpected byte (VFO B band, `0x8032`) found and fixed: settings are now written only when changed |
| C | 2026-12-05/06 | DTMF, FM/AM/SSB, APRS; five changes in one upload; restore | download identical to the raw dump; only the five changes written (plus `0xB020` and `0xB0A0`, set by the radio itself); 0 bytes differ after restore |
| D | 2026-12-06 | Zone tabs; switching Channel Divide | each zone tab maps to its 99 channels; an edit on a zone tab writes only that channel; found that the radio can erase `0x8080–0x80FF` when only `0x8000–0x807F` is written, fixed by writing `0x8000–0x80FF` |
| E | 2026-12-06 | APRS lists as in the CPS, DTMF Speed On/Off Time, Code Group 6–15 | 9 bytes changed, as expected, and confirmed in the CPS; 0 bytes differ after restore |

After the erase in test D the radio needed a power cycle before the
restored VFO area stayed; 13 bytes in `0x8080–0x80FF` then still differed
from before. These are state the radio keeps itself: tuning the frequency
one step changes bytes in the same area.

## From the CPS changelog

Primary source: the start-up notice of CPS V1.3.3.

- V1.0.5 (20250916): "channel division" added (the setting *Channel
  Divide*, `0x9026`).
- V1.1.0/1.1.1 (Oct 2025): CHIRP CSV import. V1.2.0 (20251114): editing
  zone names, CHIRP CSV export.
- V1.2.1 (20251129): channel memory changed from 960 (15 zones × 64) to 990
  (10 zones × 99). Zones existed before, as 15 × 64.
- V1.2.2 (20251203): storage structure changed; CPS files from before
  V1.2.2 no longer open.
- V1.3.0 (20260209) and V1.3.3 (20260622): new settings: RX interruption,
  breathing light, NOAA alarm, backlight, power-on delay, VFO scan range;
  APRS working channel, channel mute, TX data reporting, beacon pop-up
  time.

## Other sources

- **KM6ZJE** (CPS analysis, pull request kk7ds/chirp#1776, Dec 2026):
  offsets of the six new function settings (`0x9024`, `0x9045–0x904C`) and
  of four APRS fields (`0x1C`, `0x1F`, `0x77`, `0x78`). The function
  settings are in the driver; none of these offsets is measured on a radio
  yet.
- **NeonPlug** (infamy/NeonPlug PR #197, merged 2026-10-10): first report of
  the APRS write command `0x58` and its long ACK time; warning not to write
  `0x7800–0x7FFF` and `0xE000` and above, after calibration-like data on one
  owner's radio (probably 960-channel firmware). Not verified here.
- **NathanBarguss/Chirp_Radtel-RT-950-Pro** (2E0NBS, MIT): the experimental
  driver the standalone driver started from.
- **CHIRP issue [#12180](https://chirpmyradio.com/issues/12180)**: request
  for RT-950 Pro support.

## Risks

- **960-channel firmware.** 960 × 32 = `0x7800`, so on that firmware the
  channels end at `0x77FF`. Writing 990 channels would overwrite
  `0x7800–0x7BBF`, where NeonPlug saw calibration-like data. CHIRP writes
  that range only when one of channels 961–990 changed, and refuses a radio
  whose `F` answer differs from firmware 0.29. Whether the 960-channel
  firmware gives another `F` answer is not known.
- **CPS and the small VFO steps.** The CPS shows the steps 10, 50, 100 and
  500 Hz as another step and overwrites them when it writes the radio.

## Open

- The 22 APRS fields of the CPS that CHIRP does not show yet (two
  measurement rounds with the CPS and `tools/compare_dumps.py raw`, then
  the driver, then a radio test).
- Meaning of `0xB0A0` (the radio sets it after an FM channel is added) and
  of `0x9080–0x90FF`.
- Whether the `F` answer differs between firmware versions.
- Why the first APRS restore in test E did not arrive; the cable was
  probably still held by a virtual machine. The second attempt worked.
- Pull request to CHIRP from the fork.
