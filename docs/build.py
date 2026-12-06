#!/usr/bin/env python3
"""Build the documentation website: the Markdown documents and the API pages.

Converts ``README.md`` (as ``index.html``), ``CHANGELOG.md`` and every
``docs/*.md`` to HTML pages, and generates API pages (classes, inheritance,
methods, functions, constants) from Python source with
:mod:`apidoc`: one page per tool in ``tools/``, and one page for the
RT-950 Pro part of CHIRP's ``radtel_rt900.py`` when its source is given.
All pages share one menu. Links between the documents are rewritten from
``.md`` to ``.html``; the build stops when a link points to a file that does
not exist.

Structure:

1. Pages: which documents and API pages there are, and the page template.
2. Conversion: Markdown to HTML, link rewriting and link check.
3. Build: writing the site.
4. Command line: argument parsing and ``main``.

Usage (from the repository root; needs ``pip install markdown``):

    python3 docs/build.py                       # writes ./site
    python3 docs/build.py out                   # writes ./out
    python3 docs/build.py --chirp-source ../chirp/chirp/drivers/radtel_rt900.py

Without ``--chirp-source`` (or the environment variable ``CHIRP_SOURCE``)
the driver API page says that it was built without the CHIRP source.

The old address of the generated API documentation of the standalone
driver, ``radtel_rt950pro.html``, becomes a page that forwards to
``index.html``, so existing links keep working.
"""

import argparse
import html
import os
import posixpath
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apidoc  # noqa: E402  pylint: disable=wrong-import-position

try:
    import markdown
except ImportError:  # the module can be imported (and tested) without it
    markdown = None  # pylint: disable=invalid-name

__all__ = [
    "ROOT",
    "TITLE",
    "DRIVER_PAGE",
    "BuildError",
    "Site",
    "pages",
    "api_pages",
    "driver_spec",
    "tool_spec",
    "rewrite_links",
    "convert",
    "render_page",
    "build",
    "main",
]

# ===========================================================================
# 1. Pages
# ===========================================================================

ROOT = Path(__file__).resolve().parent.parent
"""Repository root."""

TITLE = "Radtel RT-950 Pro"
"""Site title, shown in the browser tab and above the menu."""

REPO_URL = "https://github.com/pe1hvh/chirp_radtel_rt950pro"
"""This repository on GitHub; source links of the tool pages point here."""

CHIRP_URL = "https://github.com/pe1hvh/chirp"
"""The CHIRP fork on GitHub; source links of the driver page point here."""

CHIRP_BRANCH = "radtel-rt950pro-zonetabs"
"""Default branch of the fork for the driver page (``--chirp-branch``)."""

DRIVER_PAGE = "api/radtel_rt900.html"
"""Site path of the driver API page."""

REDIRECTS: Dict[str, str] = {"radtel_rt950pro.html": "index.html"}
"""Old page addresses and the page they forward to."""

COPIED: Dict[str, str] = {"LICENSE": "LICENSE.txt"}
"""Repository files copied unchanged, as ``source: target`` (paths relative
to the repository root and the site)."""

MENU_GROUPS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("", ("README.md",)),
    ("Functional", ("docs/functional-design.md", "docs/status.md")),
    ("Technical", ("docs/technical-design.md", "docs/memory-map.md",
                   "docs/protocol.md")),
)
"""Document groups of the menu, in order: ``(title, sources)``; the first
group has no title. Other ``docs/*.md`` follow under *Other documents*,
then *Driver API*, *Tools* and ``CHANGELOG.md``."""

DOC_LABELS: Dict[str, str] = {
    "README.md": "Home",
    "docs/functional-design.md": "Functional design",
    "docs/status.md": "Status and tests",
    "docs/technical-design.md": "Technical design",
    "docs/memory-map.md": "Memory map",
    "docs/protocol.md": "Clone protocol",
    "CHANGELOG.md": "Changelog",
}
"""Menu text of the documents; others show their file name."""

_TOOLS_FIRST = ("rt950link.py", "raw_dump.py", "compare_dumps.py",
                "ident_dump.py", "find_zone_names.py")
