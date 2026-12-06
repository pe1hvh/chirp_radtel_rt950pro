#!/usr/bin/env python3
"""Build the documentation website from the Markdown documents.

Converts ``README.md`` (as ``index.html``), ``CHANGELOG.md`` and every
``docs/*.md`` to HTML pages with one shared menu, and writes them to the
output directory (default ``site``). Links between the documents are
rewritten from ``.md`` to ``.html``; the build stops when a link points to a
file that does not exist.

Structure:

1. Pages: which documents become which pages, and the page template.
2. Conversion: Markdown to HTML, link rewriting and link check.
3. Command line: argument parsing and ``main``.

Usage (from the repository root; needs ``pip install markdown``):

    python3 docs/build.py            # writes ./site
    python3 docs/build.py out        # writes ./out

The old address of the generated API documentation,
``radtel_rt950pro.html``, becomes a page that forwards to ``index.html``,
so existing links keep working.
"""

import argparse
import html
import posixpath
import re
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

try:
    import markdown
except ImportError:  # the module can be imported (and tested) without it
    markdown = None  # pylint: disable=invalid-name

__all__ = [
    "ROOT",
    "TITLE",
    "BuildError",
    "pages",
    "rewrite_links",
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

REDIRECTS: Dict[str, str] = {"radtel_rt950pro.html": "index.html"}
"""Old page addresses and the page they forward to."""

COPIED: Dict[str, str] = {"LICENSE": "LICENSE.txt"}
"""Repository files copied unchanged, as ``source: target`` (paths relative
to the repository root and the site)."""

_FIRST = ("README.md", "docs/chirp-driver.md", "docs/memory-map.md",
          "docs/protocol.md", "docs/status.md")
"""Documents in menu order; other ``docs/*.md`` follow alphabetically and
``CHANGELOG.md`` comes last."""

_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | {site}</title>
<style>
body {{ margin: 0; font: 16px/1.55 system-ui, sans-serif; color: #1f2328; }}
nav {{ position: fixed; top: 0; left: 0; bottom: 0; width: 15rem;
      padding: 1.2rem; background: #f6f8fa; border-right: 1px solid #d0d7de;
      overflow-y: auto; box-sizing: border-box; }}
nav .site {{ font-weight: 600; margin-bottom: 1rem; color: #0066cc; }}
nav a {{ display: block; padding: .25rem .4rem; color: #1f2328;
        text-decoration: none; border-radius: 4px; }}
nav a:hover {{ background: #eaeef2; }}
nav a.current {{ background: #0066cc; color: #fff; }}
main {{ margin-left: 15rem; padding: 1.5rem 2.5rem 4rem; max-width: 60rem; }}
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
@media (max-width: 50rem) {{
  nav {{ position: static; width: auto; border-right: none;
        border-bottom: 1px solid #d0d7de; }}
  main {{ margin-left: 0; padding: 1rem; }}
}}
</style>
</head>
<body>
<nav><div class="site">{site}</div>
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


def pages(root: Path = ROOT) -> List[Tuple[str, str]]:
    """List the documents to convert and their page paths, in menu order.

    Args:
        root: Repository root.

    Returns:
        ``(source, page)`` pairs with paths relative to ``root`` and to the
        site, e.g. ``("README.md", "index.html")`` and
        ``("docs/protocol.md", "docs/protocol.html")``.
    """
    sources = [name for name in _FIRST if (root / name).exists()]
    extra = sorted(str(p.relative_to(root)).replace("\\", "/")
                   for p in (root / "docs").glob("*.md"))
    sources += [name for name in extra if name not in sources]
    if (root / "CHANGELOG.md").exists():
        sources.append("CHANGELOG.md")
    return [(name, _page_of(name)) for name in sources]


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


# ===========================================================================
# 2. Conversion
# ===========================================================================

_LINK = re.compile(r'href="([^"#:]+?)(#[^"]*)?"')
"""Relative ``href`` values (no scheme), with an optional anchor."""


def rewrite_links(body: str, source: str, root: Path = ROOT) -> Tuple[str, List[str]]:
    """Point relative links at the generated pages and check their targets.

    A link to a ``.md`` file becomes a link to its page, a link to a file in
    :data:`COPIED` a link to its copy; other relative links are kept.

    Args:
        body: HTML of one page.
        source: The page's Markdown source, relative to ``root``.
        root: Repository root.

    Returns:
        The rewritten HTML and the links whose target file does not exist
        (as written in the source).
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
        if not (root / resolved).exists():
            broken.append(target)
            return match.group(0)
        if resolved.endswith(".md"):
            new = _page_of(resolved)
        else:
            new = COPIED.get(resolved, resolved)
        rel = posixpath.relpath(new, page_folder or ".")
        return f'href="{html.escape(rel)}{anchor}"'

    return _LINK.sub(fix, body), broken


def render_page(source: str, all_pages: Sequence[Tuple[str, str]],
                root: Path = ROOT) -> Tuple[str, List[str]]:
    """Convert one Markdown document to a complete HTML page.

    Args:
        source: Markdown source, relative to ``root``.
        all_pages: All ``(source, page)`` pairs, for the menu.
        root: Repository root.

    Returns:
        The page HTML and its broken links.

    Raises:
        BuildError: If the ``markdown`` package is not installed.
    """
    if markdown is None:
        raise BuildError("The markdown package is missing: pip install markdown")
    text = (root / source).read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "toc"])
    body, broken = rewrite_links(body, source, root)
    match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    title = match.group(1).strip() if match else source
    here = posixpath.dirname(_page_of(source)) or "."
    menu = []
    for other, page in all_pages:
        name = "Home" if other == "README.md" else posixpath.basename(other)[:-3]
        current = ' class="current"' if other == source else ""
        menu.append(f'<a href="{posixpath.relpath(page, here)}"{current}>'
                    f'{html.escape(name)}</a>')
    page_html = _TEMPLATE.format(title=html.escape(title), site=TITLE,
                                 menu="\n".join(menu), body=body,
                                 source=html.escape(source))
    return page_html, broken


def build(out: Path, root: Path = ROOT) -> List[str]:
    """Write the whole site to ``out``.

    ``out`` is emptied first. Writes every page of :func:`pages`, the files
    of :data:`COPIED` and the forwarding pages of :data:`REDIRECTS`.

    Args:
        out: Output directory.
        root: Repository root.

    Returns:
        The site paths that were written.

    Raises:
        BuildError: If a link points to a missing file (all are listed) or
            the ``markdown`` package is missing.
        OSError: If a file cannot be read or written.
    """
    all_pages = pages(root)
    rendered = []
    problems = []
    for source, page in all_pages:
        page_html, broken = render_page(source, all_pages, root)
        rendered.append((page, page_html))
        problems += [f"{source}: {link}" for link in broken]
    if problems:
        raise BuildError("Broken links:\n  " + "\n  ".join(problems))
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
# 3. Command line
# ===========================================================================


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Build the site and print what was written.

    Args:
        argv: Arguments without the program name; ``None`` uses
            ``sys.argv[1:]``.

    Returns:
        0 on success, 1 on a broken link, a missing package or a file error.
    """
    parser = argparse.ArgumentParser(description="Build the documentation website.")
    parser.add_argument("out", nargs="?", default="site", help="output directory (default: site)")
    args = parser.parse_args(argv)
    try:
        written = build(Path(args.out))
    except (BuildError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"Wrote {len(written)} files to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
