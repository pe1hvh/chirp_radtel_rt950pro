#!/usr/bin/env python3
# The four parts (model, reading, inheritance, rendering) form one generator
# and share private helpers; splitting the file would only scatter them.
# pylint: disable=too-many-lines
"""Generate API reference pages from Python source, without importing it.

Used by ``docs/build.py``. The source is read with :mod:`ast` and
:mod:`tokenize`, so neither CHIRP nor pyserial is needed to build the site.

Structure:

1. Model: the objects found in the source (classes, methods, functions,
   constants) and the layers they belong to.
2. Reading: parse a source file into the model, including ``#`` comments,
   attribute docstrings and the banner comments that mark layers.
3. Inheritance: bases, the method resolution order within the file,
   overridden and inherited members.
4. Rendering: docstrings to HTML and the page body with its own contents
   menu (locks for public and private, counts, Expand/Collapse/Hide
   private).

What a page shows is chosen by a :class:`PageSpec`: a whole module (the
tools), or a selection from a large module (the RT-950 Pro part of CHIRP's
``radtel_rt900.py``).

Description of a constant or field, in order of preference: its attribute
docstring (a string right after the assignment), the ``#`` comment at the
end of its line, or the ``#`` comment lines directly above it.
"""

import ast
import html
import io
import re
import tokenize
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

__all__ = [
    "Member",
    "ClassDoc",
    "Layer",
    "PageSpec",
    "SourceFile",
    "read_source",
    "mro",
    "docstring_html",
    "render_api",
    "outline",
]

# ===========================================================================
# 1. Model
# ===========================================================================

_BANNER_RULE = re.compile(r"^#\s*={10,}\s*$")
"""A banner line: ``#`` followed by at least ten ``=``."""

_BANNER_TITLE = re.compile(r"^#\s*(\d+)\.\s+(.+?)\s*$")
"""The title line of a banner, e.g. ``# 2. Link``."""

_VALUE_LIMIT = 90
"""Longest value text shown for a constant; longer values are cut."""


@dataclass
class Member:
    """A function, method or constant (module level or in a class)."""

    name: str
    """Name as in the source."""

    kind: str
    """``"function"``, ``"method"`` or ``"constant"``."""

    line: int
    """Line number (1-based) of the definition."""

    doc: str = ""
    """Docstring, or for a constant its description (see module docstring)."""

    signature: str = ""
    """Arguments of a function or method, e.g. ``(self, number)``."""

    value: str = ""
    """Source text of a constant's value, cut at :data:`_VALUE_LIMIT`."""

    decorators: List[str] = field(default_factory=list)
    """Decorator names, e.g. ``["staticmethod"]``."""

    @property
    def public(self) -> bool:
        """True for names without a leading underscore, and for dunders."""
        return not self.name.startswith("_") or (
            self.name.startswith("__") and self.name.endswith("__"))


@dataclass
class ClassDoc:
    """A class with its bases and its own members."""

    name: str
    """Class name."""

    line: int
    """Line number of the ``class`` statement."""

    bases: List[str]
    """Base classes as written in the source, e.g. ``["RT920FM", "RT950Pro"]``."""

    doc: str = ""
    """Class docstring."""

    members: List[Member] = field(default_factory=list)
    """Constants and methods defined in the class body, in source order."""

    @property
    def public(self) -> bool:
        """True when the name has no leading underscore."""
        return not self.name.startswith("_")

    def member(self, name: str) -> Optional[Member]:
        """Return the member called ``name``.

        Args:
            name: Member name.

        Returns:
            The member, or ``None`` when the class does not define it.
        """
        for item in self.members:
            if item.name == name:
                return item
        return None


@dataclass
class Layer:
    """A titled group of module-level objects (a banner section)."""

    title: str
    """Title, e.g. ``"2. Link"``."""

    intro: str = ""
    """Optional text shown under the title."""

    see: List[Tuple[str, str]] = field(default_factory=list)
    """Links shown under the title as ``(href, text)``, e.g. to the chapter
    of the design that describes this layer."""

    classes: List[ClassDoc] = field(default_factory=list)
    """Classes in this layer, in source order."""

    functions: List[Member] = field(default_factory=list)
    """Module-level functions in this layer."""

    constants: List[Member] = field(default_factory=list)
    """Module-level constants in this layer."""


