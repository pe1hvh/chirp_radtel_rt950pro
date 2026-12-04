"""Tests for the VFO steps 10, 50, 100 and 500 Hz (0.1.9).

The radio's *Step* menu offers these steps, the vendor CPS v1.3.3 does not.
Measured on a real radio (firmware 0.29): raw dumps after setting VFO-A to
each step on the radio differ from a 2.5KHz dump only in byte 19 of the
VFO-A entry (radio address 0x8013, image offset 0x8013), which holds 10,
11, 12 and 13. With the 10 Hz step, 145.50000 MHz plus one step is stored
as the digits 1 4 5 5 0 0 0 1 (145.50001 MHz). The channels in these tests
are the neutral sample set.

    CHIRP_SRC=/path/to/chirp python3 -m pytest tests
"""

import pytest

from sample import drv, load, sample_radio


STEP_OFFSET = 0x8013
"""Image offset of the VFO-A step byte (radio address 0x8013: VFO block at
image offset 0x8000, VFO-A entry at +0, byte 19)."""

MEASURED_STEPS = [("10Hz", 10), ("50Hz", 11), ("100Hz", 12), ("500Hz", 13)]
"""Step label and the index measured on the radio."""


def _sample_raw(step=0):
    """Return the clone image of the neutral sample set with a VFO-A step.

    Args:
        step: Byte value for radio address 0x8013 (default 0, 2.5KHz).

    Returns:
        bytes: The image.
    """
    data = bytearray(sample_radio().get_mmap().get_packed())
    data[STEP_OFFSET] = step
    return bytes(data)


def _vfo_a(radio, field):
    """Return the settings tree and one VFO-A setting.

    Args:
        radio: A loaded driver.
        field: Setting name below ``vfo.0.`` (e.g. ``"step"`` or ``"freq"``).

    Returns:
        tuple: ``(tree, RadioSetting)``.
    """
    tree = radio.get_settings()
    by_name = {e.get_name(): e for e in tree.walk() if hasattr(e, "value")}
    return tree, by_name[f"vfo.0.{field}"]


def _changed_offsets(before, after):
    """List the image offsets at which two images differ.

    Args:
        before: Image before the change.
        after: Image after the change.

    Returns:
        list[int]: Differing offsets, ascending.
    """
    return [i for i, (a, b) in enumerate(zip(before, after)) if a != b]


def test_cps_steps_keep_their_index():
    """The ten CPS steps keep index 0-9 in the CPS order; the new ones follow."""
    labels = [label for label, _ in drv._VFO_STEP_CHOICES]  # pylint: disable=protected-access
    values = [value for _, value in drv._VFO_STEP_CHOICES]  # pylint: disable=protected-access
    assert labels[:10] == ["2.5KHz", "5.0KHz", "6.25KHz", "8.33KHz", "10.0KHz",
                           "12.5KHz", "20.0KHz", "25.0KHz", "50.0KHz", "100.0KHz"]
    assert values == list(range(14))


@pytest.mark.parametrize("label, index", MEASURED_STEPS)
def test_measured_step_is_shown(label, index):
    """A stored 10-13 is shown as its step instead of ``Unknown (n)``.

    Args:
        label: Expected Step Freq label.
        index: Stored value at radio address 0x8013.
    """
    _, setting = _vfo_a(load(_sample_raw(index)), "step")
    assert str(setting.value) == label


@pytest.mark.parametrize("label, index", MEASURED_STEPS)
def test_choosing_a_step_writes_only_its_byte(label, index):
    """Choosing the step in CHIRP writes the measured index and nothing else.

    Args:
        label: Step Freq label chosen in CHIRP.
        index: Value the radio stores for that step.
    """
    before = _sample_raw()
    radio = load(before)
    tree, setting = _vfo_a(radio, "step")
    setting.value = label
    radio.set_settings(tree)
    after = bytes(radio.get_mmap().get_packed())
    assert _changed_offsets(before, after) == [STEP_OFFSET]
    assert after[STEP_OFFSET] == index


def test_frequency_to_10_hz():
    """145.50001 MHz is stored as the digits measured on the radio."""
    before = _sample_raw(10)
    radio = load(before)
    tree, setting = _vfo_a(radio, "freq")
    setting.value = "145.50001"
    radio.set_settings(tree)
    after = bytes(radio.get_mmap().get_packed())
    assert after[0x8000:0x8008] == bytes([1, 4, 5, 5, 0, 0, 0, 1])
    _, shown = _vfo_a(load(after), "freq")
    assert str(shown.value) == "145.500010"
