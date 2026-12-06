"""Tests for ``docs/build.py`` on the real documents and on invented ones."""

import os
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, os.path.join(ROOT, "docs"))
import build  # noqa: E402  pylint: disable=wrong-import-position

pytest.importorskip("markdown")


def test_site_of_this_repository(tmp_path):
    """Every document becomes a page; links point at pages; old URL forwards.

    Args:
        tmp_path: pytest's temporary directory.
    """
    written = build.build(tmp_path / "site")
    assert "index.html" in written and "docs/protocol.html" in written
    assert "CHANGELOG.html" in written and "LICENSE.txt" in written
    index = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert 'href="docs/chirp-driver.html"' in index
    assert ".md\"" not in index
    status = (tmp_path / "site" / "docs" / "status.html").read_text(encoding="utf-8")
    assert 'href="../CHANGELOG.html"' in status
    old = (tmp_path / "site" / "radtel_rt950pro.html").read_text(encoding="utf-8")
    assert 'url=index.html' in old


def test_broken_link_stops_the_build(tmp_path):
    """A link to a missing document is reported and nothing is written.

    Args:
        tmp_path: pytest's temporary directory.
    """
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text("# T\n\n[x](docs/missing.md)\n", encoding="utf-8")
    (tmp_path / "LICENSE").write_text("L", encoding="utf-8")
    with pytest.raises(build.BuildError, match="README.md: docs/missing.md"):
        build.build(tmp_path / "site", root=tmp_path)
    assert not (tmp_path / "site").exists()


def test_anchor_is_kept(tmp_path):
    """A link with an anchor keeps the anchor on the page link.

    Args:
        tmp_path: pytest's temporary directory.
    """
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text("# A\n", encoding="utf-8")
    body, broken = build.rewrite_links('<a href="docs/a.md#part">', "README.md", tmp_path)
    assert body == '<a href="docs/a.html#part">' and broken == []
