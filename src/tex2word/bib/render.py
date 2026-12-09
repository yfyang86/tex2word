"""CSL-JSON -> formatted reference strings + in-text citation resolution.

A pragmatic static formatter supporting two styles: ``numeric`` ([1], [2], ...)
and ``author-year`` ((Author, 2020)). It is *not* a full CSL processor (that is
the post-V1 citeproc upgrade) but produces clean, editable Word text and a
formatted reference list.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .. import ir
from ..report import ConversionReport

# bibliographystyle -> our two supported style families
_STYLE_FAMILY = {
    "plain": "numeric", "unsrt": "numeric", "abbrv": "numeric",
    "ieeetr": "numeric", "acm": "numeric", "siam": "numeric",
    "plainnat": "author-year", "apalike": "author-year", "abbrvnat": "author-year",
    "agsm": "author-year", "harvard": "author-year", "chicago": "author-year",
    "apa": "author-year",
}


def style_family(bibstyle: str) -> str:
    name = bibstyle.strip().lower()
    if name in ("numeric", "author-year"):  # already a family (idempotent)
        return name
    return _STYLE_FAMILY.get(name, "numeric")


@dataclass
class CitePunct:
    """How in-text citations are punctuated (natbib's ``\\bibpunct``)."""

    open: str = "("
    close: str = ")"
    sep: str = "; "    # between citations
    aysep: str = ","   # between author and year
    yysep: str = ","   # between years of one author
    and_word: str = "and"  # "Smith and Jones" ("&" for APA styles)
    #: natbib is loaded: a bare \\cite is textual in author-year mode, and
    #: \\citet in numeric mode names the authors
    natbib: bool = False
    #: brackets of a citation LaTeX itself prints (no natbib): "[1]", "[Knu84]"
    plain_open: str = "["
    plain_close: str = "]"
    plain_sep: str = ", "
    #: natbib's numbers/super option: numeric whatever the .bst says
    numbers: bool = False


@dataclass
class Bibliography:
    entries: list[ir.CSLItem] = field(default_factory=list)
    style: str = "numeric"
    punct: CitePunct = field(default_factory=CitePunct)
    #: citekey -> in-text label (e.g. "1" or "Smith, 2020")
    labels: dict[str, str] = field(default_factory=dict)
    #: citekey -> 1-based position (numeric ordering)
    numbers: dict[str, int] = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Name / field helpers
# --------------------------------------------------------------------------- #


def _names(item: ir.CSLItem, role: str = "author") -> list[dict[str, str]]:
    value = item.csl_fields.get(role)
    return value if isinstance(value, list) else []


def _year(item: ir.CSLItem) -> str:
    if item.csl_fields.get("_year"):  # natbib label from the .bbl
        return str(item.csl_fields["_year"]) + str(item.csl_fields.get("_suffix", ""))
    return _bare_year(item) + str(item.csl_fields.get("_suffix", ""))


def _plain_year(item: ir.CSLItem) -> str:
    """The year without its a/b suffix."""
    return re.sub(r"(?<=\d)[a-z]$", "", _year(item))


def _bare_year(item: ir.CSLItem) -> str:
    issued = item.csl_fields.get("issued")
    if isinstance(issued, dict):
        parts = issued.get("date-parts")
        if parts and parts[0]:
            return str(parts[0][0])
    return "n.d."


def _family(name: dict[str, str]) -> str:
    return name.get("family", "").strip()


def _initials(given: str) -> str:
    return " ".join(f"{p[0]}." for p in given.split() if p)


def _author_label(item: ir.CSLItem, and_word: str = "and", full: bool = False) -> str:
    """The in-text author form: "Smith", "Smith and Jones", "Smith et al."."""
    f = item.csl_fields
    if f.get("_short"):  # natbib label from the .bbl: exactly what LaTeX prints
        return str(f["_long"] if full and f.get("_long") else f["_short"])
    names = _names(item) or _names(item, "editor")
    if not names:
        return item.id
    fams = [_family(n) for n in names]
    if len(fams) == 1:
        return fams[0]
    if len(fams) == 2:
        return f"{fams[0]} {and_word} {fams[1]}"
    if full:
        return ", ".join(fams[:-1]) + f", {and_word} {fams[-1]}"
    return f"{fams[0]} et al."


def _has_author(item: ir.CSLItem) -> bool:
    return bool(item.csl_fields.get("_short") or _names(item) or _names(item, "editor"))


def _format_authors(item: ir.CSLItem) -> str:
    names = _names(item)
    rendered = []
    for n in names:
        fam = _family(n)
        given = n.get("given", "")
        rendered.append(f"{fam}, {_initials(given)}".strip().rstrip(",") if given else fam)
    if not rendered:
        return ""
    if len(rendered) == 1:
        return rendered[0]
    return ", ".join(rendered[:-1]) + " & " + rendered[-1]


# --------------------------------------------------------------------------- #
# Reference list formatting
# --------------------------------------------------------------------------- #


def format_reference(item: ir.CSLItem) -> str:
    """Render a single CSL item as a formatted reference string."""
    f: dict[str, Any] = item.csl_fields
    # a real CSL engine (citeproc-py) may have pre-formatted this entry
    if f.get("_formatted"):
        return str(f["_formatted"]).strip()
    # thebibliography \bibitem entries carry only free-text 'note'.
    if not _names(item) and "title" not in f and "note" in f:
        return str(f["note"]).strip()
    parts: list[str] = []
    authors = _format_authors(item)
    if authors:
        parts.append(f"{authors} ({_year(item)}).")
    else:
        parts.append(f"({_year(item)}).")

    title = f.get("title")
    if title:
        parts.append(f"{title}.")

    container = f.get("container-title")
    if container:
        detail = str(container)
        if f.get("volume"):
            detail += f", {f['volume']}"
        if f.get("issue"):
            detail += f"({f['issue']})"
        if f.get("page"):
            detail += f", {f['page']}"
        parts.append(f"{detail}.")
    else:
        if f.get("publisher"):
            parts.append(f"{f['publisher']}.")

    if f.get("DOI"):
        parts.append(f"https://doi.org/{f['DOI']}")
    elif f.get("URL"):
        parts.append(str(f["URL"]))

    return " ".join(p for p in parts if p).strip()


# --------------------------------------------------------------------------- #
# In-text citation rendering
# --------------------------------------------------------------------------- #


def _cite_one(key: str, biblio: Bibliography) -> str:
    return biblio.labels.get(key, key)


def _year_runs(years: list[str], yysep: str) -> str:
    """Years of one author: "1990, 1991"; the same year's a/b forms share it,
    "1990a,b" (natbib)."""
    out: list[str] = []
    prev = ""
    for y in years:
        base, suffix = (y[:-1], y[-1]) if len(y) > 1 and y[-1].isalpha() and y[-2].isdigit() \
            else (y, "")
        if out and suffix and base == prev:
            out[-1] += f"{yysep}{suffix}"
        else:
            out.append(y)
        prev = base
    return f"{yysep} ".join(out)


def _author_groups(cite: ir.Cite, biblio: Bibliography) -> list[tuple[str, list[str]]]:
    """``(author, [years])`` per citation; consecutive works of the same
    authors share one entry, as natbib prints them."""
    index = biblio_index(biblio)
    p = biblio.punct
    groups: list[tuple[str, list[str]]] = []
    for k in cite.keys:
        item = index.get(k)
        if item is None:
            groups.append((k, []))
            continue
        author = _author_label(item, p.and_word, cite.full)
        if groups and groups[-1][0] == author and groups[-1][1]:
            groups[-1][1].append(_year(item))
        else:
            groups.append((author, [_year(item)]))
    return groups


def render_citation(cite: ir.Cite, biblio: Bibliography) -> str:  # noqa: C901
    """Render an in-text marker for a ``Cite`` node against the bibliography,
    following natbib: ``\\citep`` "(A, 1990; B, 1991)", ``\\citet`` "A (1990)",
    ``\\citealp`` "A, 1990", ``\\citealt`` "A 1990", ``\\citeauthor`` "A",
    ``\\citeyear`` "1990", ``\\citeyearpar`` "(1990)"."""
    index = biblio_index(biblio)
    p = biblio.punct
    mode = cite.mode
    numeric = biblio.style == "numeric"
    if cite.bare and p.natbib and not numeric and mode == "paren":
        mode = "text"  # natbib: \\cite is \\citet in author-year mode

    if mode == "author":
        return p.sep.join(
            _author_label(index[k], p.and_word, cite.full) if k in index else k
            for k in cite.keys
        )
    if mode in ("year", "yearpar"):
        # natbib prints no a/b suffix on a year when it cites by number
        year_of = _plain_year if numeric and p.natbib else _year
        listed = p.sep.join(year_of(index[k]) if k in index else k for k in cite.keys)
        return f"{p.open}{listed}{p.close}" if mode == "yearpar" else listed
    if mode == "num":
        return ", ".join(biblio.numbers.get(k, "?").__str__() for k in cite.keys)

    pre = f"{cite.prefix} " if cite.prefix else ""
    post = f", {cite.suffix}" if cite.suffix else ""

    if numeric:
        # natbib punctuates numbers like any citation; LaTeX itself uses "[1, 2]"
        nopen, nclose, nsep = ((p.open, p.close, p.sep) if p.natbib
                               else (p.plain_open, p.plain_close, p.plain_sep))
        inner = nsep.join(_cite_one(k, biblio) for k in cite.keys)
        if mode in ("text", "alt") and p.natbib:
            # natbib numbers: \\citet names the authors, "Jones et al. [3]";
            # works of the same authors share the name, "Jones et al. [3, 4]"
            named: list[tuple[str | None, list[str]]] = []
            for k in cite.keys:
                item = index.get(k)
                author = (_author_label(item, p.and_word, cite.full)
                          if item is not None and _has_author(item) else None)
                if named and named[-1][0] == author:
                    named[-1][1].append(k)
                else:
                    named.append((author, [k]))
            parts = []
            for n, (author, keys) in enumerate(named):
                last = n == len(named) - 1
                nums = ", ".join(_cite_one(k, biblio) for k in keys)
                num = (f"{pre if n == 0 else ''}{nums}{post if last else ''}" if mode == "alt"
                       else f"{nopen}{pre}{nums}{post if last else ''}{nclose}")
                parts.append(f"{author} {num}" if author else num)
            return nsep.join(parts)
        if mode in ("alp", "alt"):
            return f"{pre}{inner}{post}"
        return f"{nopen}{pre}{inner}{post}{nclose}"

    # author-year
    groups = _author_groups(cite, biblio)
    if mode == "text":
        textual: list[str] = []
        for n, (author, years) in enumerate(groups):
            if not years:
                textual.append(author)
                continue
            last = n == len(groups) - 1
            textual.append(f"{author} {p.open}{pre}"
                           f"{_year_runs(years, p.yysep)}{post if last else ''}{p.close}")
        return p.sep.join(textual)
    aysep = " " if mode == "alt" else f"{p.aysep} "
    inner = p.sep.join(
        f"{author}{aysep}{_year_runs(years, p.yysep)}" if years else author
        for author, years in groups
    )
    if mode in ("alp", "alt"):
        return f"{pre}{inner}{post}"
    return f"{p.open}{pre}{inner}{post}{p.close}"


def biblio_index(biblio: Bibliography) -> dict[str, ir.CSLItem]:
    return {e.id: e for e in biblio.entries}


# --------------------------------------------------------------------------- #
# Assembly
# --------------------------------------------------------------------------- #


def build_bibliography(
    items: dict[str, ir.CSLItem], cited_keys: list[str], style: str,
    punct: CitePunct | None = None,
) -> Bibliography:
    """Build the bibliography for the cited keys in the chosen style.

    When entries carry a ``_order`` (from a ``.bbl`` or ``thebibliography``) that
    canonical order wins; a ``_label`` (the ``.bst``-formatted in-text marker)
    overrides the computed numeric/author-year label.
    """
    numeric = style == "numeric"
    known = [k for k in cited_keys if k in items]

    # a typeset list (.bbl, thebibliography) prints every entry it holds, cited
    # or not, and numbers them by position
    listed = [k for k in items if "_order" in items[k].csl_fields]
    if listed:
        known = listed + [k for k in known if k not in listed]
        ordered_keys = sorted(known, key=lambda k: items[k].csl_fields.get("_order", 1 << 30))
    elif numeric:
        ordered_keys = known  # citation order
    else:
        ordered_keys = sorted(
            known, key=lambda k: (_author_label(items[k]).lower(), _year(items[k]))
        )

    biblio = Bibliography(style=style, punct=punct or CitePunct())
    and_word = biblio.punct.and_word
    if not numeric:
        _disambiguate_years([items[k] for k in ordered_keys], and_word)
    for i, key in enumerate(ordered_keys, start=1):
        item = items[key]
        biblio.entries.append(item)
        biblio.numbers[key] = i
        explicit = item.csl_fields.get("_label")
        if numeric and explicit and not biblio.punct.numbers:
            biblio.labels[key] = str(explicit)
        elif numeric:
            biblio.labels[key] = str(i)
        else:
            biblio.labels[key] = (f"{_author_label(item, and_word)}"
                                  f"{biblio.punct.aysep} {_year(item)}")
    return biblio


def _disambiguate_years(entries: list[ir.CSLItem], and_word: str) -> None:
    """Works of the same authors in the same year get a/b/c, as author-year
    .bst styles do ("Smith, 2020a"). Entries from a .bbl already carry theirs."""
    seen: dict[tuple[str, str], list[ir.CSLItem]] = {}
    for item in entries:
        item.csl_fields.pop("_suffix", None)
        if item.csl_fields.get("_year"):
            continue
        seen.setdefault((_author_label(item, and_word), _bare_year(item)), []).append(item)
    for group in seen.values():
        if len(group) > 1:
            for n, item in enumerate(group):
                item.csl_fields["_suffix"] = chr(ord("a") + n)


def _walk_cites(root: object, out: list[ir.Cite]) -> None:
    """Collect every ``Cite`` below ``root`` in reading order -- table cells,
    captions, theorem bodies and styled spans included."""
    out.extend(n for n in ir.iter_nodes(root) if isinstance(n, ir.Cite))


def resolve_citations(
    doc: ir.Document,
    items: dict[str, ir.CSLItem],
    bibstyle: str,
    report: ConversionReport,
    *,
    csl_path: str | None = None,
    nocite_keys: list[str] | None = None,
    punct: CitePunct | None = None,
) -> Bibliography:
    """Resolve cites, fill ``Cite.rendered``, and populate the Bibliography block."""
    style = style_family(bibstyle)
    punct = punct or CitePunct()
    if punct.numbers:
        style = "numeric"
    if "apa" in bibstyle.lower() and bibstyle.lower() != "apalike":
        punct.and_word = "&"
    cites: list[ir.Cite] = []
    # the front matter (title notes, abstract) reads before the body
    _walk_cites(doc.meta, cites)
    _walk_cites(doc.blocks, cites)

    cited_order: list[str] = []
    for cite in cites:
        for key in cite.keys:
            if key not in cited_order:
                cited_order.append(key)
            if key not in items:
                report.warn("\\cite", f"unknown citation key '{key}'")
    # \nocite{key} / \nocite{*}: include in the reference list, no in-text cite
    extra_keys: list[str] = []
    for key in nocite_keys or []:
        targets = list(items) if key == "*" else [key]
        for k in targets:
            if k in items and k not in cited_order:
                cited_order.append(k)
                extra_keys.append(k)

    if csl_path:
        csl = _resolve_with_csl(doc, items, cites, extra_keys, style, csl_path, report)
        if csl is not None:
            return csl

    biblio = build_bibliography(items, cited_order, style, punct)
    for cite in cites:
        cite.rendered = render_citation(cite, biblio)
    _fill_biblio_block(doc, biblio.entries, style)
    return biblio


def _fill_biblio_block(doc: ir.Document, entries: list[ir.CSLItem], style: str) -> None:
    """Fill a ``\\bibliography`` placeholder block, else append one at the end."""
    placeholder = next((b for b in doc.blocks if isinstance(b, ir.Bibliography)), None)
    if placeholder is not None:
        placeholder.entries = entries
        placeholder.style = style
    elif entries:
        doc.blocks.append(ir.Bibliography(entries=entries, style=style))


def _resolve_with_csl(
    doc: ir.Document,
    items: dict[str, ir.CSLItem],
    cites: list[ir.Cite],
    extra_keys: list[str],
    style: str,
    csl_path: str,
    report: ConversionReport,
) -> Bibliography | None:
    """Format citations + references with citeproc-py; None to fall back."""
    from .csl_engine import render_with_csl

    result = render_with_csl(cites, extra_keys, items, csl_path, report)
    if result is None:
        return None
    cite_text, entries = result
    for cite in cites:
        cite.rendered = cite_text.get(id(cite), cite.rendered)
    biblio = Bibliography(style="csl")
    for i, (key, formatted) in enumerate(entries, start=1):
        item = items[key]
        item.csl_fields["_formatted"] = formatted  # consumed by format_reference
        biblio.entries.append(item)
        biblio.numbers[key] = i
    # style "csl": the formatted entry already carries the style's own label, so
    # the backend must not prepend its own "[i]".
    _fill_biblio_block(doc, biblio.entries, "csl")
    return biblio
