"""Tests for the changes that CHIRP's own driver tests require (0.2.0).

CHIRP's ``tests/test_drivers.py`` (``TestCaseEdges`` and
``TestCaseBruteForce``) and ``tools/check_commit.sh`` failed on the points
below; these tests pin the fixes:

1. Channel names keep leading spaces (``test_badname``).
2. ``validate_memory`` warns where ``set_memory`` changes the mode because
   of the band rules (``test_bandedges``, ``test_longname`` and the
   brute-force tests start from AM at 18 MHz).
3. The zone sub-devices derive from the registered driver class
   (``test_inherits_from_registered``).
4. ``tools/make_chirp_pr.py`` gives CHIRP a GPLv3 header and leaves the
   code unchanged (CHIRP's ``tools/check_commit.sh`` rejects other licence
   text).

The cross-mode change (no ``Tone->``) is tested in test_known_issues.py.

    CHIRP_SRC=/path/to/chirp python3 -m pytest tests
"""

import importlib.util
import os

import pytest

from sample import ROOT, blank_image, drv, load
from chirp import chirp_common, directory


def _mem(freq, mode, name=""):
    """Return a new CHIRP memory 1 with the given frequency, mode and name.

    Args:
        freq: RX frequency in Hz.
        mode: CHIRP mode (``"FM"``, ``"NFM"`` or ``"AM"``).
        name: Channel name.

    Returns:
        chirp_common.Memory: The memory, simplex, no tones.
    """
    mem = chirp_common.Memory()
    mem.number = 1
    mem.freq = freq
    mem.mode = mode
    mem.name = name
    return mem


def _warnings(radio, mem):
    """Return the texts of the validation warnings for ``mem``.

    Args:
        radio: A loaded driver.
        mem: The memory to check.

    Returns:
        list[str]: Warning texts; errors are not included.
    """
    warnings, _ = chirp_common.split_validation_msgs(
        radio.validate_memory(mem))
    return [str(w) for w in warnings]


def _make_chirp_pr():
    """Load ``tools/make_chirp_pr.py`` as a module.

    Returns:
        module: The loaded tool.
    """
    path = os.path.join(ROOT, "tools", "make_chirp_pr.py")
    spec = importlib.util.spec_from_file_location("make_chirp_pr", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_leading_space_of_a_name_is_kept():
    """A name with a leading space reads back unchanged; trailing ones go."""
    radio = load(blank_image())
    radio.set_memory(_mem(145_500_000, "FM", " !\"# "))
    assert radio.get_memory(1).name == " !\"#"


def test_am_at_low_hf_warns_and_is_stored_as_fm():
    """AM at 27 MHz gives a warning; the stored mode is FM."""
    radio = load(blank_image())
    mem = _mem(27_005_000, "AM")
    assert _warnings(radio, mem) == [
        "AM is not available at 18-64 MHz; FM will be used"]
    radio.set_memory(mem)
    assert radio.get_memory(1).mode == "FM"


@pytest.mark.parametrize("mode", ["FM", "NFM"])
def test_fm_in_airband_warns_and_is_stored_as_am(mode):
    """FM or NFM at 120 MHz gives a warning; the stored mode is AM.

    Args:
        mode: CHIRP mode asked for.
    """
    radio = load(blank_image())
    mem = _mem(120_000_000, mode)
    assert _warnings(radio, mem) == [
        "Airband (118-137 MHz) is AM only; AM will be used"]
    radio.set_memory(mem)
    assert radio.get_memory(1).mode == "AM"


@pytest.mark.parametrize("freq, mode", [
    (145_500_000, "AM"), (145_500_000, "FM"), (27_005_000, "FM"),
    (120_000_000, "AM"),
])
def test_allowed_modes_give_no_warning(freq, mode):
    """Modes the radio stores as asked give no band warning.

    Args:
        freq: RX frequency in Hz.
        mode: CHIRP mode.
    """
    assert not _warnings(load(blank_image()), _mem(freq, mode))


def test_zone_devices_have_a_registered_parent():
    """CHIRP finds the registered driver for every zone sub-device.

    ``directory.registered_class`` returns the driver id of the first
    registered class in the MRO (``Radtel_RT-950_Pro``).
    """
    radio = load(blank_image())
    for zone in radio.get_sub_devices():
        assert directory.registered_class(type(zone)) == (
            directory.radio_class_id(drv.RT950ProDriver))


def test_chirp_copy_has_gplv3_header_and_same_code():
    """The CHIRP copy has only GPLv3 licence text and the same code.

    ``check_commit.sh`` checks every added line, so all lines are checked.
    """
    tool = _make_chirp_pr()
    with open(os.path.join(ROOT, "radtel_rt950pro.py"),
              encoding="utf-8") as src:
        source = src.read()
    copy = tool.chirp_source(source)
    header = copy[:len(tool.CHIRP_HEADER)]
    assert header == tool.CHIRP_HEADER
    assert "MIT" not in header
    for line in copy.splitlines():
        if "license" in line.lower():
            assert ("GNU General Public License" in line
                    or "Free Software Foundation" in line
                    or "gnu.org/licenses" in line)
    body = source.split("\n\n", 1)[1]
    assert copy.endswith(body)


def test_chirp_copy_needs_a_header():
    """A source without a leading comment block is refused."""
    with pytest.raises(ValueError):
        _make_chirp_pr().chirp_source('"""No header."""\n')