"""Tool pages in menu order; other ``tools/*.py`` follow alphabetically."""

TOOL_LABELS: Dict[str, str] = {
    "rt950link.py": "Clone protocol, read-only",
    "raw_dump.py": "Read the radio into a file",
    "compare_dumps.py": "Compare dumps and CHIRP images",
    "ident_dump.py": "Show the handshake answers",
    "find_zone_names.py": "Search memory for known text",
    "check_docstrings.py": "Report missing docstrings",
    "chirp_list_left.py": "Move CHIRP's tab list to the left",
}
"""Short description of each tool in the menu; a tool not listed here
shows the first sentence of its module docstring."""

_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | {site}</title>
<style>
body {{ margin: 0; font: 16px/1.55 system-ui, sans-serif; color: #1f2328; }}
nav.site-nav {{ position: fixed; top: 0; left: 0; bottom: 0; width: 18rem;
      padding: 1.2rem; background: #f6f8fa; border-right: 1px solid #d0d7de;
      overflow-y: auto; box-sizing: border-box; }}
nav .site {{ font-weight: 600; margin-bottom: 1rem; color: #0066cc; }}
nav.site-nav summary {{ display: flex; align-items: flex-start; cursor: pointer;
             list-style: none; }}
nav.site-nav summary::-webkit-details-marker {{ display: none; }}
nav.site-nav summary::before {{ content: "\\25B8"; flex: none; width: 1rem;
             padding-top: .25rem; color: #57606a; font-size: 80%; }}
nav.site-nav details[open] > summary::before {{ content: "\\25BE"; }}
nav.site-nav summary > a {{ flex: 1; }}
nav.site-nav details.grp {{ margin: .6rem 0 0; }}
nav.site-nav details.grp > summary {{ font-size: 80%; font-weight: 600;
             text-transform: uppercase; color: #57606a; padding: .2rem 0; }}
nav.site-nav > a {{ margin-left: 1rem; }}
nav.site-nav details.grp > a {{ margin-left: 1rem; }}
nav.site-nav ul {{ list-style: none; margin: 0; padding-left: 1rem;
             font-size: 88%; }}
nav.site-nav ul a {{ padding: .12rem .4rem; }}
nav.site-nav ul li > a {{ margin-left: 1rem; }}
nav.site-nav .navbar {{ margin-bottom: .6rem; font-size: 80%; }}
nav.site-nav .navbar button {{ font-size: 90%; margin-right: .3rem; }}
nav.site-nav a {{ display: block; padding: .25rem .4rem; color: #1f2328;
        text-decoration: none; border-radius: 4px; }}
nav.site-nav a:hover {{ background: #eaeef2; }}
nav.site-nav a.current {{ background: #0066cc; color: #fff; }}
nav.site-nav a small {{ display: block; font-size: 75%; color: #57606a; }}
nav.site-nav a.current small {{ color: #dbe9f7; }}
main {{ margin-left: 18rem; padding: 1.5rem 2.5rem 4rem; max-width: 62rem; }}
h1, h2, h3 {{ line-height: 1.25; }}
h1 {{ color: #0066cc; border-bottom: 1px solid #d0d7de; padding-bottom: .3rem; }}
h2 {{ border-bottom: 1px solid #eaeef2; padding-bottom: .2rem; margin-top: 2rem; }}
a {{ color: #0066cc; }}
code {{ font: 85% ui-monospace, monospace; background: #f6f8fa;
       padding: .1rem .3rem; border-radius: 4px; }}
pre {{ background: #f6f8fa; padding: .8rem 1rem; overflow-x: auto;
      border-radius: 6px; }}
pre code {{ padding: 0; background: none; }}
table {{ border-collapse: collapse; margin: 1rem 0; display: block;
        overflow-x: auto; }}
th, td {{ border: 1px solid #d0d7de; padding: .35rem .7rem; vertical-align: top; }}
th {{ background: #0066cc; color: #fff; text-align: left; }}
tr:nth-child(even) td {{ background: #f8f9fa; }}
blockquote {{ margin: 1rem 0; padding: .2rem 1rem; color: #57606a;
             border-left: 4px solid #d0d7de; }}
footer {{ margin-top: 3rem; font-size: 85%; color: #57606a; }}
.apimenu {{ border: 1px solid #d0d7de; border-radius: 6px; padding: .6rem 1rem;
           margin: 1rem 0 2rem; background: #fbfcfd; font-size: 92%; }}
.apimenu ul {{ list-style: none; padding-left: 1.1rem; margin: .2rem 0; }}
.apimenu > ul {{ padding-left: 0; }}
.apimenu .grp {{ font-size: 80%; color: #57606a; margin-top: .3rem; }}
.apimenu summary {{ cursor: pointer; }}
.apibar {{ margin: .4rem 0; }}
.apibar button {{ margin-right: .4rem; }}
.legend {{ font-size: 85%; color: #57606a; }}
.count {{ font-size: 75%; background: #eaeef2; border-radius: 8px;
         padding: 0 .4rem; color: #57606a; }}
.lock {{ display: inline-block; width: 1.3em; text-align: center;
        border-radius: 4px; font-size: 85%; }}
.lock.fn {{ background: #fff3b0; }}
.lock.obj {{ background: #ffd8a8; }}
section.cls {{ border-top: 2px solid #0066cc; margin-top: 2rem; padding-top: .3rem; }}
.member {{ border-left: 3px solid #eaeef2; padding: .2rem 0 .2rem .8rem;
          margin: .8rem 0; }}
.mhead code {{ font-size: 92%; }}
.value {{ font: 85% ui-monospace, monospace; color: #57606a; }}
.deco {{ font: 85% ui-monospace, monospace; color: #8250df; }}
.src {{ font-size: 75%; margin-left: .4rem; }}
.mro, .over {{ font-size: 88%; color: #57606a; margin: .2rem 0; }}
.section h6 {{ margin: .6rem 0 .2rem; font-size: 85%; color: #57606a; }}
dl {{ margin: .2rem 0; }} dt {{ font-weight: 600; }} dd {{ margin: 0 0 .3rem 1.2rem; }}
dl.inh dt {{ font-weight: normal; color: #57606a; }}
body.hide-private .private {{ display: none; }}
@media (max-width: 50rem) {{
  nav.site-nav {{ position: static; width: auto; border-right: none;
        border-bottom: 1px solid #d0d7de; }}
  main {{ margin-left: 0; padding: 1rem; }}
}}
</style>
<script>
function apiAll(open) {{
  document.querySelectorAll('.apimenu details').forEach(d => d.open = open);
}}
function navAll(open) {{
  document.querySelectorAll('nav.site-nav details').forEach(d => d.open = open);
}}
</script>
</head>
<body>
<nav class="site-nav"><div class="site">{site}</div>
<div class="navbar"><button onclick="navAll(true)">Expand all</button><button onclick="navAll(false)">Collapse all</button></div>
{menu}
</nav>
<main>
{body}
<footer>Generated from <code>{source}</code>. 73 de PE1HVH</footer>
</main>
</body>
</html>
"""
"""HTML page template; fields: title, site, menu, body, source."""

_REDIRECT = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="0; url={target}">
<link rel="canonical" href="{target}"><title>{site}</title></head>
<body><p>This page has moved to <a href="{target}">{target}</a>.</p></body>
</html>
"""
"""Forwarding page template; fields: target, site."""


class BuildError(RuntimeError):
    """A link points to a missing file, or the markdown package is missing."""


@dataclass
class Site:
    """Everything a page needs to know about the site being built."""

    root: Path
    """Repository root."""

    documents: List[Tuple[str, str]]
    """Document ``(source, page)`` pairs, from :func:`pages`."""

    apis: List[Tuple[str, str]]
    """API ``(source, page)`` pairs, from :func:`api_pages`."""

    chirp_source: Optional[Path] = None
    """Path of CHIRP's ``radtel_rt900.py``, or ``None``."""

    chirp_branch: str = CHIRP_BRANCH
    """Branch of the fork for the driver source links."""

    branch: str = "main"
    """Branch of this repository for the tool source links."""


def pages(root: Path = ROOT) -> List[Tuple[str, str]]:
    """List the documents to convert and their page paths, in menu order.

    Args:
        root: Repository root.

    Returns:
        ``(source, page)`` pairs with paths relative to ``root`` and to the
        site, e.g. ``("README.md", "index.html")`` and
        ``("docs/protocol.md", "docs/protocol.html")``.
    """
    sources = [name for _, group in MENU_GROUPS for name in group
               if (root / name).exists()]
    extra = sorted(str(p.relative_to(root)).replace("\\", "/")
                   for p in (root / "docs").glob("*.md"))
    sources += [name for name in extra if name not in sources]
    if (root / "CHANGELOG.md").exists():
        sources.append("CHANGELOG.md")
    return [(name, _page_of(name)) for name in sources]


def api_pages(root: Path = ROOT) -> List[Tuple[str, str]]:
    """List the API pages, in menu order.

    Args:
        root: Repository root.

    Returns:
        ``(source, page)`` pairs: first ``("chirp:radtel_rt900.py",
        DRIVER_PAGE)``, then one per ``tools/*.py``, e.g.
        ``("tools/raw_dump.py", "api/raw_dump.html")``.
    """
    tools = sorted(p.name for p in (root / "tools").glob("*.py"))
    ordered = [n for n in _TOOLS_FIRST if n in tools]
    ordered += [n for n in tools if n not in ordered]
    return ([("chirp:radtel_rt900.py", DRIVER_PAGE)] +
            [(f"tools/{name}", f"api/{name[:-3]}.html") for name in ordered])


_TD = "../docs/technical-design.html"
"""Technical design page, as linked from the API pages."""


def driver_spec(branch: str = CHIRP_BRANCH) -> apidoc.PageSpec:
    """Return what the driver API page shows of ``radtel_rt900.py``.

    Args:
        branch: Branch of the fork for the source links.

    Returns:
        The page spec: the clone protocol functions, the hooks of the base
        class ``RT900BT``, the RT-950 Pro constants and the RT-950 Pro
        classes.
    """
    return apidoc.PageSpec(
        title="API: RT-950 Pro in CHIRP (radtel_rt900.py)",
        source_url=f"{CHIRP_URL}/blob/{branch}/chirp/drivers/radtel_rt900.py",
        intro=("The RT-950 Pro part of CHIRP's ``chirp/drivers/radtel_rt900.py``"
               f" (fork pe1hvh/chirp, branch ``{branch}``). The other radios of"
               " the file are not shown; their members appear under"
               " Inherited where the RT-950 Pro classes use them. The code is"
               " written in CHIRP's style, with short docstrings; the full"
               " description is in the technical design, the memory map and"
               " the protocol document."),
        layers=[
            ("1. Clone protocol",
             "Module functions shared by the RT-900 family. For the RT-950 Pro"
             " they gained the M step, download ranges, a write pause and the"
             " hooks below.",
             ["_enter_programming_mode", "_exit_programming_mode",
              "_read_block", "_write_block", "do_download", "do_upload"],
             [(_TD + "#b3-download-and-upload", "B3. Download and upload"),
              ("../docs/protocol.html", "Clone protocol")]),
            ("2. Hooks in the base class RT900BT",
             "Added to RT900BT for the RT-950 Pro; their defaults keep the"
             " other radios unchanged.",
             ["RT900BT._download_ranges", "RT900BT._write_pause",
              "RT900BT._model_ident", "RT900BT._get_upload_ranges",
              "RT900BT._download_extra", "RT900BT._upload_extra"],
             [(_TD + "#b22-hooks-in-rt900bt", "B2.2 Hooks in RT900BT")]),
            ("3. Constants", "",
             ["RT950PRO_CHANNELS", "RT950PRO_ZONES", "RT950PRO_DTMF",
              "RT950PRO_APRS", "RT950PRO_MEM_FORMAT"],
             [("../docs/memory-map.html", "Memory map"),
              (_TD + "#b31-image", "B3.1 Image")]),
            ("4. RT-950 Pro classes",
             "RT950Pro is the radio; CHIRP shows it through its sub-devices:"
             " RT950ProVhfUhf (all channels), RT950ProZone (one class per zone,"
             " made in RT950Pro.get_sub_devices) and RT950ProFM, RT950ProAM"
             " and RT950ProHF, which combine the RT-920 broadcast and HF lists"
             " with RT950Pro.",
             ["RT950Pro", "RT950ProVhfUhf", "RT950ProZone", "RT950ProFM",
              "RT950ProAM", "RT950ProHF"],
             [(_TD + "#b21-classes", "B2.1 Classes"),
              (_TD + "#b23-zone-tabs", "B2.3 Zone tabs"),
              (_TD + "#b4-channels-and-settings", "B4. Channels and settings")]),
        ])


def tool_spec(source: str, branch: str) -> apidoc.PageSpec:
    """Return the spec of a tool page: the whole module, by its banners.

    Args:
        source: Path of the tool relative to the repository root.
        branch: Branch of this repository for the source links.

    Returns:
        The page spec.
    """
    return apidoc.PageSpec(title=f"API: {source}",
                           source_url=f"{REPO_URL}/blob/{branch}/{source}")


def _page_of(source: str) -> str:
    """Return the page path of a Markdown source.

    Args:
        source: Path relative to the repository root.

    Returns:
        ``index.html`` for ``README.md``, else the source with ``.html``.
    """
    if source == "README.md":
        return "index.html"
    return source[:-3] + ".html"


def _tool_label(name: str, root: Path) -> str:
    """Return the short menu description of a tool.

    Args:
        name: File name, e.g. ``raw_dump.py``.
        root: Repository root.

    Returns:
        The entry in :data:`TOOL_LABELS`, else the first sentence of the
        tool's module docstring (empty if it has none or cannot be read).
    """
    if name in TOOL_LABELS:
        return TOOL_LABELS[name]
    try:
        doc = apidoc.read_source((root / "tools" / name).read_text(
            encoding="utf-8")).module_doc
    except (OSError, SyntaxError):
        return ""
    return doc.split("\n\n")[0].split(". ")[0].strip().rstrip(".")


Outline = List[Tuple[str, str, list]]
"""Contents of a page: ``(text, anchor, children)`` per entry, nested."""


def _outline_html(page: str, here: str, outline: Outline) -> str:
    """Render the contents of a page as nested, collapsible lists.

    Args:
        page: Site path of the page the anchors are on.
        here: Folder of the page the menu is for.
        outline: The page's contents.

    Returns:
        HTML ``<ul>``; empty for an empty outline.
    """
    if not outline:
        return ""
    href = posixpath.relpath(page, here)
    items = []
    for text, anchor, children in outline:
        link = f'<a href="{href}#{html.escape(anchor)}">{html.escape(text)}</a>'
        if children:
            items.append(f"<li><details><summary>{link}</summary>"
                         f"{_outline_html(page, here, children)}</details></li>")
        else:
            items.append(f"<li>{link}</li>")
    return "<ul>" + "".join(items) + "</ul>"


def _menu(current: str, site: "Site",
          outlines: Optional[Dict[str, Outline]] = None) -> str:
    """Return the site menu for one page.

    The groups of :data:`MENU_GROUPS`, then other documents, *Driver API*
    with the driver page, *Tools* with one page per tool (each with a short
    description) and *History* with the changelog. Every group can be
    folded open and closed; the group of the current page is open. A page
    with an outline can be folded open to its chapters (documents) or its
    layers and classes (API pages); the current page is open.

    Args:
        current: Site path of the page the menu is for.
        site: The site being built.
        outlines: Outline per site path; pages without one are plain links.

    Returns:
        HTML of the menu.
    """
    here = posixpath.dirname(current) or "."
    outlines = outlines or {}
    pages_of = dict(site.documents)

    def entry(page: str, name: str, label: str = "") -> str:
        """Return the menu entry of one page.

        Args:
            page: Site path of the page.
            name: Link text.
            label: Optional short description under the link text.

        Returns:
            HTML: a link, or a collapsible block with the page's outline.
        """
        mark = ' class="current"' if page == current else ""
        small = f"<small>{html.escape(label)}</small>" if label else ""
        link = (f'<a href="{posixpath.relpath(page, here)}"{mark}>'
                f'{html.escape(name)}{small}</a>')
        sub = _outline_html(page, here, outlines.get(page, []))
        if not sub:
            return link
        opened = " open" if page == current else ""
        return (f'<details class="entry"{opened}><summary>{link}</summary>'
                f"{sub}</details>")

    def doc(src: str) -> Tuple[str, str]:
        """Return the site path and menu entry of a document.

        Args:
            src: Markdown source path.

        Returns:
            ``(site path, HTML)``.
        """
        page = pages_of[src]
        return page, entry(page, DOC_LABELS.get(src, posixpath.basename(src)[:-3]))

    def group(title: str, entries: List[Tuple[str, str]]) -> str:
        """Return a collapsible group; open when it holds the current page.

        Args:
            title: Group title; empty for entries without a group.
            entries: ``(site path, HTML)`` of the entries.

        Returns:
            HTML; empty when there are no entries.
        """
        if not entries:
            return ""
        body = "\n".join(html_ for _, html_ in entries)
        if not title:
            return body
        opened = " open" if any(page == current for page, _ in entries) else ""
        return (f'<details class="grp"{opened}><summary>{html.escape(title)}'
                f"</summary>{body}</details>")

    parts, listed = [], {"CHANGELOG.md"}
    for title, sources in MENU_GROUPS:
        parts.append(group(title, [doc(src) for src in sources if src in pages_of]))
        listed.update(sources)
    parts.append(group("Other documents", [doc(src) for src, _ in site.documents
                                           if src not in listed]))
    parts.append(group("Driver API", [
        (page, entry(page, "RT-950 Pro in CHIRP",
                     "radtel_rt900.py: classes, methods, inheritance"))
        for src, page in site.apis if src.startswith("chirp:")]))
    parts.append(group("Tools", [
        (page, entry(page, posixpath.basename(src),
                     _tool_label(posixpath.basename(src), site.root)))
        for src, page in site.apis if not src.startswith("chirp:")]))
    if "CHANGELOG.md" in pages_of:
        parts.append(group("History", [doc("CHANGELOG.md")]))
    return "\n".join(part for part in parts if part)


# ===========================================================================
# 2. Conversion
# ===========================================================================

_LINK = re.compile(r'href="([^"#:]+?)(#[^"]*)?"')
"""Relative ``href`` values (no scheme), with an optional anchor."""


def rewrite_links(body: str, source: str, root: Path = ROOT,
                  generated: Sequence[str] = ()) -> Tuple[str, List[str]]:
    """Point relative links at the generated pages and check their targets.

    A link to a ``.md`` file becomes a link to its page, a link to a file in
    :data:`COPIED` a link to its copy, a link to a generated page (e.g.
    ``../api/raw_dump.html``) is kept; other relative links are kept when
    the file exists.

    Args:
        body: HTML of one page.
        source: The page's Markdown source, relative to ``root``.
        root: Repository root.
        generated: Site paths of the generated (API) pages.

    Returns:
        The rewritten HTML and the links whose target does not exist (as
        written in the source).
    """
    folder = posixpath.dirname(source)
    page_folder = posixpath.dirname(_page_of(source))
    broken: List[str] = []

    def fix(match: "re.Match[str]") -> str:
        """Rewrite one ``href``.

        Args:
            match: Match of :data:`_LINK`.

        Returns:
            The new ``href="..."`` text.
        """
        target, anchor = match.group(1), match.group(2) or ""
        resolved = posixpath.normpath(posixpath.join(folder, target))
        if resolved in generated:
            new = resolved
        elif not (root / resolved).exists():
            broken.append(target)
            return match.group(0)
        elif resolved.endswith(".md"):
            new = _page_of(resolved)
        else:
            new = COPIED.get(resolved, resolved)
        rel = posixpath.relpath(new, page_folder or ".")
        return f'href="{html.escape(rel)}{anchor}"'

    return _LINK.sub(fix, body), broken


def _toc_outline(tokens: List[dict], depth: int = 2) -> Outline:
    """Turn Python-Markdown's ``toc_tokens`` into an outline.

    The single top heading (the page title) is skipped; ``depth`` levels
    below it are kept.

    Args:
        tokens: ``Markdown.toc_tokens`` of a converted document.
        depth: Number of heading levels to keep.

    Returns:
        The outline.
    """
    if len(tokens) == 1 and tokens[0]["level"] == 1:
        tokens = tokens[0]["children"]
    if depth <= 0:
        return []
    return [(html.unescape(t["name"]), t["id"], _toc_outline(t["children"], depth - 1)
             if t["children"] else []) for t in tokens]


def convert(source: str, root: Path = ROOT,
            generated: Sequence[str] = ()) -> Tuple[str, str, Outline, List[str]]:
    """Convert one Markdown document to the body of its page.

    Args:
        source: Markdown source, relative to ``root``.
        root: Repository root.
        generated: Site paths of the generated (API) pages, for links.

    Returns:
        ``(title, body HTML, outline, broken links)``.

    Raises:
        BuildError: If the ``markdown`` package is not installed.
    """
    if markdown is None:
        raise BuildError("The markdown package is missing: pip install markdown")
    text = (root / source).read_text(encoding="utf-8")
    converter = markdown.Markdown(extensions=["tables", "fenced_code", "toc"])
    body = converter.convert(text)
    body, broken = rewrite_links(body, source, root, generated)
    match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    title = match.group(1).strip() if match else source
    # toc_tokens is set on the instance by the toc extension at run time
    tokens = converter.toc_tokens  # pylint: disable=no-member
    return title, body, _toc_outline(tokens), broken


def render_page(source: str, all_pages: Sequence[Tuple[str, str]],
                root: Path = ROOT,
                apis: Sequence[Tuple[str, str]] = ()) -> Tuple[str, List[str]]:
    """Convert one Markdown document to a complete HTML page.

    The menu shows only this page's own outline; :func:`build` gives every
    page the outlines of all pages.

    Args:
        source: Markdown source, relative to ``root``.
        all_pages: All document ``(source, page)`` pairs, for the menu.
        root: Repository root.
        apis: All API ``(source, page)`` pairs, for the menu and links.

    Returns:
        The page HTML and its broken links.

    Raises:
        BuildError: If the ``markdown`` package is not installed.
    """
    title, body, outline, broken = convert(source, root, [p for _, p in apis])
    page = _page_of(source)
    menu = _menu(page, Site(root, list(all_pages), list(apis)), {page: outline})
    return _page(title, menu, body, source), broken


def _page(title: str, menu: str, body: str, source: str) -> str:
    """Fill the page template.

    Args:
        title: Page title (plain text).
        menu: Menu HTML.
        body: Body HTML.
        source: Source path shown in the footer.

    Returns:
        The complete page.
    """
    return _TEMPLATE.format(title=html.escape(title), site=TITLE, menu=menu,
                            body=body, source=html.escape(source))


def _api_body(source: str, site: Site) -> Tuple[str, str, str, Outline]:
    """Render the body of one API page.

    Args:
        source: ``chirp:radtel_rt900.py`` or a tool path.
        site: The site being built.

    Returns:
        ``(title, body HTML, shown source path, outline)``.

    Raises:
        OSError: If a source file cannot be read.
        SyntaxError: If a source file cannot be parsed.
        KeyError: If the driver no longer has an object the spec names.
    """
    if source.startswith("chirp:"):
        spec = driver_spec(site.chirp_branch)
        shown = "chirp/drivers/radtel_rt900.py"
        if site.chirp_source is None:
            body = (f"<h1>{html.escape(spec.title)}</h1><p>This site was built"
                    " without the CHIRP source (<code>--chirp-source</code>);"
                    " see the published site.</p>")
            return "API: radtel_rt900.py", body, shown, []
        text = site.chirp_source.read_text(encoding="utf-8")
    else:
        spec = tool_spec(source, site.branch)
        shown = source
        text = (site.root / source).read_text(encoding="utf-8")
    return ("API: " + posixpath.basename(shown), apidoc.render_api(text, spec),
            shown, apidoc.outline(text, spec))


# ===========================================================================
# 3. Build
# ===========================================================================


def _render_all(site: Site) -> List[Tuple[str, str]]:
    """Render every document and API page, with the full menu.

    Args:
        site: The site being built.

    Returns:
        ``(site path, HTML)`` pairs.

    Raises:
        BuildError: If a link points to a missing file (all are listed) or
            the ``markdown`` package is missing.
        OSError: If a file cannot be read.
        SyntaxError: If a source file cannot be parsed.
        KeyError: If the driver no longer has an object the spec names.
    """
    bodies, outlines, problems = [], {}, []
    generated = [p for _, p in site.apis]
    for source, page in site.documents:
        title, body, outline, broken = convert(source, site.root, generated)
        bodies.append((page, title, body, source))
        outlines[page] = outline
        problems += [f"{source}: {link}" for link in broken]
    if problems:
        raise BuildError("Broken links:\n  " + "\n  ".join(problems))
    for source, page in site.apis:
        title, body, shown, outline = _api_body(source, site)
        bodies.append((page, title, body, shown))
        outlines[page] = outline
    return [(page, _page(title, _menu(page, site, outlines), body, shown))
            for page, title, body, shown in bodies]


def build(out: Path, root: Path = ROOT, chirp_source: Optional[Path] = None,
          chirp_branch: str = CHIRP_BRANCH, branch: str = "main") -> List[str]:
    """Write the whole site to ``out``.

    ``out`` is emptied first. Writes every document page of :func:`pages`,
    every API page of :func:`api_pages`, the files of :data:`COPIED` and the
    forwarding pages of :data:`REDIRECTS`.

    Args:
        out: Output directory.
        root: Repository root.
        chirp_source: Path of CHIRP's ``radtel_rt900.py``; ``None`` writes a
            driver page that says the source was not given.
        chirp_branch: Branch of the fork for the driver source links.
        branch: Branch of this repository for the tool source links.

    Returns:
        The site paths that were written.

    Raises:
        BuildError: If a link points to a missing file (all are listed) or
            the ``markdown`` package is missing.
        OSError: If a file cannot be read or written.
        SyntaxError: If a source file cannot be parsed.
        KeyError: If the driver no longer has an object the spec names.
    """
    site = Site(root, pages(root), api_pages(root), chirp_source,
                chirp_branch, branch)
    rendered = _render_all(site)
    if out.exists():
        shutil.rmtree(out)
    written = []
    for page, page_html in rendered:
        (out / page).parent.mkdir(parents=True, exist_ok=True)
        (out / page).write_text(page_html, encoding="utf-8")
        written.append(page)
    for src, dst in COPIED.items():
        shutil.copyfile(root / src, out / dst)
        written.append(dst)
    for old, target in REDIRECTS.items():
        (out / old).write_text(_REDIRECT.format(target=target, site=TITLE),
                               encoding="utf-8")
        written.append(old)
    return written


# ===========================================================================
# 4. Command line
# ===========================================================================


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Build the site and print what was written.

    Args:
        argv: Arguments without the program name; ``None`` uses
            ``sys.argv[1:]``.

    Returns:
        0 on success, 1 on a broken link, a missing package, a file error or
        a driver source that does not match the page spec.
    """
    parser = argparse.ArgumentParser(description="Build the documentation website.")
    parser.add_argument("out", nargs="?", default="site",
                        help="output directory (default: site)")
    parser.add_argument("--chirp-source", default=os.environ.get("CHIRP_SOURCE"),
                        help="path of CHIRP's chirp/drivers/radtel_rt900.py "
                             "(default: $CHIRP_SOURCE)")
    parser.add_argument("--chirp-branch", default=CHIRP_BRANCH,
                        help=f"branch of the fork for source links (default: {CHIRP_BRANCH})")
    parser.add_argument("--branch", default=os.environ.get("DOCS_BRANCH", "main"),
                        help="branch of this repository for source links "
                             "(default: $DOCS_BRANCH or main)")
    args = parser.parse_args(argv)
    try:
        written = build(Path(args.out),
                        chirp_source=Path(args.chirp_source) if args.chirp_source else None,
                        chirp_branch=args.chirp_branch, branch=args.branch)
    except (BuildError, OSError, SyntaxError, KeyError) as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {len(written)} files to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
