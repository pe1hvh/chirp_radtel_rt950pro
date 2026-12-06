# Functional design: the RT-950 Pro in CHIRP

Part A of the design: what the driver does for the user. How it does that
is in the [technical design](technical-design.md).

| Item | Value |
|---|---|
| Driver | class `RT950Pro` in CHIRP's `chirp/drivers/radtel_rt900.py`, a subclass of the RT-920 driver |
| Source | fork [pe1hvh/chirp](https://github.com/pe1hvh/chirp), branch `radtel-rt950pro-zonetabs` |
| Radio | Radtel RT-950 Pro, firmware 0.29 (10 zones × 99 channels) |
| Reference | vendor CPS RT-950PRO_CPS V1.3.3 |
| CHIRP issue | [#12180](https://chirpmyradio.com/issues/12180) |
| State | tested on the radio, see [status.md](status.md); not yet merged into CHIRP |

## A1. Purpose

Program the RT-950 Pro from CHIRP, on any platform CHIRP runs on, without
the vendor CPS: all 990 channels in their 10 zones with the zone names,
the VFOs, the function settings, DTMF, the FM/AM/SSB lists and the APRS
settings that are known. Everything CHIRP does not change stays in the
radio as it was.

## A2. Users and context

- Owners of an RT-950 Pro with firmware 0.29 who use CHIRP, also next to
  other radios, for example to copy channel lists between radios.
- The radio organises its channels in 10 zones of 99. The radio setting
  **Channel Divide** decides how the radio presents them: per zone
  (*Zone CH Mode*) or as one list of 990 (*All CH Mode*).
- The vendor CPS remains the reference for labels and value lists.

## A3. Functions

### A3.1 Download and upload

*Radio → Download from radio*, vendor **Radtel**, model **RT-950 Pro**,
reads the radio; *Upload to radio* writes it back. Before the first
download CHIRP shows a warning that the driver is a beta version for
firmware 0.29 and asks to save the first download, unedited, as a backup
image.

### A3.2 Tabs

| Tab | Content |
|---|---|
| Memories (VHF/UHF) | all 990 channels |
| Banks (VHF/UHF) | the 10 zones as banks, named after the zones; only in Zone CH Mode |
| Memories (Zone 1 *name*) … (Zone 10 *name*) | channels 1–99 of each zone; only in Zone CH Mode |
| Memories (FM Broadcast) | FM channels 1–15 and the FM VFO |
| Memories (AM Broadcast) | AM channels 1–15 and the AM VFO |
| Memories (HF) | SSB channels 1–15 and the SSB VFO |
| Settings | see A3.4 |

In the FM, AM and HF tabs the VFO (*Cur Freq* in the CPS) is the last
memory, after channels 1–15, as on the RT-920. SSB channels have no mode of
their own: the Mode column follows *Modulation Mode* (LSB when that is FM
or AM).

### A3.3 Zones and Channel Divide

What CHIRP shows follows **Channel Divide** (*Settings → Function
Settings*), with the choices of the CPS:

- **Zone CH Mode**: the full list with banks, plus one tab per zone.
  Memory *n* of zone *z* is channel `(z − 1) × 99 + n` of the full list;
  both tabs show the same channel, so a change on one shows on the other.
- **All CH Mode**: only the full list 1–990, without banks or zone tabs.

When Channel Divide is changed, CHIRP says the settings must be refreshed
and rebuilds the tabs from the open image; saving or reopening is not
needed. The channels themselves are the same in both modes.

Zone names are edited as bank names on the *Banks (VHF/UHF)* tab, in Zone
CH Mode (max. 12 characters).

CHIRP lists the tabs on the right; `tools/chirp_list_left.py` moves the
list to the left, but changes the CHIRP installation (see the script).

### A3.4 Settings

| Group | Content |
|---|---|
| Function Settings | Squelch Level, Battery Save, VOX Gain, VOX Delay, Auto Backlight, Time-out Timer, Key Beep, Voice Prompt, Menu Language, DTMF Mode, Scan Mode, PTT ID, Display Mode A/B/C, Auto Key Lock, Alarm Mode, Alarm Sound, Tail Noise Clear, Repeater Noise Clear, Roger Beep, FM Radio, Keypad Lock, Power-on Message, Bluetooth Enable, VOX Enable, Power On Delay, Radio RX Interruption, Breathing Light, NOAA Alarm, Radio Backlight, VFO Scan Low/High (MHz), Channel Divide; the other bytes of `0x9000` are not shown |
| VFO A, B, C | Rx Freq, Rx/Tx QT/DQT, Busy Lockout, Offset Dir, Signalling, Tx Power, Scramble, Bandwidth, Encryption, RX Modulation, Step Freq, Offset Freq |
| DTMF Settings | Current ID, PTT ID Mode, DTMF Speed (On Time / Off Time), Code Group 1–15 |
| FM/AM/SSB Modulation | Work Mode, Modulation Mode, AM Step Freq, AM Rx Gain, SSB Step Freq, SSB Rx Gain |
| APRS | APRS Enable, GPS Enable, Callsign, SSID, Priority, Data TX Delay, RX Prompt Tone, RX Auto Popup, Forward Channel, Forward Wait, Custom Message |

Value lists and labels are those of the vendor CPS. Step Freq also offers
10, 50, 100 and 500 Hz, which only the radio menu offers; the CPS shows
these steps wrongly (see [memory-map.md](memory-map.md), *Step Freq*).

The APRS group is not shown for an image that was saved without the APRS
block.

### A3.5 Band rules

The radio receives 18–64 MHz in FM only and the airband 118–137 MHz in AM
only. CHIRP warns when another mode is chosen there and stores the mode
the radio uses.

## A4. Safety rules

- Only what was changed is written: a setting that was not changed keeps
  its bytes as read.
- Channels 961–990 are written only when one of them was changed; the area
  after them is never written (on older firmware this area held
  calibration-like data on one radio, reported by NeonPlug).
- Memory whose meaning is unknown and that the radio maintains itself
  (`0x9080–0x90FF`) is never written.
- The VFO area is written back as a whole, as read, because the radio
  erased its own state when only half of it was written.
- The APRS settings are written last and only when changed.
- A value the driver does not know is shown as *Unknown (n)* and kept.
- A radio that does not identify as an RT-950 with the firmware 0.29
  answers is refused before anything is read or written.

## A5. Using the driver before it is in CHIRP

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

## A6. Out of scope and not yet supported

- 22 fields of the CPS *APRS Info* screen (see [memory-map.md](memory-map.md),
  *APRS block*).
- Code Group 16–22 of DTMF (the memory has room for them; the CPS does not
  show them either).
- Radios with the older 960-channel firmware (15 zones × 64): not tested;
  CHIRP refuses a radio whose `F` answer differs from firmware 0.29.
- Calibration and other memory the CPS does not show: never read or
  written.
