"""Tests for ``docs/apidoc.py`` with an invented source file."""

import os
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, os.path.join(ROOT, "docs"))
import apidoc  # noqa: E402  pylint: disable=wrong-import-position

SOURCE = '''"""Invented module."""

# ===========================================================================
# 1. Base
# ===========================================================================

LIMIT = 5  # largest value


class Base:
    """The base."""

    # Pause in seconds
    _pause = 0
    NAME = "base"
    """Name of the radio."""

    def run(self, x):
        """Run it.

        Args:
            x: The input.

        Returns:
            Twice x.
        """
        return 2 * x

    def stop(self):
        """Stop."""


# ===========================================================================
# 2. Radio
# ===========================================================================


class Left(Base):
    """Left."""

    def run(self, x):
        """Run left."""


class Right(Base):
    """Right."""

    def stop(self):
        """Stop right."""


class Both(Left, Right):
    """Both."""

    @staticmethod
    def _helper():
        """A private helper."""


def make():
    """Make one."""
'''
"""Invented module with banners, comments and multiple inheritance."""


def test_descriptions_from_comments_and_docstrings():
    """Trailing comment, comment above and attribute docstring are used."""
    src = apidoc.read_source(SOURCE)
    assert src.constants["LIMIT"].doc == "largest value"
    assert src.classes["Base"].member("_pause").doc == "Pause in seconds"
    assert src.classes["Base"].member("NAME").doc == "Name of the radio."
    assert src.banners == [(4, "1. Base"), (34, "2. Radio")]


def test_mro_matches_python():
    """The C3 order is the one Python computes."""
    src = apidoc.read_source(SOURCE)
    namespace = {}
    exec(compile(SOURCE, "invented", "exec"), namespace)  # pylint: disable=exec-used
    expected = [c.__name__ for c in namespace["Both"].__mro__[:-1]]
    assert apidoc.mro("Both", src.classes) == expected


def test_page_shows_layers_overrides_and_inherited():
    """Layers follow the banners; overrides and inherited members are named."""
    spec = apidoc.PageSpec(title="API: invented", source_url="https://x/y.py")
    page = apidoc.render_api(SOURCE, spec)
    assert '<h2 id="layer-1-base">1. Base</h2>' in page
    assert "Overrides <a href=\"#Base.run\">Base</a>.run" in page
    assert "from Right" in page and "from Base" in page
    assert 'class="member private" id="Both._helper"' in page
    assert "<dt><code>x</code></dt><dd>The input.</dd>" in page
    assert 'href="https://x/y.py#L18"' in page


def test_selection_and_unknown_name():
    """A spec shows only the named objects; an unknown name is an error."""
    spec = apidoc.PageSpec(title="t", source_url="u",
                           layers=[("1. Part", "", ["Base._pause", "make"])])
    page = apidoc.render_api(SOURCE, spec)
    assert 'id="Base._pause"' in page and 'id="Base.run"' not in page
    spec.layers = [("1. Part", "", ["missing"])]
    with pytest.raises(KeyError):
        apidoc.render_api(SOURCE, spec)


def test_docstring_sections():
    """Google sections and indented blocks are rendered."""
    out = apidoc.docstring_html("Text ``a``.\n\nUsage:\n\n    run it\n\nRaises:\n"
                                "    ValueError: If bad.")
    assert "<code>a</code>" in out
    assert "<pre><code>run it</code></pre>" in out
    assert "<dt><code>ValueError</code></dt><dd>If bad.</dd>" in out


def test_lists_and_layer_links():
    """Numbered and bulleted lines become lists; layer links are shown."""
    out = apidoc.docstring_html("Structure:\n\n1. One: a\n   b.\n2. Two.\n\n- x\n- y")
    assert "<ol><li>One: a b.</li><li>Two.</li></ol>" in out
    assert "<ul><li>x</li><li>y</li></ul>" in out
    spec = apidoc.PageSpec(title="t", source_url="u",
                           layers=[("1. Part", "", ["make"], [("d.html#a", "A1")])])
    assert '<p class="see">Design: <a href="d.html#a">A1</a></p>' in \
        apidoc.render_api(SOURCE, spec)