@dataclass
class PageSpec:
    """What one API page shows.

    With :attr:`layers` empty the whole module is shown, grouped by its
    banners. Otherwise only the listed objects are shown, in the given
    layers.
    """

    title: str
    """Page title, e.g. ``"API: tools/rt950link.py"``."""

    source_url: str
    """URL of the source file; ``#L<n>`` is added for line links."""

    intro: str = ""
    """Text shown at the top; empty uses the module docstring."""

    layers: List[Tuple] = field(default_factory=list)
    """Selection as ``(title, intro, names)`` or ``(title, intro, names,
    see)``. A name is a module-level function, class or constant, or
    ``Class.member`` for single members of a class that is otherwise not
    shown; ``see`` is a list of ``(href, text)`` links (:attr:`Layer.see`)."""


# ===========================================================================
# 2. Reading
# ===========================================================================


@dataclass
class SourceFile:
    """A parsed source file."""

    module_doc: str
    """Module docstring."""

    classes: Dict[str, ClassDoc]
    """All classes by name (module level only)."""

    functions: Dict[str, Member]
    """Module-level functions by name."""

    constants: Dict[str, Member]
    """Module-level constants by name."""

    banners: List[Tuple[int, str]]
    """``(line, title)`` of every banner, in source order."""


def _comments(source: str) -> Dict[int, str]:
    """Return every ``#`` comment by line number.

    Args:
        source: Python source text.

    Returns:
        Comment text without ``#`` and surrounding spaces, by line.
    """
    found = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.COMMENT:
                found[tok.start[0]] = tok.string.lstrip("#").strip()
    except (tokenize.TokenError, IndentationError):
        pass
    return found


def _describe(node: ast.stmt, body: Sequence[ast.stmt], lines: List[str],
              comments: Dict[int, str]) -> str:
    """Return the description of an assignment.

    Args:
        node: The assignment.
        body: The statement list that holds it.
        lines: Source lines.
        comments: Comments by line number.

    Returns:
        The attribute docstring, else the comment at the end of its line(s),
        else the comment lines directly above it; empty if there is none.
    """
    index = body.index(node)
    if index + 1 < len(body):
        nxt = body[index + 1]
        if isinstance(nxt, ast.Expr) and isinstance(nxt.value, ast.Constant) \
                and isinstance(nxt.value.value, str):
            return nxt.value.value
    end = node.end_lineno or node.lineno
    trailing = [comments[n] for n in range(node.lineno, end + 1)
                if n in comments and not lines[n - 1].lstrip().startswith("#")]
    if trailing:
        return " ".join(trailing)
    above = []
    number = node.lineno - 1
    while number >= 1 and lines[number - 1].lstrip().startswith("#") \
            and not _BANNER_RULE.match(lines[number - 1].strip()):
        above.insert(0, comments.get(number, ""))
        number -= 1
    return " ".join(text for text in above if text)


def _value_text(node: ast.AST, source: str) -> str:
    """Return the source text of a value, on one line and cut if long.

    Args:
        node: The value expression.
        source: Python source text.

    Returns:
        The text; long values end with ``…``.
    """
    text = ast.get_source_segment(source, node) or ast.unparse(node)
    text = " ".join(text.split())
    return text if len(text) <= _VALUE_LIMIT else text[:_VALUE_LIMIT - 1] + "…"


def _function(node: ast.AST, kind: str) -> Member:
    """Return the member for a function or method definition.

    Args:
        node: ``ast.FunctionDef`` or ``ast.AsyncFunctionDef``.
        kind: ``"function"`` or ``"method"``.

    Returns:
        The member with signature, decorators and docstring.
    """
    return Member(
        name=node.name, kind=kind, line=node.lineno,
        doc=ast.get_docstring(node) or "",
        signature="(" + ast.unparse(node.args) + ")",
        decorators=[ast.unparse(d) for d in node.decorator_list])


