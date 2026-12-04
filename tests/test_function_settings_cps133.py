"""Tests for the function settings added in 0.1.9 (vendor CPS v1.3.x).

Power On Delay (0x9024), Radio RX Interruption (0x9045), Breathing Light
(0x9046), NOAA Alarm (0x9047), Radio Backlight (0x9048) and the VFO scan
range (0x9049-0x904C). The offsets and encodings come from the vendor CPS
v1.3.3 as analysed by KM6ZJE; they are not yet measured on a radio. These
tests check that the driver reads and writes exactly those bytes and
leaves every other byte of the clone image alone.

    CHIRP_SRC=/path/to/chirp python3 -m pytest tests
"""

# The tests inspect the parsed image (radio._image), as test_driver.py does.
# pylint: disable=protected-access

import pytest

from sample import blank_image, drv, load, sample_radio


FUNCTION_IMAGE_OFFSET = 0x8100
"""Image offset of radio address 0x9000, the start of the function block."""

NIBBLE_SETTINGS = [
    ("power_on_delay", 0x9024),
    ("radio_rx_interruption", 0x9045),
    ("breathing_light", 0x9046),
    ("noaa_alarm", 0x9047),
    ("radio_backlight", 0x9048),
]
"""Settings stored in the low nibble of one byte: key and radio address."""

WORD_SETTINGS = [
    ("vfo_scan_low", 0x9049),
    ("vfo_scan_high", 0x904B),
]
"""Settings stored as a 16-bit little-endian word: key and radio address of
the low byte."""


def _image_offset(address):
    """Return the image offset of a function-block radio address.

    Args:
        address: Radio address in 0x9000-0x905F.

    Returns:
        int: Offset of that byte in the clone image.
    """
    return FUNCTION_IMAGE_OFFSET + (address - 0x9000)


def _sample_raw():
    """Return the clone image of the neutral sample set.

    Returns:
        bytes: The image as the driver would write it.
    """
    return bytes(sample_radio().get_mmap().get_packed())


def _patched(raw, changes):
    """Return ``raw`` with bytes replaced at radio addresses.

    Args:
        raw: A complete clone image.
        changes: Mapping of radio address (0x9000-0x905F) to byte value.

    Returns:
        bytes: The changed image.
    """
    data = bytearray(raw)
    for address, value in changes.items():
        data[_image_offset(address)] = value
    return bytes(data)


def _settings_by_name(radio):
    """Return the settings tree and its settings keyed by name.

    Args:
        radio: A loaded driver.

    Returns:
        tuple: ``(tree, dict)`` with the ``RadioSettings`` and a mapping of
        setting name (e.g. ``"function.noaa_alarm"``) to ``RadioSetting``.
    """
    tree = radio.get_settings()
    return tree, {e.get_name(): e for e in tree.walk() if hasattr(e, "value")}


def _changed_offsets(before, after):
    """List the image offsets at which two images differ.

    Args:
        before: Image before the change.
        after: Image after the change.

    Returns:
        list[int]: Differing offsets, ascending.
    """
    return [i for i, (a, b) in enumerate(zip(before, after)) if a != b]


@pytest.mark.parametrize("key, address", NIBBLE_SETTINGS)
def test_nibble_setting_is_read_from_its_byte(key, address):
    """The low nibble of the setting's byte is the value; the high nibble is ignored.

    Args:
        key: Setting key in :class:`FunctionSettings` values.
        address: Radio address of the setting's byte.
    """
    radio = load(_patched(blank_image(), {address: 0x31}))
    assert radio._image.function.values[key] == 1


@pytest.mark.parametrize("key, address", WORD_SETTINGS)
def test_scan_limit_is_a_little_endian_word(key, address):
    """The scan limit is read as low byte first: 0xAE 0x01 is 430 MHz.

    Args:
        key: Setting key in :class:`FunctionSettings` values.
        address: Radio address of the setting's (low) byte.
    """
    radio = load(_patched(blank_image(), {address: 0xAE, address + 1: 0x01}))
    assert radio._image.function.values[key] == 430


