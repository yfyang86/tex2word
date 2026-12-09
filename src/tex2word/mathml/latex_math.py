"""LaTeX math -> math AST.

A small recursive-descent parser over the (macro-expanded) math token stream.
It models the common + AMS math core. Anything it can't model raises
:class:`MathUnsupported`, which the OMML converter catches to drive the
fallback cascade (and the coverage report), mirroring how ``texmath`` renders
unconvertible math as raw TeX.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, fields, is_dataclass

from . import symbols as S


class MathUnsupported(Exception):
    """Raised when a construct cannot be represented in the math AST."""

    def __init__(self, construct: str, detail: str = "") -> None:
        super().__init__(f"unsupported math construct: {construct} {detail}".strip())
        self.construct = construct


# --------------------------------------------------------------------------- #
# AST
# --------------------------------------------------------------------------- #


@dataclass
class Lit:
    """A leaf run of math text with styling hints."""

    text: str
    upright: bool = False
    bold: bool = False
    script: str | None = None  # OMML m:scr: script/double-struck/fraktur/...
    color: str | None = None  # RRGGBB (\textcolor / \color inside math)


@dataclass
class Row:
    items: list[MNode] = field(default_factory=list)


@dataclass
class Group:
    row: Row


@dataclass
class Frac:
    num: Row
    den: Row


@dataclass
class Sup:
    base: MNode
    sup: MNode


@dataclass
class Sub:
    base: MNode
    sub: MNode


@dataclass
class SubSup:
    base: MNode
    sub: MNode
    sup: MNode


@dataclass
class Sqrt:
    radicand: Row


@dataclass
class Root:
    index: Row
    radicand: Row


@dataclass
class Nary:
    op: str
    body: MNode | None = None
    sub: MNode | None = None
    sup: MNode | None = None
    limloc: str = "undOvr"  # or "subSup"


@dataclass
class Accent:
    base: Row
    char: str


@dataclass
class Fenced:
    open: str
    close: str
    body: Row


@dataclass
class LimLow:
    """Function/operator with a lower limit, e.g. lim_{x\\to0}."""

    base: MNode
    lim: MNode


@dataclass
class GroupChr:
    """An over/under brace-or-bracket group (\\overbrace, \\underbrace)."""

    body: Row
    char: str
    pos: str  # "top" or "bot"


@dataclass
class Matrix:
    rows: list[list[Row]]
    #: alignment env (align/aligned/cases/…): render column-justified (right|left|…)
    #: so relation signs line up at the ``&``, like the classic ``array{rl}`` look.
    aligned: bool = False


MNode = (
    Lit | Row | Group | Frac | Sup | Sub | SubSup | Sqrt | Root | Nary | Accent
    | Fenced | LimLow | Matrix | GroupChr
)

#: the minus sign TeX sets for `-` in math (a hyphen only inside \text{})
MINUS = "\u2212"

#: text-mode commands inside math
_TEXT_MODE = frozenset({
    "text", "mbox", "textrm", "textnormal", "textsf", "texttt", "textsc", "textbf",
})

# Functions whose subscript is rendered as an underscript limit in display.
LIMIT_FUNCS = frozenset({"lim", "limsup", "liminf", "max", "min", "sup", "inf", "gcd", "det"})

# \big \Big \bigg \Bigg (+ l/r/m variants): manual delimiter sizing -- the size
# is purely visual, so we drop it and let the following delimiter render itself.
_BIG_DELIMS = frozenset(
    f"{size}{suffix}"
    for size in ("big", "Big", "bigg", "Bigg")
    for suffix in ("", "l", "r", "m")
)

# Escaped literals inside math: \{ \} \% \# \& \$ \_ and \| (norm bar).
_CMD_LITERAL = {
    "{": "{", "}": "}", "|": "‖",
    "%": "%", "#": "#", "&": "&", "$": "$", "_": "_",
}

# Old plain-TeX/LaTeX2.09 math font *declarations*: ``{\rm Lik}`` behaves like
# ``\mathrm{Lik}`` -- it styles the rest of the current group. Without these the
# converter raised MathUnsupported on ``\rm`` and dumped the whole block as raw.
# Value is (upright, bold, script).
_MATH_STYLE_DECL: dict[str, tuple[bool, bool, str | None]] = {
    "rm": (True, False, None),
    "bf": (False, True, None),
    "sf": (True, False, None),
    "tt": (True, False, None),
    "sc": (True, False, None),
    "it": (False, False, None),
    "mit": (False, False, None),
    "cal": (False, False, "script"),
}

# mathtools/physics paired-delimiter macros: \abs{x} -> |x| etc. (the starred
# auto-size form is accepted and the star ignored). Only used when the user
# hasn't \newcommand-ed them (the macro expander runs first if they have).
_PAIRED_DELIM = {
    "abs": ("|", "|"), "norm": ("‖", "‖"), "ceil": ("⌈", "⌉"),
    "floor": ("⌊", "⌋"), "round": ("⌊", "⌉"), "set": ("{", "}"),
    "Set": ("{", "}"), "ket": ("|", "⟩"), "bra": ("⟨", "|"),
    "braket": ("⟨", "⟩"), "ip": ("⟨", "⟩"), "inner": ("⟨", "⟩"),
}  # the \abs*/\norm* auto-size form is handled by the star-peek, not extra keys

# Extensible (stretchy) arrows: \xrightarrow[under]{over} etc.
_XARROWS = {
    "xrightarrow": "→", "xleftarrow": "←",
    "xRightarrow": "⇒", "xLeftarrow": "⇐",
    "xleftrightarrow": "↔", "xLeftrightarrow": "⇔",
    "xhookrightarrow": "↪", "xhookleftarrow": "↩",
    "xmapsto": "↦", "xrightharpoonup": "⇀", "xrightleftharpoons": "⇌",
}

_MATRIX_DELIMS = {
    "matrix": ("", ""),
    "pmatrix": ("(", ")"),
    "bmatrix": ("[", "]"),
    "Bmatrix": ("{", "}"),
    "vmatrix": ("|", "|"),
    "Vmatrix": ("‖", "‖"),
    "cases": ("{", ""),
    "aligned": ("", ""),
    "array": ("", ""),
    "smallmatrix": ("", ""),
    # amsmath alignment/gather environments: when they appear *wrapped* (inside
    # $$/\[ or \left\{…\right.) the parser meets them here; render as a
    # column-aligned matrix with no surrounding delimiters.
    "align": ("", ""),
    "alignat": ("", ""),
    "flalign": ("", ""),
    "gather": ("", ""),
    "gathered": ("", ""),
    "split": ("", ""),
    "multlined": ("", ""),
    "eqnarray": ("", ""),
}

# Environments whose ``&`` is an *alignment* marker (line up relation signs),
# as opposed to plain matrices where ``&`` separates equal-status columns. These
# render with alternating right/left column justification.
_ALIGNED_ENVS = frozenset(
    {"aligned", "align", "alignat", "flalign", "split", "eqnarray"}
)


# --------------------------------------------------------------------------- #
# Tokenizer
# --------------------------------------------------------------------------- #

Token = tuple[str, str | None]


_DIMEN_UNITS = ("pt", "em", "ex", "mm", "cm", "in", "bp", "pc", "sp", "mu", "dd", "cc")


def is_dimen(s: str) -> bool:
    """A TeX length such as ``2pt``, ``-.5ex``, ``1.2em`` or ``\\jot``."""
    t = s.strip()
    if t.startswith("\\"):
        return t[1:].isalpha()
    k = 0
    while k < len(t) and (t[k].isdigit() or t[k] in ".-+ "):
        k += 1
    num, unit = t[:k], t[k:].strip()
    return any(c.isdigit() for c in num) and unit in _DIMEN_UNITS


def skip_row_spacing(s: str, at: int) -> int:
    """Index past the ``*`` and ``[<dimen>]`` that may follow ``\\\\``."""
    i = at
    if i < len(s) and s[i] == "*":
        i += 1
    k = i
    while k < len(s) and s[k] == " ":
        k += 1
    if k < len(s) and s[k] == "[":
        close = s.find("]", k)
        if close != -1 and is_dimen(s[k + 1 : close]):
            return close + 1
    return i


def tokenize(s: str) -> list[Token]:
    tokens: list[Token] = []
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "\\":
            j = i + 1
            if j < n and not s[j].isalpha():
                # control symbol: \{ \} \, \\ \; \! \| etc.
                if s[j] == "\\":
                    tokens.append(("newline", None))
                    # `\\*` and the row-spacing argument `\\[2pt]` are layout
                    i = skip_row_spacing(s, j + 1)
                else:
                    tokens.append(("cmd", s[j]))
                    i = j + 1
            else:
                k = j
                while k < n and s[k].isalpha():
                    k += 1
                tokens.append(("cmd", s[j:k]))
                i = k
                while i < n and s[i] == " ":
                    i += 1
                if s[j:k] in _TEXT_MODE and i < n and s[i] == "{":
                    # text-mode argument: its spaces are text (\text{ if })
                    end = _group_end(s, i)
                    if end is not None:
                        tokens.append(("{", None))
                        tokens.extend(_tokenize_text(s[i + 1:end]))
                        tokens.append(("}", None))
                        i = end + 1
        elif c in "{}^_&":
            tokens.append((c, None))
            i += 1
        elif c in " \n\t":
            i += 1
        elif c.isdigit():
            k = i
            while k < n and (s[k].isdigit() or s[k] == "."):
                k += 1
            tokens.append(("num", s[i:k]))
            i = k
        else:
            tokens.append(("char", c))
            i += 1
    return tokens


def _group_end(s: str, i: int) -> int | None:
    """Index of the ``}`` closing the group that opens at ``s[i] == "{"``."""
    depth = 0
    k = i
    while k < len(s):
        c = s[k]
        if c == "\\":
            k += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return k
        k += 1
    return None


def _tokenize_text(s: str) -> list[Token]:
    """Tokens of a text-mode argument: like ``tokenize``, but a run of spaces is
    a space character (except right after a control word, where TeX eats it),
    and ``$...$`` inside is math."""
    out: list[Token] = []
    for k, segment in enumerate(re.split(r"(?<!\\)\$", s)):
        if k % 2:  # inside $...$
            out.extend(tokenize(segment))
            continue
        prev = ""
        # ASCII whitespace only: a thin space (U+2009, from \, or \pmod) is a glyph
        for piece in re.split(r"([ \t\n]+)", segment):
            if not piece:
                continue
            if not piece.strip(" \t\n"):
                if not re.search(r"\\[A-Za-z]+$", prev):
                    out.append(("char", " "))
            else:
                out.extend(tokenize(piece))
            prev = piece
    return out


# --------------------------------------------------------------------------- #
# Parser
# --------------------------------------------------------------------------- #


class _Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self.toks = tokens
        self.i = 0

    def _peek(self) -> Token:
        return self.toks[self.i] if self.i < len(self.toks) else ("eof", None)

    def _next(self) -> Token:
        if self.i >= len(self.toks):
            return ("eof", None)
        t = self.toks[self.i]
        self.i += 1
        return t

    def _expect(self, ttype: str) -> None:
        if self._peek()[0] != ttype:
            raise MathUnsupported("syntax", f"expected {ttype}")
        self._next()

    # -- rows ------------------------------------------------------------- #

    def parse_row(self, stop: frozenset[str] = frozenset()) -> Row:
        items: list[MNode] = []
        while True:
            ttype, _ = self._peek()
            if ttype in ("}", "eof") or ttype in stop:
                break
            atom = self.parse_atom()
            if atom is None:
                continue
            atom = self._maybe_scripts(atom)
            items.append(atom)
        return Row(items)

    def parse_group(self) -> Row:
        """Parse a braced group or a single atom (used for command arguments)."""
        ttype, _ = self._peek()
        if ttype == "{":
            self._next()
            row = self.parse_row()
            self._expect("}")
            return row
        atom = self.parse_atom()
        return Row([atom] if atom is not None else [])

    def _maybe_scripts(self, base: MNode) -> MNode:
        sub: MNode | None = None
        sup: MNode | None = None
        while True:
            ttype, _ = self._peek()
            if ttype == "^":
                self._next()
                sup = _flatten(self.parse_group())
            elif ttype == "_":
                self._next()
                sub = _flatten(self.parse_group())
            else:
                break

        if isinstance(base, Nary):
            base.sub, base.sup = sub, sup
            return base
        if isinstance(base, Lit) and base.upright and base.text in LIMIT_FUNCS:
            if sub is not None and sup is None:
                return LimLow(base, sub)
        if sub is not None and sup is not None:
            return SubSup(base, sub, sup)
        if sub is not None:
            return Sub(base, sub)
        if sup is not None:
            return Sup(base, sup)
        return base

    # -- atoms ------------------------------------------------------------ #

    def parse_atom(self) -> MNode | None:
        ttype, tval = self._next()
        if ttype == "{":
            row = self.parse_row()
            self._expect("}")
            return Group(row)
        if ttype == "num":
            return Lit(tval or "", upright=True)
        if ttype == "char":
            return self._char_atom(tval or "")
        if ttype == "cmd":
            return self.parse_command(tval or "")
        if ttype in ("^", "_"):
            # script with no preceding base
            self.i -= 1
            return Lit("")
        if ttype == "newline" or ttype == "&":
            raise MathUnsupported("alignment", "stray & or \\\\")
        return None

    def _char_atom(self, c: str) -> MNode:
        if c.isalpha():
            return Lit(c)  # italic by default in Word math
        if c == "-":
            return Lit(MINUS, upright=True)  # TeX sets `-` in math as U+2212
        if c == "~":
            return Lit(" ", upright=True)  # a tie is a space, in math too
        return Lit(c, upright=True)

    def parse_command(self, name: str) -> MNode:  # noqa: C901 - dispatch table
        if name in S.ACCENTS:
            return Accent(self.parse_group(), S.ACCENTS[name])
        if name in ("frac", "dfrac", "tfrac", "cfrac"):
            return Frac(self.parse_group(), self.parse_group())
        if name in ("overbrace", "overbracket"):
            return GroupChr(self.parse_group(), "⏞", "top")
        if name in ("underbrace", "underbracket"):
            return GroupChr(self.parse_group(), "⏟", "bot")
        if name == "binom":
            inner = Matrix([[self.parse_group()], [self.parse_group()]])
            return Fenced("(", ")", Row([inner]))
        if name == "sqrt":
            if self._peek()[0] == "char" and self._peek()[1] == "[":
                index = self._parse_optional()
                return Root(index, self.parse_group())
            return Sqrt(self.parse_group())
        if name in S.NARY:
            limloc = "subSup" if name in ("int", "iint", "iiint", "oint") else "undOvr"
            return Nary(S.NARY[name], limloc=limloc)
        if name in _CMD_LITERAL:
            return Lit(_CMD_LITERAL[name], upright=True)
        if name in _BIG_DELIMS:
            # delimiter sizing is visual-only; the next delimiter renders itself
            return Lit("")
        if name in _PAIRED_DELIM:
            if self._peek() == ("char", "*"):  # \abs*{x} auto-size form
                self._next()
            open_d, close_d = _PAIRED_DELIM[name]
            return Fenced(open_d, close_d, self.parse_group())
        if name in ("dv", "odv", "pdv", "dd"):
            return self._parse_derivative(name)
        if name in _XARROWS:
            return self._parse_xarrow(_XARROWS[name])
        if name in ("overset", "stackrel"):
            top = self.parse_group()
            base = self.parse_group()
            return Matrix([[top], [base]])
        if name == "underset":
            bot = self.parse_group()
            base = self.parse_group()
            return Matrix([[base], [bot]])
        if name in _TEXT_MODE:
            # text inside math: a `-` there is a hyphen, not a minus sign
            row = self.parse_group()
            _text_hyphens(row)
            return _styled(row, upright=True, bold=name == "textbf")
        if name in ("mathrm", "operatorname", "operatorname*", "mathsf", "mathtt"):
            return _styled(self.parse_group(), upright=True)
        if name in ("textit", "textsl", "emph"):
            return self.parse_group_as_group()
        if name == "mathbf" or name == "boldsymbol" or name == "bm":
            return _styled(self.parse_group(), bold=True)
        if name == "mathbb":
            return _styled(self.parse_group(), script="double-struck", upright=True)
        if name == "mathcal" or name == "mathscr":
            return _styled(self.parse_group(), script="script")
        if name == "mathfrak":
            return _styled(self.parse_group(), script="fraktur")
        if name == "mathit":
            return self.parse_group_as_group()
        if name in (
            "mathbin", "mathrel", "mathop", "mathord",
            "mathopen", "mathclose", "mathpunct", "mathinner",
        ):
            # math-class wrappers only affect spacing -> render their content
            return self.parse_group_as_group()
        if name == "left":
            return self._parse_fenced()
        if name == "right":
            raise MathUnsupported("delimiter", "stray \\right")
        if name == "substack":  # \substack{a \\ b \\ c} -> a single-column stack
            return self._parse_substack()
        if name == "bmod":  # infix modulo: a \bmod n -> "a mod n"
            return Lit(" mod ", upright=True)
        if name == "pmod":  # \pmod{n} -> " (mod n)"
            mod_row = Row([Lit("mod ", upright=True), self.parse_group()])
            return Row([Lit(" ", upright=True), Fenced("(", ")", mod_row)])
        if name in S.FUNCTIONS:
            return Lit(name, upright=True)
        if name in S.MATHBB:  # bare \N style not expected, but safe
            return Lit(S.MATHBB[name], upright=True)
        if name in S.SPACING:
            return Lit(S.SPACING[name], upright=True)
        if name in S.SYMBOLS:
            return Lit(S.SYMBOLS[name], upright=True)
        if name == "begin":
            return self._parse_environment()
        if name == "end":
            raise MathUnsupported("environment", "stray \\end")
        if name in ("displaystyle", "textstyle", "scriptstyle", "limits", "nolimits"):
            return Lit("")  # styling hints we currently ignore
        if name in ("nonumber", "notag", "qedhere"):
            return Lit("")  # numbering/QED-placement hints: drop in the body
        if name in ("/", "normalcolor", "allowbreak", "nobreak", "relax"):
            return Lit("")  # italic correction, break hints: nothing to print
        if name in ("textcolor", "mathcolor", "color"):
            model = _row_text(self._parse_optional()) if self._peek() == ("char", "[") else None
            hexval = resolve_color(_row_text(self.parse_group()), model)
            # \textcolor{c}{body}; \color{c} colours the rest of its group
            body = self.parse_row() if name == "color" else self.parse_group()
            return _styled(body, color=hexval) if hexval else Group(body)
        if name in ("colorbox", "fcolorbox"):  # box backgrounds have no OMML form
            for _ in range(2 if name == "fcolorbox" else 1):
                if self._peek() == ("char", "["):
                    self._parse_optional()
                self.parse_group()
            return self.parse_group_as_group()
        if name in ("hline", "toprule", "midrule", "bottomrule", "hdashline"):
            return Lit("")  # array/table rules: no OMML equivalent, drop them
        if name in ("cline", "cmidrule", "noalign"):
            # \cmidrule(lr){2-3}: consume an optional (l/r/lr) trim modifier first.
            if self._peek() == ("char", "("):
                while self._peek()[0] != "eof" and self._next() != ("char", ")"):
                    pass
            if self._peek()[0] == "{":
                self.parse_group()  # consume the {a-b} / {…} argument
            return Lit("")
        if name in _MATH_STYLE_DECL:
            # declaration form {\rm ...}: style the rest of the current group.
            upright, bold, script = _MATH_STYLE_DECL[name]
            return _styled(self.parse_row(), upright=upright, bold=bold, script=script)
        raise MathUnsupported(f"\\{name}")

    def parse_group_as_group(self) -> Group:
        return Group(self.parse_group())

    def _parse_derivative(self, name: str) -> MNode:
        """physics ``\\dv``/``\\pdv``/``\\odv``/``\\dd`` derivatives."""
        d = "∂" if name == "pdv" else "d"
        if name == "dd":  # differential: \dd{x} -> "d x", \dd -> "d"
            lead: list[MNode] = [Lit(d, upright=True)]
            if self._peek()[0] == "{":
                lead.extend(self.parse_group().items)
            return Group(Row(lead))
        first = self.parse_group()
        second = self.parse_group() if self._peek()[0] == "{" else None
        if second is not None:  # \dv{f}{x} -> d f / d x
            num = Row([Lit(d, upright=True), *first.items])
            den = Row([Lit(d, upright=True), *second.items])
        else:  # \dv{x} -> d / d x
            num = Row([Lit(d, upright=True)])
            den = Row([Lit(d, upright=True), *first.items])
        return Frac(num, den)

    def _parse_xarrow(self, arrow: str) -> MNode:
        """Parse ``\\xrightarrow[under]{over}`` into a labelled arrow."""
        under: Row | None = None
        if self._peek() == ("char", "["):
            under = self._parse_optional()
        over = self.parse_group()
        base: MNode = Lit(arrow, upright=True)
        if under is not None and under.items:
            return SubSup(base, _flatten(under), _flatten(over))
        return Sup(base, _flatten(over))

    def _parse_optional(self) -> Row:
        """Parse a ``[...]`` optional argument (used by \\sqrt)."""
        assert self._next() == ("char", "[")
        items: list[MNode] = []
        while True:
            ttype, tval = self._peek()
            if ttype == "char" and tval == "]":
                self._next()
                break
            if ttype == "eof":
                break
            atom = self.parse_atom()
            if atom is not None:
                items.append(self._maybe_scripts(atom))
        return Row(items)

    def _read_delim(self) -> str:
        ttype, tval = self._next()
        if ttype == "char":
            return S.DELIMITERS.get(tval or "", tval or "")
        if ttype == "cmd":
            return S.DELIMITERS.get(tval or "", S.SYMBOLS.get(tval or "", tval or ""))
        raise MathUnsupported("delimiter")

    def _parse_fenced(self) -> Fenced:
        open_delim = self._read_delim()
        items: list[MNode] = []
        while True:
            ttype, tval = self._peek()
            if ttype == "eof":
                raise MathUnsupported("delimiter", "unclosed \\left")
            if ttype == "cmd" and tval == "right":
                self._next()
                close_delim = self._read_delim()
                return Fenced(open_delim, close_delim, Row(items))
            atom = self.parse_atom()
            if atom is not None:
                items.append(self._maybe_scripts(atom))

    def _parse_substack(self) -> MNode:
        """\\substack{a \\\\ b \\\\ c} -> a single-column matrix (stacked limits)."""
        if self._peek()[0] == "{":
            self._next()
        rows: list[list[Row]] = [[]]
        current: list[MNode] = []
        while True:
            ttype, _ = self._peek()
            if ttype in ("}", "eof"):
                break
            if ttype == "newline":
                self._next()
                rows[-1].append(Row(current.copy()))
                current.clear()
                rows.append([])
                continue
            atom = self.parse_atom()
            if atom is not None:
                current.append(self._maybe_scripts(atom))
        rows[-1].append(Row(current.copy()))
        if self._peek()[0] == "}":
            self._next()
        if rows and all(len(c.items) == 0 for c in rows[-1]):
            rows.pop()
        return Matrix(rows)

    def _parse_environment(self) -> MNode:
        name_row = self.parse_group()
        env = _row_text(name_row)
        env = env.rstrip("*")
        if env not in _MATRIX_DELIMS:
            raise MathUnsupported(f"environment {env}")
        if env in ("array", "alignat"):
            # consume the column spec / column-count argument and ignore it
            if self._peek()[0] == "{":
                self.parse_group()
        rows: list[list[Row]] = [[]]
        current: list[MNode] = []

        def flush_cell() -> None:
            rows[-1].append(Row(current.copy()))
            current.clear()

        while True:
            ttype, tval = self._peek()
            if ttype == "eof":
                raise MathUnsupported("environment", f"unclosed {env}")
            if ttype == "cmd" and tval == "end":
                self._next()
                self.parse_group()  # consume {env}
                flush_cell()
                break
            if ttype == "&":
                self._next()
                flush_cell()
                continue
            if ttype == "newline" or (ttype == "cmd" and tval == "cr"):
                # both LaTeX `\\` and plain-TeX `\cr` end a matrix row
                self._next()
                flush_cell()
                rows.append([])
                continue
            atom = self.parse_atom()
            if atom is not None:
                current.append(self._maybe_scripts(atom))

        # drop a trailing empty row (from a final \\)
        if rows and all(len(c.items) == 0 for c in rows[-1]):
            rows.pop()
        matrix = Matrix(rows, aligned=env in _ALIGNED_ENVS)
        open_d, close_d = _MATRIX_DELIMS[env]
        if open_d or close_d:
            return Fenced(open_d, close_d, Row([matrix]))
        return matrix


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


def _styled(
    row: Row, *, upright: bool = False, bold: bool = False, script: str | None = None,
    color: str | None = None,
) -> MNode:
    """Apply styling to every Lit leaf in a parsed group."""
    for item in row.items:
        _apply_style(item, upright=upright, bold=bold, script=script, color=color)
    return Group(_merge_lits(row))


def resolve_color(spec: str, model: str | None = None) -> str | None:
    """An xcolor specification -> RRGGBB (base names, ``!`` mixes, models).
    Colours a document defines itself arrive as ``[HTML]{RRGGBB}``: the
    front-end rewrites them before the math reaches this module."""
    from ..frontend.colors import ColorTable

    return ColorTable().resolve(spec.replace(MINUS, "-"), model or None)


def _merge_lits(row: Row) -> Row:
    """Join neighbouring leaves of the same style into one run, so
    ``\\mathrm{Beta}`` or ``\\operatorname{rel}`` is one word, not separately
    spaced letters."""
    out: list[MNode] = []
    for node in row.items:
        prev = out[-1] if out else None
        if (
            isinstance(node, Lit) and isinstance(prev, Lit) and prev.text
            and (prev.upright, prev.bold, prev.script, prev.color)
            == (node.upright, node.bold, node.script, node.color)
        ):
            out[-1] = Lit(prev.text + node.text, prev.upright, prev.bold, prev.script,
                          prev.color)
            continue
        out.append(node)
    return Row(out)


def _text_hyphens(row: Row) -> None:
    for item in row.items:
        if isinstance(item, Lit):
            item.text = item.text.replace(MINUS, "-")
        elif isinstance(item, Group):
            _text_hyphens(item.row)
        elif isinstance(item, Row):
            _text_hyphens(item)


def _apply_style(node: object, *, upright: bool, bold: bool, script: str | None,
                 color: str | None = None) -> None:
    """Style every leaf below ``node``: a font or colour command reaches the
    letters in sub/superscripts, fractions, roots and delimiters too
    (``\\mathbf{x_{T+1}}`` is bold throughout)."""
    if isinstance(node, Lit):
        if upright:
            node.upright = True
        if bold:
            node.bold = True
        if script:
            node.script = script
        if color and node.color is None:  # an inner \textcolor wins
            node.color = color
    elif isinstance(node, list):
        for item in node:
            _apply_style(item, upright=upright, bold=bold, script=script, color=color)
    elif is_dataclass(node):
        for f in fields(node):
            child = getattr(node, f.name)
            if isinstance(child, list) or is_dataclass(child):
                _apply_style(child, upright=upright, bold=bold, script=script, color=color)


def _flatten(row: Row) -> MNode:
    """A single-item row collapses to its item; otherwise stays a Group."""
    if len(row.items) == 1:
        return row.items[0]
    return Group(row)


def _row_text(row: Row) -> str:
    out: list[str] = []
    for item in row.items:
        if isinstance(item, Lit):
            out.append(item.text)
        elif isinstance(item, Group):
            out.append(_row_text(item.row))
    return "".join(out)


def parse(latex: str) -> Row:
    """Parse a LaTeX math string into a math AST :class:`Row`."""
    parser = _Parser(tokenize(latex))
    row = parser.parse_row()
    if parser._peek()[0] != "eof":
        raise MathUnsupported("syntax", "trailing tokens")
    _attach_nary_bodies(row)
    return row


_OPENERS = frozenset("([{⟨⌊⌈")
_CLOSERS = frozenset(")]}⟩⌋⌉")

#: leaves that end an n-ary operand at its level: binary +/−, relations,
#: punctuation
_ENDS_OPERAND = frozenset({
    "+", MINUS, "-", "±", "∓", "=", "≠", "<", ">", "≤", "≥", "≦", "≧", "≪", "≫",
    "≈", "≃", "≅", "≡", "∼", "∝", "→", "←", "↦", "⇒", "⟹", "⇐", "⇔", "⟺", "↔",
    "∈", "∉", "⊂", "⊆", "⊃", "⊇", ",", ";", ":", "≔", "≜", "≺", "≻", "⪯", "⪰",
    "∣", "|", ".", "&",
})


def _bracket_delta(node: MNode) -> int:
    if isinstance(node, Lit):
        if node.text in _OPENERS:
            return 1
        if node.text in _CLOSERS:
            return -1
    return 0


def _ends_operand(node: MNode) -> bool:
    if not isinstance(node, Lit):
        return False
    t = node.text.strip()
    if not t:
        # \quad/\qquad (em spaces) separate formulas; thin spaces do not
        return "\u2003" in node.text
    return t in _ENDS_OPERAND


def _is_blank(node: MNode) -> bool:
    return isinstance(node, Lit) and not node.text.strip()


def _attach_nary_bodies(row: Row) -> None:
    """TeX reads ``\\sum_i e_i \\sigma`` as the sum of ``e_i \\sigma``: move each
    n-ary operator's operand (up to the next binary operator, relation or wide
    space at the same level) into its body. An empty ``m:e`` shows as a dotted
    placeholder box in Word."""
    items = row.items
    out: list[MNode] = []
    i = 0
    while i < len(items):
        node = items[i]
        i += 1
        _attach_in_children(node)
        # ``{\\sum_{i}} e_i``: the braces end at the operator, its operand follows
        target = _trailing_nary(node)
        if target is not None:
            body: list[MNode] = []
            depth = 0  # bare brackets are separate leaves: break only outside them
            while i < len(items):
                nxt = items[i]
                delta = _bracket_delta(nxt)
                if delta < 0 and depth == 0:
                    break  # a closer that belongs to an outer group
                if delta == 0 and depth == 0 and _ends_operand(nxt):
                    break
                depth += delta
                body.append(nxt)
                i += 1
            # leading thin spaces belong to the layout, not the operand
            while body and _is_blank(body[0]):
                out.append(body.pop(0))
            if body:
                inner = Row(body)
                _attach_nary_bodies(inner)  # nested sums
                target.body = inner
        out.append(node)
    row.items = out


def _trailing_nary(node: MNode) -> Nary | None:
    """The operand-less n-ary operator ``node`` is, or ends with."""
    while isinstance(node, Group) and node.row.items:
        node = node.row.items[-1]
    return node if isinstance(node, Nary) and node.body is None else None


def _attach_in_children(node: MNode) -> None:
    if isinstance(node, Row):
        _attach_nary_bodies(node)
    elif isinstance(node, Group):
        _attach_nary_bodies(node.row)
    elif isinstance(node, Sqrt):
        _attach_nary_bodies(node.radicand)
    elif isinstance(node, Accent | Fenced | GroupChr):
        _attach_nary_bodies(node.base if isinstance(node, Accent) else node.body)
    elif isinstance(node, Frac):
        _attach_nary_bodies(node.num)
        _attach_nary_bodies(node.den)
    elif isinstance(node, Root):
        _attach_nary_bodies(node.index)
        _attach_nary_bodies(node.radicand)
    elif isinstance(node, Sup):
        _attach_in_children(node.base)
        _attach_in_children(node.sup)
    elif isinstance(node, Sub):
        _attach_in_children(node.base)
        _attach_in_children(node.sub)
    elif isinstance(node, SubSup):
        for part in (node.base, node.sub, node.sup):
            _attach_in_children(part)
    elif isinstance(node, LimLow):
        _attach_in_children(node.base)
        _attach_in_children(node.lim)
    elif isinstance(node, Nary):
        for limit in (node.sub, node.sup):
            if limit is not None:
                _attach_in_children(limit)
    elif isinstance(node, Matrix):
        for cells in node.rows:
            for cell in cells:
                _attach_nary_bodies(cell)
