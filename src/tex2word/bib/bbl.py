"""Parsing a BibTeX ``.bbl`` file (the formatted ``.bst`` output).

When a ``.bbl`` sits next to the ``.tex``, it carries the *exact* reference
formatting, ordering, and labels produced by the chosen ``.bst`` style -- far
better than our heuristic ``.bib``->CSL rendering. We parse its ``\\bibitem``
entries into note-bearing :class:`~tex2word.ir.CSLItem`s (``_order`` preserves
the order; ``_label`` carries the author-year marker when present).
"""

from __future__ import annotations

import re

from pylatexenc.latex2text import LatexNodes2Text

from .. import ir

_L2T = LatexNodes2Text(keep_comments=False, strict_latex_spaces=False)

# \bibitem[label]{key}  (label optional, for author-year styles)
_BIBITEM_RE = re.compile(
    r"\\bibitem\s*(?:\[(?P<label>(?:[^\[\]]|\[[^\]]*\])*)\])?\s*\{(?P<key>[^}]*)\}"
)
# noise commands inside .bbl entries that should become a space / drop
_NEWBLOCK_RE = re.compile(r"\\(?:newblock|bibinfo|urlprefix|doibase)\b")
_PENALTY_RE = re.compile(r"\\penalty\s*-?\d+\s?")  # line-breaking hints print nothing
_URL_RE = re.compile(r"\\(?:url|path|nolinkurl)\s*\{([^{}]*)\}")  # printed as it stands
_NATEXLAB_RE = re.compile(r"\{?\\natexlab\s*\{([^{}]*)\}\}?")  # 2004{\natexlab{a}} -> 2004a
_PROVIDE_RE = re.compile(r"\\(?:providecommand|expandafter|def|begingroup|endgroup)\b.*")


def _clean(text: str) -> str:
    text = _NEWBLOCK_RE.sub(" ", _NATEXLAB_RE.sub(r"\1", text))
    text = _PENALTY_RE.sub("", text)
    text = _URL_RE.sub(lambda m: m.group(1).replace("%", "\\%").replace("#", "\\#")
                       .replace("_", "\\_").replace("&", "\\&").replace("~", "\\textasciitilde{}"),
                       text)
    try:
        out = _L2T.latex_to_text(text)
    except Exception:
        out = re.sub(r"\\[A-Za-z]+", "", text).replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", out).strip(" .,") + ("." if out.strip() else "")


def _thebib_body(text: str) -> str:
    m = re.search(r"\\begin\{thebibliography\}.*?\}", text, re.DOTALL)
    start = m.end() if m else 0
    end = text.find(r"\end{thebibliography}")
    return text[start : end if end != -1 else len(text)]


_G = r"\{((?:[^{}]|\{[^{}]*\})*)\}"  # a braced group, one level of nesting
# harvard.sty's entries: \harvarditem[short]{long}{year}{key}
_HARVARDITEM_RE = re.compile(
    r"\\harvarditem\s*(?:\[((?:[^\[\]]|\[[^\]]*\])*)\])?\s*" + _G + r"\s*" + _G + r"\s*" + _G)


def _harvard(body: str, and_word: str) -> str:
    """Rewrite harvard-style entries as natbib ones (``\\bibitem[S(Y)L]{key}``)."""
    def item(m: re.Match[str]) -> str:
        long, year, key = m.group(2), m.group(3), m.group(4)
        return f"\\bibitem[{m.group(1) or long}({year}){long}]{{{key}}}"

    if "\\harvarditem" not in body:
        return body
    body = _HARVARDITEM_RE.sub(item, body)
    body = re.sub(r"\\harvardand\b\\?", lambda _m: and_word.replace("&", "\\&"), body)
    body = re.sub(r"\\harvardyearleft\s*", "(", body)
    return re.sub(r"\\harvardyearright\s*", ")", body)