@pytest.mark.parametrize("key, address", WORD_SETTINGS)
def test_unset_scan_limit_is_none_and_kept(key, address):
    """0xFF 0xFF is ``None`` and is written back unchanged.

    Args:
        key: Setting key in :class:`FunctionSettings` values.
        address: Radio address of the setting's (low) byte.
    """
    before = _patched(_sample_raw(), {address: 0xFF, address + 1: 0xFF})
    radio = load(before)
    assert radio._image.function.values[key] is None
    tree, _ = _settings_by_name(radio)
    radio.set_settings(tree)
    assert bytes(radio.get_mmap().get_packed()) == before


def test_settings_have_the_cps_labels():
    """The new settings are shown under Function Settings with their CPS labels."""
    _, settings = _settings_by_name(load(blank_image()))
    labels = {
        "power_on_delay": "Power On Delay",
        "radio_rx_interruption": "Radio RX Interruption",
        "breathing_light": "Breathing Light",
        "noaa_alarm": "NOAA Alarm",
        "radio_backlight": "Radio Backlight",
        "vfo_scan_low": "VFO Scan Low (MHz)",
        "vfo_scan_high": "VFO Scan High (MHz)",
    }
    for key, label in labels.items():
        assert settings[f"function.{key}"].get_shortname() == label


def test_power_on_delay_choices():
    """Index 0-14 is 0.2-3.0 s in steps of 0.2 s."""
    _, settings = _settings_by_name(load(_patched(blank_image(), {0x9024: 4})))
    setting = settings["function.power_on_delay"]
    options = list(setting.value.get_options())
    assert len(options) == 15
    assert options[0] == "0.2 s"
    assert options[-1] == "3.0 s"
    assert str(setting.value) == "1.0 s"


def test_out_of_range_scan_limit_is_shown_clamped_and_kept():
    """A stored 0 is shown as 18 MHz without an error and kept without an edit."""
    before = _sample_raw()
    radio = load(before)
    assert radio._image.function.values["vfo_scan_low"] == 0
    tree, settings = _settings_by_name(radio)
    assert int(settings["function.vfo_scan_low"].value) == 18
    radio.set_settings(tree)
    assert bytes(radio.get_mmap().get_packed()) == before


@pytest.mark.parametrize("key, address, edit, stored", [
    ("power_on_delay", 0x9024, "3.0 s", 14),
    ("radio_rx_interruption", 0x9045, True, 1),
    ("breathing_light", 0x9046, True, 1),
    ("noaa_alarm", 0x9047, True, 1),
    ("radio_backlight", 0x9048, True, 1),
])
def test_editing_a_nibble_setting_changes_only_its_byte(key, address, edit, stored):
    """An edit in CHIRP changes only the setting's byte, keeping its high nibble.

    Args:
        key: Setting key in :class:`FunctionSettings` values.
        address: Radio address of the setting's byte.
        edit: Value set on the CHIRP setting (list label or bool).
        stored: Expected low nibble after the edit.
    """
    before = _patched(_sample_raw(), {address: 0x50})
    radio = load(before)
    tree, settings = _settings_by_name(radio)
    settings[f"function.{key}"].value = edit
    radio.set_settings(tree)
    after = bytes(radio.get_mmap().get_packed())
    assert _changed_offsets(before, after) == [_image_offset(address)]
    assert after[_image_offset(address)] == 0x50 | stored


@pytest.mark.parametrize("key, address", WORD_SETTINGS)
def test_editing_a_scan_limit_changes_only_its_word(key, address):
    """Setting 433 MHz writes 0xB1 0x01 and changes no other byte.

    Args:
        key: Setting key in :class:`FunctionSettings` values.
        address: Radio address of the setting's (low) byte.
    """
    before = _sample_raw()
    radio = load(before)
    tree, settings = _settings_by_name(radio)
    settings[f"function.{key}"].value = 433
    radio.set_settings(tree)
    after = bytes(radio.get_mmap().get_packed())
    low = _image_offset(address)
    assert _changed_offsets(before, after) == [low, low + 1]
    assert after[low : low + 2] == b"\xB1\x01"


def test_scan_limit_range_is_validated():
    """Values outside 18-999 MHz are refused by the settings API."""
    settings = drv.FunctionSettings(values={})
    drv.set_function_value(settings, "vfo_scan_high", 999)
    with pytest.raises(drv.SettingsError):
        drv.set_function_value(settings, "vfo_scan_high", 1000)
    with pytest.raises(drv.SettingsError):
        drv.set_function_value(settings, "vfo_scan_low", 17)