def _constants(body: Sequence[ast.stmt], source: str, lines: List[str],
               comments: Dict[int, str]) -> List[Member]:
    """Return the constants assigned in a statement list.

    Args:
        body: Module or class body.
        source: Python source text.
        lines: Source lines.
        comments: Comments by line number.

    Returns:
        One member per assigned name, in source order.
    """
    found = []
    for node in body:
        if isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            value = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            targets, value = [node.target.id], node.value
        else:
            continue
        for name in targets:
            found.append(Member(
                name=name, kind="constant", line=node.lineno,
                doc=_describe(node, body, lines, comments),
                value=_value_text(value, source) if value is not None else ""))
    return found


def read_source(source: str) -> SourceFile:
    """Parse Python source into a :class:`SourceFile`.

    Args:
        source: Python source text.

    Returns:
        The module docstring, classes, functions, constants and banners.

    Raises:
        SyntaxError: If the source cannot be parsed.
    """
    tree = ast.parse(source)
    lines = source.splitlines()
    comments = _comments(source)
    classes, functions = {}, {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions[node.name] = _function(node, "function")
        elif isinstance(node, ast.ClassDef):
            cls = ClassDoc(name=node.name, line=node.lineno,
                           bases=[ast.unparse(b) for b in node.bases],
                           doc=ast.get_docstring(node) or "")
            members = _constants(node.body, source, lines, comments)
            members += [_function(n, "method") for n in node.body
                        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            cls.members = sorted(members, key=lambda m: m.line)
            classes[node.name] = cls
    constants = {m.name: m for m in _constants(tree.body, source, lines, comments)}
    banners = []
    for number in range(len(lines) - 2):
        if _BANNER_RULE.match(lines[number].strip()) and \
                _BANNER_RULE.match(lines[number + 2].strip()):
            title = _BANNER_TITLE.match(lines[number + 1].strip())
            if title:
                banners.append((number + 2, f"{title.group(1)}. {title.group(2)}"))
    return SourceFile(ast.get_docstring(tree) or "", classes, functions,
                      constants, banners)


# ===========================================================================
# 3. Inheritance
# ===========================================================================


def mro(name: str, classes: Dict[str, ClassDoc]) -> List[str]:
    """Return the method resolution order of a class, as Python computes it.

    Bases that are not defined in the same file (e.g.
    ``chirp_common.CloneModeRadio``) are kept as leaves.

    Args:
        name: Class name.
        classes: All classes of the file.

    Returns:
        Class names, starting with ``name``.

    Raises:
        ValueError: If no consistent order exists (as Python would refuse).
    """
    if name not in classes:
        return [name]
    seqs = [mro(base, classes) for base in classes[name].bases]
    seqs.append(list(classes[name].bases))
    result = [name]
    seqs = [list(seq) for seq in seqs if seq]
    while seqs:
        for seq in seqs:
            head = seq[0]
            if not any(head in other[1:] for other in seqs):
                break
        else:
            raise ValueError(f"Inconsistent class hierarchy for {name}")
        result.append(head)
        seqs = [[x for x in seq if x != head] for seq in seqs]
        seqs = [seq for seq in seqs if seq]
    return result


def _overrides(cls: ClassDoc, member: Member,
               classes: Dict[str, ClassDoc]) -> Optional[str]:
    """Return the class whose member ``member`` overrides.

    Args:
        cls: The class that defines the member.
        member: The member.
        classes: All classes of the file.

    Returns:
        The first class after ``cls`` in its MRO that defines the same
        name, or ``None``.
    """
    for base in mro(cls.name, classes)[1:]:
        if base in classes and classes[base].member(member.name):
            return base
    return None


def _inherited(cls: ClassDoc, classes: Dict[str, ClassDoc]) -> List[Tuple[str, List[Member]]]:
    """Return the members a class takes over from its bases in this file.

    Args:
        cls: The class.
        classes: All classes of the file.

    Returns:
        ``(base class, members)`` in MRO order; each name appears once, at
        the class it is taken from, and names the class defines itself are
        left out.
    """
    seen = {m.name for m in cls.members}
    result = []
    for base in mro(cls.name, classes)[1:]:
        if base not in classes:
            continue
        taken = [m for m in classes[base].members if m.name not in seen]
        seen.update(m.name for m in classes[base].members)
        if taken:
            result.append((base, taken))
    return result


# ===========================================================================
# 4. Rendering
# ===========================================================================

_SECTION = re.compile(r"^(Args|Arguments|Returns|Yields|Raises|Warning|Warnings|"
                      r"Note|Notes|Example|Examples|Attributes):\s*$")
"""Google docstring section header."""

_ITEM = re.compile(r"^([\w.*]+(?:\s*\([^)]*\))?):\s*(.*)$")
"""An item line in an Args/Raises section: ``name: text``."""


def _inline(text: str) -> str:
    """Escape text and mark ``code`` and ``:role:`target``` as code.

    Args:
        text: Plain docstring text.

    Returns:
        HTML.
    """
    text = html.escape(text)
    text = re.sub(r":\w+:`~?([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"``([^`]+)``", r"<code>\1</code>", text)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


_LIST_ITEM = re.compile(r"^(?:(\d+)\.|[-*])\s+(.*)$")
"""A list item at the start of a line: ``1. text`` or ``- text``."""


def _paragraphs(lines: List[str]) -> str:
    """Render free text: paragraphs, lists and indented blocks.

    Args:
        lines: Docstring lines without common indentation.

    Returns:
        HTML.
    """
    out, para, block, items = [], [], [], []

    def flush() -> None:
        """Close the open paragraph, list and indented block."""
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()
        if items:
            tag = "ol" if items[0][0] else "ul"
            out.append(f"<{tag}>" + "".join(
                "<li>" + _inline(" ".join(text)) + "</li>" for _, text in items)
                + f"</{tag}>")
            items.clear()
        if block:
            text = "\n".join(block)
            indent = min(len(x) - len(x.lstrip()) for x in block if x.strip())
            text = "\n".join(x[indent:] for x in block)
            out.append("<pre><code>" + html.escape(text.strip("\n")) + "</code></pre>")
            block.clear()

    for line in lines:
        if not line.strip():
            if block:
                block.append("")
            else:
                flush()
        elif _LIST_ITEM.match(line):
            if para or block or (items and items[0][0] != bool(
                    _LIST_ITEM.match(line).group(1))):
                flush()
            marker = _LIST_ITEM.match(line)
            items.append((bool(marker.group(1)), [marker.group(2)]))
        elif items and line.startswith(" "):
            items[-1][1].append(line.strip())
        elif line.startswith((" ", "\t")) and not re.match(r"^\s+[-*] ", line) \
                and (block or not para):
            if para:
                flush()
            block.append(line)
        else:
            if block:
                flush()
            para.append(line.strip())
    flush()
    return "\n".join(out)


def docstring_html(doc: str) -> str:
    """Render a Google-style (or plain) docstring as HTML.

    ``Args:`` and ``Raises:`` items become a definition list, the other
    sections a titled block; text outside sections becomes paragraphs, and
    indented lines a code block.

    Args:
        doc: The docstring, as returned by :func:`ast.get_docstring`.

    Returns:
        HTML; empty for an empty docstring.
    """
    if not doc.strip():
        return ""
    lines = doc.expandtabs().splitlines()
    parts, free, section, items = [], [], None, []

    def close_section() -> None:
        """Render the open section and reset it."""
        if section is None:
            return
        body = []
        if section in ("Args", "Arguments", "Raises", "Attributes"):
            for name, text in items:
                body.append(f"<dt><code>{html.escape(name)}</code></dt>"
                            f"<dd>{_inline(' '.join(t for t in text if t))}</dd>")
            content = "<dl>" + "".join(body) + "</dl>"
        else:
            content = _paragraphs([t for _, text in items for t in text])
        parts.append(f'<div class="section"><h6>{section}</h6>{content}</div>')

    for line in lines:
        header = _SECTION.match(line.strip()) if not line.startswith(" ") else None
        if header:
            if section is None:
                parts.append(_paragraphs(free))
                free = []
            close_section()
            section, items = header.group(1), []
            continue
        if section is None:
            free.append(line)
            continue
        stripped = line.strip()
        item = _ITEM.match(stripped)
        indent = len(line) - len(line.lstrip())
        if section in ("Args", "Arguments", "Raises", "Attributes") and item \
                and indent <= 4:
            items.append((item.group(1), [item.group(2)]))
        elif items:
            items[-1][1].append(stripped if section in
                                ("Args", "Arguments", "Raises", "Attributes") else line[4:])
        else:
            items.append(("", [line[4:] if line.startswith("    ") else stripped]))
    if section is None:
        parts.append(_paragraphs(free))
    close_section()
    return "\n".join(p for p in parts if p)


def _lock(public: bool, kind: str) -> str:
    """Return the lock badge of an object.

    Args:
        public: True for an open lock, False for a closed one.
        kind: ``"function"``/``"method"`` (yellow) or ``"class"``/
            ``"constant"`` (orange).

    Returns:
        HTML ``<span>``.
    """
    colour = "fn" if kind in ("function", "method") else "obj"
    title = "public" if public else "private"
    icon = "&#128275;" if public else "&#128274;"
    return f'<span class="lock {colour}" title="{title}">{icon}</span>'


def _anchor(*parts: str) -> str:
    """Return an HTML id for an object.

    Args:
        *parts: Class and member names.

    Returns:
        The names joined with dots.
    """
    return ".".join(parts)


def _member_html(member: Member, prefix: str, url: str, note: str = "") -> str:
    """Render one function, method or constant.

    Args:
        member: The member.
        prefix: Class name for members of a class, else empty.
        url: Source URL (``#L<n>`` is added).
        note: Extra HTML after the heading, e.g. what it overrides.

    Returns:
        HTML ``<div>``.
    """
    ident = _anchor(prefix, member.name) if prefix else member.name
    privacy = "" if member.public else " private"
    deco = "".join(f'<span class="deco">@{html.escape(d)}</span> '
                   for d in member.decorators)
    if member.kind == "constant":
        head = (f"<code>{html.escape(member.name)}</code>"
                + (f' <span class="value">= {html.escape(member.value)}</span>'
                   if member.value else ""))
    else:
        head = (f"{deco}<code>{html.escape(member.name)}"
                f"{html.escape(member.signature)}</code>")
    return (f'<div class="member{privacy}" id="{html.escape(ident)}">'
            f'<div class="mhead">{_lock(member.public, member.kind)} {head} '
            f'<a class="src" href="{url}#L{member.line}">source</a></div>'
            f'{note}<div class="mdoc">{docstring_html(member.doc)}</div></div>')


def _override_note(cls: ClassDoc, member: Member, src: SourceFile,
                   shown: Set[str]) -> str:
    """Return the "Overrides" line of a member, or an empty string.

    Args:
        cls: The class that defines the member.
        member: The member.
        src: The parsed file.
        shown: Classes rendered in full on the page (linked).

    Returns:
        HTML ``<p>``, or ``""`` when the member overrides nothing.
    """
    base = _overrides(cls, member, src.classes)
    if not base:
        return ""
    target = (f'<a href="#{_anchor(base, member.name)}">{base}</a>'
              if base in shown else base)
    return f'<p class="over">Overrides {target}.{html.escape(member.name)}</p>'


def _inherited_html(cls: ClassDoc, src: SourceFile, url: str) -> str:
    """Return the *Inherited* block of a class.

    Args:
        cls: The class.
        src: The parsed file.
        url: Source URL (``#L<n>`` is added).

    Returns:
        HTML, or ``""`` when the class takes nothing over from this file.
    """
    rows = []
    for base, taken in _inherited(cls, src.classes):
        names = ", ".join(
            f'<a href="{url}#L{m.line}"><code>{html.escape(m.name)}</code></a>'
            for m in sorted(taken, key=lambda m: m.name))
        rows.append(f"<dt>from {html.escape(base)}</dt><dd>{names}</dd>")
    return ('<h4>Inherited</h4><dl class="inh">' + "".join(rows) + "</dl>"
            if rows else "")


def _class_html(cls: ClassDoc, src: SourceFile, url: str, shown: Set[str],
                only: Optional[List[str]] = None) -> str:
    """Render a class: bases, MRO, own members and inherited members.

    Args:
        cls: The class.
        src: The parsed file (for inheritance).
        url: Source URL.
        shown: Classes rendered in full on the page (linked).
        only: When given, show only these members and no inheritance.

    Returns:
        HTML ``<section>``.
    """
    privacy = "" if cls.public else " private"
    out = [f'<section class="cls{privacy}" id="{html.escape(cls.name)}">',
           f'<h3>{_lock(cls.public, "class")} class <code>{html.escape(cls.name)}'
           f'({html.escape(", ".join(cls.bases))})</code> '
           f'<a class="src" href="{url}#L{cls.line}">source</a></h3>']
    if only is None:
        links = [f'<a href="#{c}">{c}</a>' if c in shown else html.escape(c)
                 for c in mro(cls.name, src.classes)]
        out.append(f'<p class="mro">Method resolution order: {" → ".join(links)}</p>')
    out.append(f'<div class="mdoc">{docstring_html(cls.doc)}</div>')
    for title, group in _grouped(cls, only):
        out.append(f"<h4>{title}</h4>")
        out += [_member_html(m, cls.name, url,
                             "" if only is not None else
                             _override_note(cls, m, src, shown))
                for m in group]
    if only is None:
        out.append(_inherited_html(cls, src, url))
    out.append("</section>")
    return "\n".join(out)


def _grouped(cls: ClassDoc, only: Optional[List[str]] = None
             ) -> List[Tuple[str, List[Member]]]:
    """Return a class's members as titled groups, public first.

    Args:
        cls: The class.
        only: When given, only these member names.

    Returns:
        ``("Constants", members)`` and ``("Methods", members)``, each left
        out when empty.
    """
    members = cls.members if only is None else [m for m in cls.members
                                                if m.name in only]
    groups = []
    for title, kind in (("Constants", "constant"), ("Methods", "method")):
        group = sorted((m for m in members if m.kind == kind),
                       key=lambda m: (not m.public, m.line))
        if group:
            groups.append((title, group))
    return groups


def _select(src: SourceFile, spec: PageSpec) -> List[Tuple[Layer, Dict[str, List[str]]]]:
    """Collect the layers of a page that names its objects.

    Args:
        src: The parsed file.
        spec: The page spec, with :attr:`PageSpec.layers` set.

    Returns:
        ``(layer, partial classes)`` pairs; partial classes map a class name
        to the members shown of it.

    Raises:
        KeyError: If a selected name does not exist in the source.
    """
    result = []
    for entry in spec.layers:
        title, intro, names = entry[:3]
        layer, partial = Layer(title, intro, list(entry[3]) if len(entry) > 3 else []), {}
        for name in names:
            if "." in name:
                cls, member = name.split(".", 1)
                if not src.classes[cls].member(member):
                    raise KeyError(name)
                partial.setdefault(cls, []).append(member)
                continue
            for table, target in ((src.classes, layer.classes),
                                  (src.functions, layer.functions),
                                  (src.constants, layer.constants)):
                if name in table:
                    target.append(table[name])
                    break
            else:
                raise KeyError(name)
        result.append((layer, partial))
    return result


def _by_banner(src: SourceFile) -> List[Layer]:
    """Group a whole module by its banners.

    Args:
        src: The parsed file.

    Returns:
        One layer per banner that holds objects; a module without banners
        gives one layer titled ``Module``. ``__all__`` is left out.
    """
    bounds = src.banners or [(0, "Module")]
    layers = [Layer(title) for _, title in bounds]

    def layer_of(line: int) -> Layer:
        """Return the layer that holds a line.

        Args:
            line: Line number.

        Returns:
            The layer of the last banner at or before ``line`` (the first
            layer for lines before every banner).
        """
        found = layers[0]
        for number, (start, _) in enumerate(bounds):
            if line >= start:
                found = layers[number]
        return found

    for cls in src.classes.values():
        layer_of(cls.line).classes.append(cls)
    for func in src.functions.values():
        layer_of(func.line).functions.append(func)
    for const in src.constants.values():
        if const.name != "__all__":
            layer_of(const.line).constants.append(const)
    return [layer for layer in layers
            if layer.classes or layer.functions or layer.constants]


@dataclass
class _Menu:
    """Contents lines of one layer, with the public/private count."""

    lines: List[str] = field(default_factory=list)
    """HTML ``<li>`` lines in order."""

    public: int = 0
    """Number of public objects listed."""

    private: int = 0
    """Number of private objects listed."""

    def entry(self, name: str, ident: str, public: bool, kind: str) -> str:
        """Return one contents line and count it.

        Args:
            name: Text of the link.
            ident: HTML id it points to.
            public: True for a public object.
            kind: Object kind, for the lock colour (see :func:`_lock`).

        Returns:
            HTML ``<li>``.
        """
        if public:
            self.public += 1
        else:
            self.private += 1
        privacy = "" if public else ' class="private"'
        return (f'<li{privacy}>{_lock(public, kind)} '
                f'<a href="#{html.escape(ident)}">{html.escape(name)}</a></li>')


def _fold(entry: str, sub: List[str]) -> str:
    """Make a contents line collapsible, with ``sub`` as its children.

    Args:
        entry: HTML ``<li>`` from :meth:`_Menu.entry`.
        sub: HTML ``<li>`` lines shown when it is opened.

    Returns:
        The ``<li>`` with a ``<details>`` element.
    """
    opened = entry.replace("<li>", "<li><details><summary>", 1).replace(
        '<li class="private">', '<li class="private"><details><summary>', 1)
    return opened.replace("</li>", f'</summary><ul>{"".join(sub)}</ul></details></li>')


def _classes(layer: Layer, partial: Dict[str, List[str]], src: SourceFile,
             link: Tuple[str, Set[str]], menu: _Menu) -> List[str]:
    """Render the classes of a layer and add them to its contents.

    Args:
        layer: The layer.
        partial: Classes of which only some members are shown.
        src: The parsed file.
        link: ``(source URL, classes rendered in full on the page)``.
        menu: Contents of the layer; lines are appended.

    Returns:
        HTML of each class, in order: partial classes first.
    """
    url, shown = link
    body = []
    for cls_name, names in partial.items():
        cls = src.classes[cls_name]
        sub = [menu.entry(n, _anchor(cls_name, n), cls.member(n).public,
                          cls.member(n).kind) for n in names]
        menu.lines.append(f'<li><details><summary>{_lock(cls.public, "class")} '
                          f'<a href="#{cls_name}">{cls_name}</a> (selected members)'
                          f'</summary><ul>{"".join(sub)}</ul></details></li>')
        body.append(_class_html(cls, src, url, shown, only=names))
    for cls in layer.classes:
        sub = []
        for title, group in _grouped(cls):
            sub.append(f'<li class="grp">{title}</li>')
            sub += [menu.entry(m.name, _anchor(cls.name, m.name), m.public, m.kind)
                    for m in group]
        menu.lines.append(_fold(menu.entry(cls.name, cls.name, cls.public, "class"),
                                sub))
        body.append(_class_html(cls, src, url, shown))
    return body


def _slug(title: str) -> str:
    """Return the HTML id of a layer heading.

    Args:
        title: Layer title, e.g. ``"2. Link"``.

    Returns:
        ``layer-`` plus the lower-case title with non-word runs as ``-``,
        e.g. ``layer-2-link``.
    """
    return "layer-" + re.sub(r"\W+", "-", title.lower()).strip("-")


def _layer_html(layer: Layer, partial: Dict[str, List[str]], src: SourceFile,
                url: str, shown: Set[str]) -> Tuple[str, str]:
    """Render one layer: its contents entry and its body.

    Args:
        layer: The layer.
        partial: Classes of which only some members are shown.
        src: The parsed file.
        url: Source URL.
        shown: Classes rendered in full on the page.

    Returns:
        ``(menu item, body)`` as HTML.
    """
    slug = _slug(layer.title)
    menu = _Menu()
    body = [f'<h2 id="{slug}">{html.escape(layer.title)}</h2>']
    if layer.intro:
        body.append(f"<p>{_inline(layer.intro)}</p>")
    if layer.see:
        links = ", ".join(f'<a href="{html.escape(href)}">{html.escape(text)}</a>'
                          for href, text in layer.see)
        body.append(f'<p class="see">Design: {links}</p>')
    body += _classes(layer, partial, src, (url, shown), menu)
    for title, items in (("Functions", layer.functions),
                         ("Constants", layer.constants)):
        if items:
            items = sorted(items, key=lambda m: (not m.public, m.line))
            menu.lines.append(f'<li class="grp">{title}</li>')
            menu.lines += [menu.entry(m.name, m.name, m.public, m.kind) for m in items]
            body.append(f"<h3>{title}</h3>")
            body += [_member_html(m, "", url) for m in items]
    total = menu.public + menu.private
    item = (f'<li><details open><summary><a href="#{slug}">{html.escape(layer.title)}'
            f'</a> <span class="count" title="{menu.public} public, '
            f'{menu.private} private">{total}</span></summary>'
            f'<ul>{"".join(menu.lines)}</ul></details></li>')
    return item, "\n".join(body)


def render_api(source: str, spec: PageSpec) -> str:
    """Render the body of an API page.

    Args:
        source: Python source text.
        spec: What the page shows.

    Returns:
        HTML for the ``<main>`` part of the page: introduction, contents
        menu with locks and counts, and the documented objects.

    Raises:
        SyntaxError: If the source cannot be parsed.
        KeyError: If the spec names an object that is not in the source.
    """
    src = read_source(source)
    if spec.layers:
        layers = _select(src, spec)
    else:
        layers = [(layer, {}) for layer in _by_banner(src)]
    shown = {c.name for layer, _ in layers for c in layer.classes}
    parts = [_layer_html(layer, partial, src, spec.source_url, shown)
             for layer, partial in layers]
    legend = (f'{_lock(True, "class")} class/constant, public &nbsp; '
              f'{_lock(False, "class")} private &nbsp; '
              f'{_lock(True, "method")} function/method, public &nbsp; '
              f'{_lock(False, "method")} private')
    buttons = ('<div class="apibar"><button onclick="apiAll(true)">Expand all</button>'
               '<button onclick="apiAll(false)">Collapse all</button>'
               '<label><input type="checkbox" onchange="document.body.classList'
               '.toggle(\'hide-private\', this.checked)"> Hide private</label></div>')
    return (f'<h1>{html.escape(spec.title)}</h1>'
            f'<div class="intro">{docstring_html(spec.intro or src.module_doc)}</div>'
            f'<nav class="apimenu"><div class="legend">{legend}</div>{buttons}'
            f'<ul>{"".join(item for item, _ in parts)}</ul></nav>'
            + "\n".join(body for _, body in parts))


def outline(source: str, spec: PageSpec) -> List[Tuple[str, str, list]]:
    """Return the contents of an API page for the site menu.

    Args:
        source: Python source text.
        spec: What the page shows.

    Returns:
        One entry per layer, ``(title, anchor, children)``; the children
        are the layer's classes and functions, ``(name, anchor, [])``.

    Raises:
        SyntaxError: If the source cannot be parsed.
        KeyError: If the spec names an object that is not in the source.
    """
    src = read_source(source)
    if spec.layers:
        layers = _select(src, spec)
    else:
        layers = [(layer, {}) for layer in _by_banner(src)]
    result = []
    for layer, partial in layers:
        slug = _slug(layer.title)
        children = [(name, name, []) for name in partial]
        children += [(cls.name, cls.name, []) for cls in layer.classes]
        children += [(f.name, f.name, []) for f in layer.functions]
        result.append((layer.title, slug, children))
    return result
