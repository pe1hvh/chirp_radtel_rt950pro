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
    assert 'href="docs/functional-design.html"' in index
    assert ".md\"" not in index
    status = (tmp_path / "site" / "docs" / "status.html").read_text(encoding="utf-8")
    assert 'href="../CHANGELOG.html"' in status
    old = (tmp_path / "site" / "radtel_rt950pro.html").read_text(encoding="utf-8")
    assert 'url=index.html' in old
    assert "api/rt950link.html" in written and build.DRIVER_PAGE in written
    driver = (tmp_path / "site" / build.DRIVER_PAGE).read_text(encoding="utf-8")
    assert "without the CHIRP source" in driver
    chirp_doc = (tmp_path / "site" / "docs" / "technical-design.html").read_text(encoding="utf-8")
    assert 'href="../api/radtel_rt900.html"' in chirp_doc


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


def test_design_links_of_the_driver_page_exist(tmp_path):
    """Every chapter the driver API page links to exists in the design.

    Args:
        tmp_path: pytest's temporary directory.
    """
    build.build(tmp_path / "site")
    for layer in build.driver_spec().layers:
        for href, _ in layer[3]:
            page, _, anchor = href.partition("#")
            text = (tmp_path / "site" / "api" / page).resolve().read_text(encoding="utf-8")
            if anchor:
                assert f'id="{anchor}"' in text, href


def test_menu_is_collapsible_with_outlines(tmp_path):
    """Groups and pages fold open; the current page's group and outline are open.

    Args:
        tmp_path: pytest's temporary directory.
    """
    build.build(tmp_path / "site")
    page = (tmp_path / "site" / "docs" / "technical-design.html").read_text(encoding="utf-8")
    nav = page.split('<nav class="site-nav">')[1].split("</nav>")[0]
    assert '<details class="grp" open><summary>Technical</summary>' in nav
    assert '<details class="grp"><summary>Functional</summary>' in nav
    assert '<details class="entry" open><summary><a href="technical-design.html" ' \
        'class="current">' in nav
    assert 'href="technical-design.html#b22-hooks-in-rt900bt">B2.2 Hooks in RT900BT' in nav
    assert 'href="functional-design.html#a4-safety-rules"' in nav
    assert 'href="../api/rt950link.html#Link"' in nav
    assert "navAll(true)" in nav