def parse_bbl(text: str, harvard_and: str = "and") -> dict[str, ir.CSLItem]:
    """Parse a ``.bbl`` (or inline ``thebibliography``) into ``{key: CSLItem}``.
    ``harvard_and`` is what ``\\harvardand`` prints ("&" for agsm and kluwer)."""
    body = _harvard(_thebib_body(text), harvard_and)
    items: dict[str, ir.CSLItem] = {}
    matches = list(_BIBITEM_RE.finditer(body))
    for order, m in enumerate(matches, start=1):
        key = m.group("key").strip()
        if not key:
            continue
        chunk_end = matches[order].start() if order < len(matches) else len(body)
        raw = body[m.end() : chunk_end]
        note = _clean(raw)
        fields: dict[str, object] = {"note": note, "_order": order}
        label = m.group("label")
        if label:
            natbib = _natbib_label(label)
            if natbib is not None:
                fields["_short"], fields["_year"], fields["_long"] = natbib
            else:
                fields["_label"] = _clean_label(label)
        items[key] = ir.CSLItem(id=key, type="document", csl_fields=fields)
    return items


def _clean_label(text: str) -> str:
    """A label as printed: TeX markup resolved, nothing added or trimmed
    ("et al." keeps its period)."""
    text = re.sub(r"\\natexlab\s*", "", text)
    try:
        out = _L2T.latex_to_text(text)
    except Exception:
        out = re.sub(r"\\[A-Za-z]+", "", text).replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", out.replace("\u00a0", " ")).strip()


def _natbib_label(label: str) -> tuple[str, str, str] | None:
    """natbib's ``\\bibitem[Short(Year)Long]``: the in-text author form, the
    year (with its a/b suffix) and the full author list; None for any other
    label (``[Knu84]``, ``[Smith, 1990]``), which is printed as it stands."""
    m = re.search(r"\\citeauthoryear\s*" + _G + r"\s*" + _G + r"\s*" + _G, label)
    if m:  # chicago.bst: \citeauthoryear{long}{short}{year}
        return _clean_label(m.group(2)), _clean_label(m.group(3)), _clean_label(m.group(1))
    m = re.search(r"\\astroncite\s*" + _G + r"\s*" + _G, label)
    if m:  # astron.bst: \astroncite{short}{year}
        return _clean_label(m.group(1)), _clean_label(m.group(2)), ""
    m = re.search(r"\\citename\s*" + _G + r"\s*(.+)$", label, re.S)
    if m:  # named.bst: \citename{short, }year
        return _clean_label(m.group(1)).rstrip(", "), _clean_label(m.group(2)), ""
    depth = 0
    open_at = close_at = -1
    for i, ch in enumerate(label):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif ch == "(" and depth == 0 and open_at < 0:
            open_at = i
        elif ch == ")" and depth == 0 and open_at >= 0:
            close_at = i
            break
    if open_at <= 0 or close_at < 0:
        return None
    short = _clean_label(label[:open_at])
    year = _clean_label(label[open_at + 1:close_at])
    if not short or not year:
        return None
    return short, year, _clean_label(label[close_at + 1:])


_APALIKE_LABEL = re.compile(r"^(.*\S),\s*((?:\d{4}|n\.d\.|in press)[a-z]?)$")


def natbib_reads_labels(items: dict[str, ir.CSLItem]) -> None:
    """natbib also understands apalike's ``\\bibitem[Jones et al., 1990]``: the
    text before the last comma is the author, the rest the year. Only natbib
    does: plain LaTeX prints such a label as it stands."""
    for item in items.values():
        label = item.csl_fields.get("_label")
        m = _APALIKE_LABEL.match(str(label)) if label else None
        if m and "_short" not in item.csl_fields:
            del item.csl_fields["_label"]
            item.csl_fields.update({"_short": m.group(1), "_year": m.group(2), "_long": ""})


def bbl_style(items: dict[str, ir.CSLItem]) -> str:
    """Author-year when the entries carry natbib labels (``Short(Year)Long``);
    otherwise numeric, where an opaque label (alpha's ``[Knu84]``) replaces
    the number."""
    if any("_short" in it.csl_fields for it in items.values()):
        return "author-year"
    return "numeric"
