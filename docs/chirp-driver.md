# The RT-950 Pro in CHIRP

The RT-950 Pro driver is part of CHIRP's Radtel RT-900 family driver,
`chirp/drivers/radtel_rt900.py`, as class `RT950Pro`, a subclass of the
RT-920 driver (`RT920`). The RT-950 Pro uses the same clone protocol and
mostly the same memory layout as the RT-920, so the subclass only adds
what differs.

| Item | Value |
|---|---|
| Source | fork [pe1hvh/chirp](https://github.com/pe1hvh/chirp), branch `radtel-rt950pro-zonetabs` |
| Files | `chirp/drivers/radtel_rt900.py`, test image `tests/images/Radtel_RT-950_Pro.img` (invented channels) |
| Radio | RT-950 Pro, firmware 0.29 (10 zones × 99 channels) |
| CHIRP issue | [#12180](https://chirpmyradio.com/issues/12180) |
| State | tested on the radio, see [status.md](status.md); not yet merged into CHIRP |

## What CHIRP shows

After *Radio → Download from radio*, vendor **Radtel**, model
**RT-950 Pro**, CHIRP shows these tabs:

| Tab | Content |
|---|---|
| Memories (VHF/UHF) | all 990 channels |
| Banks (VHF/UHF) | the 10 zones as banks, named after the zones; only in Zone CH Mode |
| Memories (Zone 1 *name*) … (Zone 10 *name*) | channels 1–99 of each zone; only in Zone CH Mode |
| Memories (FM Broadcast) | FM VFO and FM channels 1–15 |
| Memories (AM Broadcast) | AM VFO and AM channels 1–15 |
| Memories (HF) | SSB VFO and SSB channels 1–15 |
| Settings | see below |

What CHIRP shows follows the radio setting **Channel Divide** (*Settings →
Function Settings*), with the choices of the CPS:

- **Zone CH Mode**: the full list with banks, plus one tab per zone. Memory
  *n* of zone *z* is channel `(z − 1) × 99 + n` of the full list; both tabs
  show the same channel, so a change on one shows on the other.
- **All CH Mode**: only the full list 1–990, without banks or zone tabs.

When Channel Divide is changed, CHIRP says the settings must be refreshed
and rebuilds the tabs from the open image; saving or reopening is not
needed. The channels themselves are the same in both modes.

The zone tabs are dynamic sub-devices (`has_dynamic_subdevices`) with
Channel Divide as a volatile setting, as in CHIRP's Kenwood TK-x180 driver.
CHIRP lists the tabs on the right; `tools/chirp_list_left.py` moves the
list to the left, but changes the CHIRP installation (see the script).

In the FM, AM and HF tabs the VFO (*Cur Freq* in the CPS) is the last
memory, after channels 1–15, as on the RT-920. SSB channels have no mode of
their own: the Mode column follows *Modulation Mode* (LSB when that is FM
or AM).

## Settings

| Group | Content |
|---|---|
| Function Settings | Squelch Level, Battery Save, VOX Gain, VOX Delay, Auto Backlight, Time-out Timer, Key Beep, Voice Prompt, Menu Language, DTMF Mode, Scan Mode, PTT ID, Display Mode A/B/C, Auto Key Lock, Alarm Mode, Alarm Sound, Tail Noise Clear, Repeater Noise Clear, Roger Beep, FM Radio, Keypad Lock, Power-on Message, Bluetooth Enable, VOX Enable, Power On Delay, Radio RX Interruption, Breathing Light, NOAA Alarm, Radio Backlight, VFO Scan Low/High (MHz), Channel Divide; the other bytes of `0x9000` are not shown |
| VFO A, B, C | Rx Freq, Rx/Tx QT/DQT, Busy Lockout, Offset Dir, Signalling, Tx Power, Scramble, Bandwidth, Encryption, RX Modulation, Step Freq, Offset Freq |
| DTMF Settings | Current ID, PTT ID Mode, DTMF Speed (On Time / Off Time), Code Group 1–15 |
| FM/AM/SSB Modulation | Work Mode, Modulation Mode, AM Step Freq, AM Rx Gain, SSB Step Freq, SSB Rx Gain |
| APRS | APRS Enable, GPS Enable, Callsign, SSID, Priority, Data TX Delay, RX Prompt Tone, RX Auto Popup, Forward Channel, Forward Wait, Custom Message |

Zone names are edited as bank names on the *Banks (VHF/UHF)* tab, in Zone
CH Mode (max. 12 characters).

Value lists and labels are those of the vendor CPS. Step Freq also offers
10, 50, 100 and 500 Hz, which only the radio menu offers; the CPS shows
these steps wrongly (see [memory-map.md](memory-map.md), *Step Freq*).

The APRS group is not shown for an image that was saved without the APRS
block.

## Safety measures

- A setting changes memory only when it was changed. CHIRP applies all
  settings when settings are stored: integer, frequency, tone, DTMF code
  and APRS text settings are written only when changed; list settings are
  written back with the value they were read with, so their bytes stay as
  read.
- Channels 961–990 (`0x7800–0x7BFF`) are written only when one of them
  changed, and `0x7C00–0x7FFF` never: on older firmware this area held
  calibration-like data on one radio (reported by NeonPlug).
- `0x9080–0x90FF` (meaning unknown) is never written.
- The VFO area is written as a whole, `0x8000–0x80FF`, as read: the radio
  erased its own state at `0x8080–0x80FF` when only the first half was
  written.
- The APRS block is written only when it changed, and last.
- A list value the driver does not know is shown as *Unknown (n)* and
  kept; an integer outside its range is shown as the nearest limit and kept
  unless changed.
- The radio must answer `M` with `RT-950` and `F` with the firmware 0.29
  answer, otherwise CHIRP stops before reading or writing.

## Using the driver before it is in CHIRP

Tested with CHIRP installed with pipx on Linux. Close CHIRP first.

1. Keep a copy of CHIRP's own file:

   ```
   cd ~/.local/share/pipx/venvs/chirp/lib/python3.*/site-packages/chirp/drivers
   cp radtel_rt900.py radtel_rt900.py.orig
   ```

2. Copy `chirp/drivers/radtel_rt900.py` from the fork branch over it.
3. Start CHIRP and download from the radio. Save the first download,
   unedited, as a backup image.
4. To return to CHIRP's own driver: copy `radtel_rt900.py.orig` back.

A CHIRP update replaces the file with CHIRP's own version.

## CHIRP's checks

The fork passes CHIRP's own checks (6 December 2026):

| Check | Result |
|---|---|
| `tox -e style` (cpep8, mypy) | passed |
| `tox -e driver -- -k RT-950` | 644 tests: 486 passed, 130 skipped, 14 xfailed, 14 xpassed, 0 failed |

The driver tests run against `tests/images/Radtel_RT-950_Pro.img`, which
holds invented channels only. Every zone tab is tested as its own
sub-device.

## Not yet supported

- 22 fields of the CPS *APRS Info* screen (see [memory-map.md](memory-map.md),
  *APRS block*).
- Code Group 16–22 of DTMF (the memory has room for them; the CPS does not
  show them either).
- Radios with the older 960-channel firmware (15 zones × 64): not tested;
  CHIRP refuses a radio whose `F` answer differs from firmware 0.29.
