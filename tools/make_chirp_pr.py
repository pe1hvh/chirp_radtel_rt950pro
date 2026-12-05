#!/usr/bin/env python3
"""Put the driver and its test image into a CHIRP checkout for a pull request.

CHIRP accepts only GPLv3 files (``tools/check_commit.sh`` rejects any other
licence text) and wants a test image in ``tests/images`` for a new driver.
This tool copies ``radtel_rt950pro.py`` to ``chirp/drivers/`` in the given
CHIRP checkout, with its leading comment block (the MIT licence header of
this repository) replaced by ``CHIRP_HEADER``. It also writes the neutral
sample set of ``tests/sample.py`` as ``tests/images/Radtel_RT-950_Pro.img``.
The code of the driver is copied unchanged.

Structure:

1. Constants: the GPLv3 header and the target paths.
2. Conversion: header replacement.
3. Command line: ``main``.

Usage (run from this repository; the CHIRP checkout is also used to load
CHIRP for writing the test image, unless CHIRP_SRC is already set):

    python3 tools/make_chirp_pr.py ~/src/chirp

Then run CHIRP's checks in the CHIRP checkout (``tox -e style``,
``tox -e unit``, ``tox -e driver -- -k RT-950``) before committing.
"""
import os
import sys

# ===========================================================================
# 1. Constants
# ===========================================================================

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
"""Root of this repository (the parent of ``tools/``)."""

DRIVER_NAME = "radtel_rt950pro.py"
"""File name of the driver, in this repository and in CHIRP."""

IMAGE_NAME = "Radtel_RT-950_Pro.img"
"""Test image name CHIRP expects: ``<VENDOR>_<MODEL>.img`` with spaces as
underscores (``directory.radio_class_id``)."""

CHIRP_HEADER = """\
# Radtel RT-950 Pro driver for CHIRP
#
# Copyright 2025 Nathan G. Barguss - 2E0NBS (original driver)
# Copyright 2026 PE1HVH (zones, zone names, 990 channels, settings, APRS)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
"""
"""Comment block that replaces the driver's own header in the CHIRP copy:
both copyright lines and CHIRP's usual GPLv3 notice."""

# ===========================================================================
# 2. Conversion
# ===========================================================================


def chirp_source(source: str) -> str:
    """Return ``source`` with its leading comment block replaced.

    The leading comment block is every line from the top that starts with
    ``#``. It is replaced by ``CHIRP_HEADER``; the rest, starting at the
    first line that is not a comment (normally the blank line before the
    module docstring), is kept unchanged.

    Args:
        source: Text of ``radtel_rt950pro.py``.

    Returns:
        str: The text for CHIRP's ``chirp/drivers/radtel_rt950pro.py``.

    Raises:
        ValueError: If ``source`` does not start with a comment block.
    """
    lines = source.splitlines(keepends=True)
    count = 0
    while count < len(lines) and lines[count].startswith("#"):
        count += 1
    if count == 0:
        raise ValueError("driver does not start with a comment header")
    return CHIRP_HEADER + "".join(lines[count:])


# ===========================================================================
# 3. Command line
# ===========================================================================


def main(argv: list) -> int:
    """Copy the driver and write the test image into a CHIRP checkout.

    Args:
        argv: Command line; ``argv[1]`` is the CHIRP checkout directory.

    Returns:
        int: 0 on success, 2 for a wrong command line or a directory that
        is not a CHIRP checkout.
    """
    if len(argv) != 2:
        print(__doc__)
        return 2
    chirp_dir = os.path.abspath(os.path.expanduser(argv[1]))
    drivers_dir = os.path.join(chirp_dir, "chirp", "drivers")
    images_dir = os.path.join(chirp_dir, "tests", "images")
    if not (os.path.isdir(drivers_dir) and os.path.isdir(images_dir)):
        print(f"Not a CHIRP checkout: {chirp_dir}")
        return 2

    with open(os.path.join(REPO_DIR, DRIVER_NAME), encoding="utf-8") as src:
        text = chirp_source(src.read())
    driver_path = os.path.join(drivers_dir, DRIVER_NAME)
    with open(driver_path, "w", encoding="utf-8", newline="\n") as dst:
        dst.write(text)
    print("Written:", driver_path)

    # The sample set needs CHIRP; use the CHIRP checkout itself.
    os.environ.setdefault("CHIRP_SRC", chirp_dir)
    sys.path.insert(0, os.path.join(REPO_DIR, "tests"))
    from sample import sample_radio  # pylint: disable=import-outside-toplevel

    image_path = os.path.join(images_dir, IMAGE_NAME)
    sample_radio().save_mmap(image_path)
    print("Written:", image_path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
