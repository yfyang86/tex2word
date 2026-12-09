# Changelog

All notable changes to **tex2word** are recorded here. tex2word converts LaTeX
to editable Word (`.docx`) with native OMML math and live fields; see
[`README.md`](README.md) for the feature overview.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Unreleased — a real paper, end to end (arXiv:2405.06394)

An ICLR-style paper converted with 98% of its formulas native (3 of 195 fell
back without the optional MathML package), 14 warnings, and every citation
printed as its raw `.bbl` label. It now converts with **193 of 193 formulas as
native OMML and no warnings** (the other two are in a block the paper
comments out with `\if0`, which is now skipped), and the numbers of every
figure, table, section and equation reference match the PDF. Each fix below
was checked against pdfLaTeX.

The paper then seeded [texprobe](https://github.com/yfyang86/texprobe): its
constructs, with every word of the text replaced by a placeholder, became
**124 probes**, each compiled by LaTeX. They found four more bugs (equations
beside a figure's image, `{\sum_i}` in braces, a heading command inside a
box, `\label` inside `\caption{…}`); 1.2.0 fails 5 of the probes, this version
none. The probes are now part of the test suite
(`tests/test_arxiv_corpus.py`). The synthetic-probe baseline drops from 115
to 43 known failures (the 72 `\citealp` probes).

### Fixed

- **Math is native OMML without the MathML package.**
  - `\textcolor`, `\color`, `\mathcolor` in formulas colour the runs (named
    colours, `[HTML]`/`[rgb]` models, `!` mixes, colours the document defines);
    `\colorbox` keeps its content.
  - `\/`, `\allowbreak`, `\nobreak`, `\relax` print nothing; `~` is a space,
    not a tilde.
  - amsmath's capital accents (`\Bar`, `\Hat`, `\Tilde`, `\Vec`, `\Dot`, …).
  - A font or colour command reaches the whole group: `\mathbf{x_{T+1}}` is
    bold in the subscript too.
  - `{\sum_{i}} e_i`: the operand after the braces belongs to the sum (it
    was an empty box in Word).
- **natbib citations** follow natbib, not the label in the `.bbl`.
  - A `.bbl` label `Short(Year)Long` is split; `\citep` prints
    "(Weston et al., 2014; Bengio, 2013)", not "Weston et al.(2014)Weston,
    Chopra, and Bordes". chicago's `\citeauthoryear`, harvard's
    `\harvarditem`, astron's and named's labels are read too, and apalike's
    "Jones et al., 1990" when natbib is loaded.
  - `\citealp`, `\citealt`, `\citeyearpar`, starred forms (full author
    list), `\citeauthor`/`\citeyear` with several keys.
  - `\cite` is textual in author-year mode ("Bengio (2013)") and
    parenthetical once it has an optional argument.
  - Notes: `\citet[see][p. 3]{a,b}` repeats the pre-note per work; same
    authors share the name ("2004a,b", "2004a, 2005").
  - Punctuation: package options (`round`, `square`, `comma`, `numbers`, …),
    `\setcitestyle`, `\bibpunct`, `\citestyle`, also when a local style file
    sets them, and natbib's presets for the bibliography style when none of
    those chose (plainnat → "[Jones et al., 1990, Smith, 1991]", agsm →
    "(Jones et al. 1990, Smith 1991)", plain → numbers).
  - Numeric mode: `\citet` names the authors ("Jones et al. [3]"), works of
    the same authors share the name ("[2, 3]").
- **Reference lists**: a `.bbl` or `thebibliography` prints every entry it
  holds and numbers them by position (uncited entries were dropped and the
  rest renumbered). `\penalty0` prints nothing, `\url{…}` has no angle
  brackets, "2004a" has no space before the letter.
- **`\label` inside `\caption{…}`** names its own float. It was bound to
  the float before it, so `\ref` printed the previous number.
- **A figure with images in one table row and their captions in the next**
  pairs them in order (the first caption went to the last image).
- **A figure with an image and equations (or a table) beside it** keeps
  both; the equations were dropped.
- **`\if0 … \fi`** (a common way to comment a block out) is skipped, as are
  `\if` on two literal characters and `\ifnum` on literal numbers. A removed
  block no longer leaves a paragraph break behind.
- **NFSS font selection**: `\usefont{enc}{fam}{b}{n}`, `\fontseries`,
  `\fontshape` become bold/italic/small caps; `\hfil` and other glue print
  nothing.
- **`\@title`, `\@author`, `\@date`** used in the body (through
  `\let\mytitle\@title`) print what `\title{…}` stored.
- **The title block has no date** when the conference style's `\maketitle`
  prints none (ICLR, ICML, NeurIPS, ACL, … or a local style file).
- **A heading command inside a box or a box title** (`\paragraph` in a
  `\parbox`) prints its title in bold instead of leaking as LaTeX.

### Changed

- `\usepackage[authoryear]{natbib}` with `plainnat` prints square brackets
  and commas, as LaTeX does (it printed "(Knuth, 1984)").

## 1.2.0 — what the TeX oracle found (issues #47–#54)

[texprobe](https://github.com/yfyang86/texprobe) builds every synthetic probe
with a real LaTeX engine and compares the PDF with the Word text. On 1.1.0 it
flagged 360 probes the generic oracles pass. These fixes clear 331 of them,
and the generic-oracle baseline (115) is unchanged.

### Fixed

- **Display math numbering** (#47).
  - `\tag{A}` prints "(A)" and `\tag*{A}` prints "A"; `\notag` and
    `\nonumber` lines get no number and don't advance the counter.
  - `\ref` to a tagged line gives "A"; `\eqref` gives "(A)".
  - `multline` numbers its last line only (it numbered every line).
  - A plain `\ref` to an equation prints "1", not "(1)". Only `\eqref`,
    `\labelcref` and cleveref add the parentheses.
- **`\pageref`** (#48): the cached result is 1 plus the page breaks before
  the target, not the placeholder "0".
- **The abstract's heading** (#49).
  - It is printed the way the class does: "Abstract" above it (article,
    report, elsarticle, …), run-in "**Abstract.**" (amsart, llncs), or
    IEEEtran's "***Abstract*—**". REVTeX, letter and beamer print none.
  - The name follows `\abstractname` and babel ("Zusammenfassung", "Résumé",
    …), and "摘要" under ctex.
- **cleveref names** (#50).
  - Names follow the package: "section", "table", "eq.", "fig." for `\cref`;
    "Section", "Equation" for `\Cref`.
  - `\cref{a,b}` groups and pluralises: "sections 1 and 2",
    "section 1, fig. 2 and eq. (3)". `\crefrange` gives "sections 1 to 3".
  - The `capitalise` and `noabbrev` options, and `\crefname`/`\Crefname`,
    are honoured.
  - `\autoref` uses hyperref's names ("Equation 1", "section 2").
- **siunitx numbers** (#51).
  - Digits are grouped in threes with a thin space once a part has 5 or more
    ("12 345", "0.123 456").
  - `\sisetup`, package options and per-command options are followed
    (`group-digits`, `group-separator`, `group-minimum-digits`,
    `output-decimal-marker`).
  - `S` table columns are formatted the same way.
- **Tabular column specs** (#52).
  - `\begin{tabular}[t]{…}` no longer leaks "t]" into the first cell. This
    covers nested tables, `tabular*`, `tabularx` and `tabulary` too.
  - The contents of `@{…}`, `!{…}`, `<{…}` and `S[…]` options no longer count
    as columns, and `*{n}{…}` is expanded.
- **Subtables and caption position** (#53).
  - A table caption written before the tabular is placed above the table.
  - In a table of subtables, the overall caption comes first and each panel's
    "(a) …" line keeps its position.
  - `\ref` to a panel gives "1a".
- **Smaller fixes** (#54).
  - `\setcounter`/`\addtocounter` on `section`, `subsection` and `chapter`
    renumber the following headings, and references follow.
  - `\AtBeginDocument`/`\AtEndDocument` content is printed where LaTeX prints
    it.
  - IEEEtran, llncs, acmart and sn-jnl get no title-block date, because their
    `\maketitle` prints none; amsart gets no default `\today`.
  - algorithmic/algpseudocode output matches LaTeX: "Require:"/"Ensure:"
    lines unnumbered, "end if"/"end for" lines (unless `noend`), and line
    numbers only with `\begin{algorithmic}[n]`. algorithm2e numbers its lines
    only with `linesnumbered` or `\LinesNumbered`.

## 1.1.0 — synthetic probes, journal front matter & real field numbers

A synthetic-LaTeX probe harness (below) found most of what this release
fixes: 1,552 of its ~8,000 generated documents failed on 1.0.9, 115 still do
(tracked in `tools/synth/baseline.json` and issue #45). Also fixes everything
in issue #44.

### Added

- **Synthetic probe harness** (`tools/synth`, see its README): ~8,000 small
  generated documents (every inline construct in every container, math
  inline and display, document features, 20 journal/class templates, fuzzed
  nestings) checked by generic oracles. `verify` gates on a baseline of known
  failures; `triage`, `repro`, `update` and `fuzz --save` close the
  generate → verify → fix → update loop. Runs in the test suite (smoke tier)
  and as a CI job (full catalog).

### Fixed (issue #45)

- **Journal front matter** of 13 classes/templates: acmart affiliations,
  Springer Nature `\fnm`/`\sur`/`\affil`/`\orgname`, elsarticle markers,
  `key={value}` affiliations and `\cortext`, llncs `\inst`/`\orcidID`/
  `\institute`, authblk (every preamble `\author`/`\affil`), amsart
  `\curraddr`/`\urladdr`/`\dedicatory`, IEEE `\IEEEmembership`/`\appendices`,
  KOMA `\subtitle`/`\subject`/`\publishers`/`\addsec`/`\minisec`, NeurIPS
  `\And`, ICML `\icmlauthor` & co., beamer frames, the letter class, moderncv
  and tufte `\marginnote`.
- **Table floats**: `threeparttable` (with `\tnote`), `sidewaystable`/
  `sidewaysfigure`, and several captioned minipages or subtables in one
  `table` keep their captions and labels.
- **Cached field results are real numbers**: figure/table/equation/theorem
  numbers and references used to cache "1" and "0", which is what Protected
  View, previews and other non-updating viewers show. Per-section numbers now
  also render correctly in LibreOffice.
- **Ordered lists restart**: a second `enumerate` used to continue at 4;
  enumitem `start=` and `\setcounter{enumi}` are honoured.
- **References**: `lstlisting`/`\lstinputlisting` `caption=`/`label=` and
  minted's `listing` float make a numbered "Listing N"; `\subref` prints the
  panel letter and `\ref` to a panel "1a"; a subfig `\subfloat[..\label{}]`
  label resolves.
- **TeX primitives**: `\let`, `\expandafter\def\csname…\endcsname`,
  `\@namedef`, `@`-named macros, delimited `\def\x(#1,#2)`; `\providecommand`
  no longer overrides built-in commands; user counters (`\newcounter`,
  `\stepcounter`, `\arabic`/`\roman`/`\Alph`/`\the<counter>`, …) are
  evaluated; `\newlength`/`\addtolength` are silent; `\endinput`, `\input
  file` without braces and `\subfile` work.

### Fixed (found by the probes)

- **Crash** on control characters (form feed, bell, …) in the source.
- **`%` in verbatim** (`verbatim`, `lstlisting`, `minted`, `alltt`), `\verb`,
  `\lstinline` and `\url` no longer truncates the line as a comment.
- **Block content in `\footnote`/`\marginpar`** (lists, quotes, tables,
  several paragraphs) is kept, as real paragraphs in the note.
- **A `tabular` inside a caption, heading, `\fbox`, `\textbf`, …** keeps its
  text instead of vanishing.
- **Conditionals** are resolved: `\iftrue`/`\iffalse`, `\newif` switches,
  `\ifdefined`, `\ifcsname`, `\ifthenelse`, etoolbox toggles/bools/`\ifdef`,
  `\IfFileExists`, `\@ifpackageloaded` (both branches used to be printed).
- **`\newenvironment`/`\NewDocumentEnvironment`** begin/end code is applied.
- **Spaces in `\text{ if }`** inside math are kept (and read back as `\text`).
- `\pageref` (was "page ??label"), `\citep[..][p.~3]` ("p.3"), `\url{…~user}`
  (lost `~`), `\"{\i}` (lost the letter), `\newtheorem{…}{…}[section]`
  (numbered flat).
- Supported: `\ss \o \aa \l \AE \oe \i …`, `\glqq`/`\grqq` & co.,
  `\MakeUppercase`/`\MakeLowercase`, `\parbox`, `\foreignlanguage`,
  `\selectlanguage`, `\makeatletter` in the body; `multicols`, `landscape`,
  `titlepage`, `adjustbox`, `otherlanguage` and similar wrappers are silent;
  `comment`/`CCSXML` are dropped; acknowledgments environments get their
  heading; `IEEEkeywords` and elsarticle `keyword` become keywords.

### Fixed (issue #44: the Rust port's findings)

Two real papers (a TikZ-heavy arXiv paper and an amsart economics manuscript)
converted with the Rust port surfaced these; all reproduced on 1.0.9. Two
synthetic acceptance papers (`tests/fixtures/tikz_paper`, `amsart_paper`, MIT,
from rstex2word) now cover every item.

- **Citations and `\ref` resolve everywhere**: table cells, figure/table
  captions, theorem-like blocks, `\textcolor`/size spans and the front matter
  (they kept raw keys and `??`). Both passes now walk the whole IR.
- **A second `\label` on a target is an alias** (`\label{sec:a}\label{sec:b}`),
  and a later stray `\label` no longer replaces a heading's own label.
- **Nested `\input` resolves against the main document's directory** first,
  as TeX does (`gen/outer.tex` → `\input{gen/inner}` was silently dropped).
- **`\protect\input{file}`** no longer glues the file's first word onto
  `\protect`.
- **`\def\paragraph{\@startsection…}`** (a structural command restyled
  through LaTeX internals) is no longer expanded into the headings.
- **Landscape tables** (`\rotatebox{90}{minipage + \captionof{table}}`) keep
  their caption, label and rows; `\rotatebox`, `\makecell`, `\thead` are
  transparent; `\path`/`\nolinkurl` render as monospace; `\onecolumn`,
  `\twocolumn[…]` (its argument kept), `\nobalance`, `\typeout` are silent;
  amsart `\subjclass[JEL]{…}` prints with its `\@namedef` label; an amsart
  `\thanks` before `\maketitle` is a note on the title.
- **Math**: `\sum`/`\prod`/`\int` own their operand (no empty `m:e`, which
  Word draws as a dotted box); `-` is the minus sign U+2212 (a hyphen in
  `\text{}`); `\\[2pt]`/`\\*` row spacing no longer leaks into rows;
  `\mathrm{Beta}`/`\operatorname` names are one run; digits, brackets and
  binary operators are plain math runs, so Word spaces operators and
  LibreOffice stops showing `\(`.
- **TikZ**: every picture of a figure is compiled (two stacked `\input`
  pictures in one `figure*` kept only the first); pdflatex papers compile with
  pdflatex and keep their text fonts (`times`, `newtx*`, …), Unicode ones with
  xelatex, the rest as fallbacks; `fontspec`/`xeCJK` lines are kept again for
  xelatex; figure-local `\definecolor`s reach the picture; a `\foreach \label`
  loop variable no longer replaces the figure's label; a TikZ figure only
  warns when it cannot be rendered.
- **Bibliography**: `{\small \bibliographystyle{…}\bibliography{…}}` is found,
  and natbib's `[numbers]` option wins over `plainnat`.

## 1.0.9 — box-built figures, tcolorbox styling & title-page fidelity

Driven by a real paper whose figures are built from tcolorboxes and whose
title page uses a custom class.

### Added

- **Graphic-less figures keep their body.** A `figure` with no
  `\includegraphics` and no drawing environment (tcolorboxes, minipage text, a
  framed box, a listing) dropped everything but its caption; the body now
  renders above the caption. Sibling minipages joined by `\hfill` & co. become
  a borderless side-by-side layout row. TikZ figures stay on the compile path.
- **tcolorbox styling.** `\newtcolorbox{name}[n][default]{opts}` and
  `\tcbset{name/.style={…}}` are read: box arguments are consumed and
  substituted into the options (`title={#1}`), and
  `colback`/`colframe`/`colbacktitle`/`coltitle`/`fonttitle`/`boxrule` give a
  coloured callout with a shaded title bar. Unset colours use tcolorbox's
  defaults.
- **`\captionof{figure}{…}`** inside a center/minipage makes a numbered,
  labelled figure.
- **Preamble teaser figures** (`\pretitlefigure`, `\teaserfigure`,
  `\titlefigure`) are recovered and lead the body.
- `\setheadertext`, `\titlerunning` and `\runningtitle` set the running head.

### Fixed

- **TeX spacing glue.** `\vskip -1mm`, `\kern2pt`, … printed the command and
  its length as text; they are now dropped together with their glue.
- **Icons.** Font Awesome icons (`\faEnvelope[regular]`, `\faIcon{star}`) map
  to a Unicode stand-in or are dropped instead of leaking; bbding marks
  (`\CheckmarkBold`, `\XSolidBrush`) render.
- **Redefined `\today`.** With no `\date`, the default title date now uses the
  document's own `\renewcommand{\today}{…}` rather than the real date.
- **Affiliation markers.** Base-less scripts such as `$^{*1}$`, `$^\dagger$`,
  `$^{1,2}$` are superscript text runs instead of empty-base OMML, which
  LibreOffice and other importers dropped. Real math stays OMML.
- `\quad`/`\qquad` are one/two em spaces instead of a single space.

## 1.0.8 — issue sprint (#37–#41)

Fixes for five reported issues, each with a repro.

### Fixed

- **`\today` is expanded** (#40). `\date{\today}` emitted the literal `\today`
  on the most visible line of page 1; it now expands to the current date
  (`Month D, YYYY`), and an omitted `\date` defaults to today when a title is
  present (an explicit `\date{}` stays empty).
- **CJK proofing language** (#39). `--lang zh-CN` set only the Latin half
  (`w:val`), so Word spell-checked Chinese/Japanese/Korean text as English. The
  CJK half (`w:eastAsia`) is now written for a CJK language, and defaults to
  `zh-CN` when a CJK font is in use but no language was given.
- **Multi-image figures** (#37). A `figure` with several `\includegraphics`
  kept only the last image and caption while the first `\label` won, silently
  dropping content and mismatching `\ref`s. Each image now keeps its own
  caption and label, emitted as one numbered figure per panel.
- **`\includegraphics` sizing** (#38). Relative widths (`0.5\textwidth`,
  `\linewidth`, …) now resolve against the output page's text column instead of
  overflowing; `keepaspectratio` is honoured for a `width`+`height` box; and the
  width cap is the real text column, not a hardcoded 6in that clamped explicit
  absolute widths.
- **Per-line `align` labels** (#41). Only the first line of a numbered
  `align`/`eqnarray` was bookmarked, so `\ref` to the other lines printed `??`.
  Every numbered line's `\label` is now bookmarked and referenced.

## 1.0.7 — TikZ preamble, table columns & mdframed callouts

Fixes surfaced by a real-world manuscript (a colour-styled article with TikZ
diagrams, `tabularx`/`longtable` tables, and `\newmdenv` callout boxes).

### Fixed

- **TikZ standalone compile no longer broken by header/footer preamble.** The
  filtered preamble for a standalone figure kept `\renewcommand{\headrulewidth}`
  (fancyhdr) while dropping fancyhdr itself, so **every** figure failed to
  compile with `\headrulewidth undefined`. Header/footer/page-style/`titlesec`
  layout commands are now dropped before the keep pass.
- **TikZ nodes may use content-package macros.** A node containing `\citep`
  (natbib) or `\ding` (pifont) failed the standalone compile with "Undefined
  control sequence". The kept-package allowlist now includes safe content/
  symbol/citation packages (pifont, natbib/cite, graphicx, textcomp, wasysym,
  marvosym, fontawesome, mathrsfs, dsfont, bbm, stmaryrd, …); layout/class
  packages (geometry, hyperref, fancyhdr, titlesec) are still dropped.
- **`tabularx`/`tabulary` flexible columns are counted.** An `X` column (and
  `tabulary`'s `L/C/R/J`) was dropped by the column-spec parser, so a
  `p{…}Xp{…}` table parsed with one fewer column and the fixed widths shifted
  onto the wrong columns. They are now counted as auto-width columns.
- **`longtable` column spec is parsed, not rendered as a row.** `longtable`
  isn't in pylatexenc's defaults, so its `{colspec}` leaked into the body as a
  bogus first row (with no column widths). The `[pos]{colspec}` arguments are
  now consumed and the `p{…}` widths captured.
- **`longtable` caption and repeated headers.** A `longtable`'s in-body
  `\caption` leaked as a row of literal `\caption{…}` text, and its header —
  declared twice via `\endfirsthead` + `\endhead` — rendered as two rows. The
  caption/`\label` are now pulled into the table caption ("Table N: …") and a
  single header row is kept (the foot and duplicate first-page header dropped).

### Added

- **`\newmdenv` callout boxes.** User-defined mdframed environments
  (`\newmdenv[backgroundcolor=…,linecolor=…]{name}`) now render as coloured
  callout boxes — a bordered, shaded single-cell frame using the box's own
  colours — instead of transparent text with an "unknown environment" warning.
  Boxed environments without captured colours still render as plain set-off
  quotes.

## 1.0.6 — problem sheets, cheatsheets & plain-TeX math

Support for real-world problem-sheet and cheatsheet documents (a new UAT
bundle: ProblemSet, ams-article, exam/homework sheets, the Oxford
`oxmathproblems` class, TikZ cheatsheets, and a résumé), driven by the gaps
those documents surfaced.

### Added

- **`exam` document class.** `questions`/`parts`/`subparts` environments and
  `\question`/`\miquestion`/`\part`/`\subpart` markers (with an optional
  `[points]`) render as nested numbered lists, instead of colliding with
  `\part` sectioning (which produced garbage like "Part I D"). A question that
  leads straight into its `\parts` still gets its own number above the
  `(a)/(b)/(c)` sub-items. Solutions are hidden unless `\printanswers` is set,
  matching the compiled sheet. The Oxford-style title block is recovered from
  `\course`/`\sheetnumber`/`\oxfordterm`/`\sheettitle`.
- **TikZ "cheatsheet" content boxes.** The idiom of `\node{…minipage…}` content
  boxes plus a `\node[fancytitle]{Title}` (no drawing primitives) has its text
  and math recovered — titles become headings — rather than being dropped as an
  empty graphics placeholder when no TeX engine is present. Real diagrams (with
  `\draw`/`\fill`/…) are still routed to the image/compile path untouched.
- **Plain-TeX math.** `\halign` systems of equations inside `\[ … \]` (wrapped
  in `\centerline{\hbox{\vbox{\openup…\jot …}}}`) convert to an `array`; `\cr`
  is treated as a matrix/array row separator; the math-class wrappers
  `\mathbin`/`\mathrel`/`\mathop`/`\mathord`/`\mathopen`/`\mathclose`/
  `\mathpunct`/`\mathinner` render their content transparently (they only affect
  spacing).
- **Symbols.** Normal-subgroup relations (`\vartriangleleft`/`\trianglelefteq`/
  `\ntrianglelefteq`/…), `\nmid`/`\nparallel`/`\smallsetminus`, and the
  restriction/harpoon glyphs (`\restriction`/`\upharpoonright`/…). The `\/`
  italic correction is a silent no-op.

## 1.0.5 — TikZ preamble fix

- **TikZ compile no longer broken by a multi-line preamble macro.** The
  standalone-figure preamble filter was line-based, so it kept only the opening
  line of a multi-line `\newcommand{\box}[3]{ … }` and left an unbalanced `{` —
  corrupting the preamble and making **every** TikZ figure's compile fail. It now
  captures the full brace-balanced definition. (A `remember picture, overlay`
  page-overlay picture — a logo/watermark referencing `current page` — still
  can't be built as a standalone figure and degrades to a placeholder; that is
  inherent, not a preamble bug.)

## 1.0.4 — multi-column layout + code-review fixes

### Added

- **Multi-column body layout.** `\documentclass[twocolumn]` (and `\twocolumn` /
  `multicols{N}`) is detected and the body flows in N Word columns; the
  `--columns N` flag / `columns=` argument still overrides. A **starred float**
  (`figure*`/`table*`) and the **title/abstract** span the full page width,
  realised with continuous section breaks that switch the column count around
  each spanning region. *Limitation:* a mid-document `\onecolumn`/`\twocolumn`
  switch is not modelled — the largest column count seen applies to the whole
  body.

### Fixed

- **Misplaced environment star normalized.** The common typo `\begin*{figure}` /
  `\end*{figure}` (the star belongs on the name: `\begin{figure*}`) is now
  normalized, so such floats are still recognized as spanning and don't leak a
  spurious `\caption` warning.

Fixes from an in-depth code review of the 1.0.2/1.0.3 changes.

- **`\iffalse … \else … \fi` keeps the `\else` branch.** The block remover dropped
  *both* branches; it now drops only the false branch and preserves the `\else`
  branch, with nested `\else` correctly scoped to its own conditional.
- **Aligned math matrices pad ragged rows.** An `aligned`/`align` block with a
  short line declared N columns but emitted fewer cells on that row, producing a
  ragged `m:m` that Word could misrender; every row is now padded to the column
  count.
- **`\multicolumn`+`\multirow` cells merge with the correct width.** A cell that
  was both spanned the wrong number of columns on its `vMerge` continuation rows
  (it used the next row's cell width); the originating colspan is now tracked.
- **Nested single-column `tabular` with block content is no longer flattened.**
  The line-stacking flatten dropped non-paragraph blocks (display math, nested
  lists); such cells now keep their content instead of silently losing it.
- **Robustness:** code-listing `[options]` and `\DeclareMathOperator` bodies now
  tolerate two levels of nested braces (`[caption={\textbf{C}}]`,
  `\mathbb{\mathcal{E}}}`); the math env-delimiter scanner is bounds-safe at
  end-of-string (and de-duplicated into one helper).

## 1.0.3 — generated colour-table support

Continued real-paper robustness, driven by a generated-colour-table paper
(arXiv:2606.24775) whose taxonomy table couldn't convert.

- **`\ding{N}` (pifont dingbats) now render as Unicode.** Check/cross marks and
  the circled-digit ranges (`\ding{182}` → ❶, …) — used as level markers all
  over generated tables — were dropped as an unsupported macro; they now map to
  the matching Unicode glyph.
- **`\multirow` nested inside `\multicolumn` is unwrapped.** Generated colour
  tables write `\multicolumn{1}{c|}{\multirow{-2}{*}{…}}`; both wrappers are now
  peeled so the content survives (no warning) and both the column span
  (`w:gridSpan`) and row span (`w:vMerge`) are captured. A negative row span
  (`\multirow{-N}`, content anchored in the bottom row) keeps its content without
  attempting a top-down merge.
- **Single-column nested `tabular` line-stacking flattens to line breaks.** The
  `\begin{tabular}{@{}c@{}}a\\b\end{tabular}` idiom inside a cell became a nested
  table *per cell*; it now flattens to one paragraph with line breaks (one table
  instead of dozens).
- **`\shortstack{a \\ b}`** renders as stacked lines.
- **`\iffalse … \fi` blocks are dropped.** Content commented out with this TeX
  conditional (often whole sections) was wrongly included; nested `\if…`/`\fi`
  are tracked so the matching `\fi` closes the block.
- **User `\newtcolorbox` callout environments** (e.g. a paper's `findingbox`)
  render as set-off quote blocks instead of an "unknown environment" warning.
- **ACM front-matter macros** (`\country`/`\city`/`\institution`/`\authornote`/…)
  are consumed instead of leaking their arguments as body text.

## 1.0.2 — real-paper robustness (macros, theorems, tables, cross-refs)

A robustness pass driven by real arXiv papers whose custom preambles and tables
sent content to the lossy fallback path. Highlights: local-package macro/theorem
collection, alignment-environment and operator math fixes, `\multirow`, and
cross-references to list items. Also hardens TikZ compilation against
shell-escape injection.

- **Cross-references to `enumerate` items now resolve.** An `\item\label{rq:x}`
  attaches to the list item, and `\ref{rq:x}` emits a live `REF \r` field that
  returns the item's auto-numbered list number (so `RQ\ref{rq:x}` renders
  "RQ2"). Previously the label was dropped and the reference rendered as `??`.
- **Custom `\newtheorem` environments defined in a local package now work.**
  Declarations split into a `\usepackage`d local `.sty` (a paper's
  `MyPreamble.sty`) were never collected, so `\begin{THM}…` was treated as an
  unknown/transparent environment with no "Theorem N" heading and broke every
  `\ref` to it. Those `.sty` sources are now scanned; wrapped display titles
  (`\newtheorem{THM}{\textbf{Theorem}}`) are cleaned to "Theorem"; and a shared
  counter (`\newtheorem{LEM}[THM]{Lemma}`) now numbers against the shared
  environment, so THM/LEM/PRP/… form one running sequence as in LaTeX.
- **`\multirow{n}*{content}` (unbraced `*` width).** The common form where the
  width is written as a bare `*` instead of `{*}` left only two brace groups and
  fell through to an "unsupported inline macro" warning that dropped the cell.
  It now sets the row span (`w:vMerge`) and keeps the content.
- **`\beginappendix`** (and other class wrappers around `\appendix`) switch later
  sections to lettered appendix numbering instead of warning as unsupported.
- **Unbraced single-token `\newcommand` bodies now expand.** The idiom
  `\newcommand\CAL\mathcal` (unbraced name *and* unbraced control-sequence body,
  e.g. `\BE\textbf`, `\BB\mathbb`, `\RM\mathrm`) was silently dropped, so the
  alias leaked into the output and any math using it fell back to raw LaTeX.
- **`\DeclareMathOperator` with a braced body / in a local package.** A body
  containing a group such as `\DeclareMathOperator*{\Exp}{\mathbb{E}}` was not
  rewritten (the scan stopped at the inner brace), and operators declared inside
  a `\usepackage`d local `.sty` weren't harvested at all — both left the operator
  undefined and sent the formula to raw. They now convert to native OMML.
- **`\qedhere` in display math is dropped.** amsthm's end-of-proof QED-placement
  command has no OMML equivalent; it was aborting the whole block to raw.
- **`align`/`align*`/`gather`/… wrapped in display or `\left\{…\right.` now render
  fully.** When one of these alignment environments appeared *inside* `\[…\]`,
  `$$…$$`, or a `\left\{…\right.` system, the math parser didn't recognise it and
  the fallback path silently dropped almost all the content (a braced system
  could render as just `{`). They're now parsed as column-aligned matrices, and
  they keep the classic `array{rl}` justification (relation signs line up at the
  `&`) — matching the multi-line display path, which previously diverged.
- **TikZ rendering hardened against shell-escape injection.** The standalone
  compile now runs the TeX engine with `-no-shell-escape` (and `shell_escape=f`/
  `openout_any=p` in the environment), so a malicious `\write18`/`\immediate`
  in a figure's source can't execute shell commands during conversion.
- **booktabs `\cmidrule(lr){2-3}` in math arrays.** The optional `(l/r/lr)` trim
  modifier is now consumed alongside the `{a-b}` span, instead of leaking `(lr)`
  into the rendered matrix.
- **Code-listing options with braced brackets.** An `[options]` value such as
  `[caption={[Fig.1] x}]` (a `]` nested inside a braced value) no longer
  truncates the option scan at the inner `]` and leak `}]` plus the code as a
  runaway listing.
- **Array/table rules in math no longer abort the block.** `\hline` (and
  `\cline`/`\toprule`/`\midrule`/`\bottomrule`/`\hdashline`) inside a math
  `array`/matrix have no OMML equivalent and were raising MathUnsupported,
  dumping the whole block to raw `\[ … \]`. They're now dropped, so block
  matrices with rules (and the `|` column separators around them) convert.

## 1.0.1 — alignment-environment math fixes

- **Alignment environments in display math now convert.** A bare
  `\begin{aligned}`/`gathered`/`split`/`multlined` block (no `$$`/`\[`, as real
  copy-pasted/OCR'd papers often have) was parsed as text, leaking `\frac`/`\int`
  as raw inline; these are now treated as display math. And `aligned`/`array`
  wrapped in `$$…$$` or `\[…\]` no longer falls back to raw — the block splitter
  is `\begin…\end`-aware, so a `\\`/`&` inside an environment isn't mistaken for a
  line/column separator and the whole environment is parsed directly.
- **Release safeguard.** The `release.yml` build now fails fast if the pushed git
  tag (`vX.Y.Z`) doesn't match `pyproject`'s version, preventing a stale-tag
  publish of the wrong/duplicate version.

## 1.0.0 — first stable release

tex2word reaches **1.0**: a production-grade, cross-platform LaTeX → editable
Word (`.docx`) converter with native OMML math, live auto-renumbering fields,
CJK/XeLaTeX support, TikZ figure rendering, and a robustness pass driven by real
books. Published on PyPI as `tex2word` (MIT).

### TikZ / PGF figures rendered to images
- A figure whose content is a `tikzpicture`/`pgfpicture`/… is compiled with an
  available TeX engine (tries `xelatex` → `lualatex` → `pdflatex` until one
  produces a PDF, so partial installs still work), cropped via `standalone`, and
  rasterised to PNG with the `pdf` extra. The document preamble is filtered to
  the parts a picture needs. Without a usable toolchain the figure degrades to
  **caption-only** (no developer-facing "figure omitted" placeholder), and the
  report says exactly why (no engine / missing `tex2word[pdf]` / compile error).

### Real-document robustness (found converting a `ctexbook` + `xeCJK` book)
- **Code listings no longer swallow the document.** A `$` in `lstlisting`/
  `minted` code (R's `df$col`) used to open math mode and run to end of file.
  These are normalised to `verbatim`, dropping `[options]`/minted `{lang}` —
  and this now applies to listings pulled in via `\input`/`\include` too (the
  flattening was reordered to run first).
- **Old-style font declarations** — `{\bfseries …}`/`{\bf …}`/`{\it}`/`{\tt}`
  (incl. unbraced block-level use) now apply instead of leaking `\bf` literally;
  and inside math `{\rm Lik}` is honoured like `\mathrm{…}` (it used to dump the
  whole `align*` block to raw `\[ … \]`).
- **Block-level (unbraced) `\color`/font declarations** are scoped to the run of
  inlines that follow, like the braced form.
- **Layout/front-matter commands dropped** — `\begingroup`/`\endgroup`,
  `\AddToShipoutPicture{\put…}`, `\newcounter{}[]` no longer leak (cover pages).
- **`\text`/`\mbox` outside math** render their argument instead of leaking.

## 0.9.1 — CJK support (XeLaTeX/xeCJK)

- **CJK support (XeLaTeX/xeCJK).** `\setmainfont`, `\setCJKmainfont`,
  `\setCJKsansfont` and `\setCJKmonofont` are detected from the preamble and
  applied to the Word styles: the Latin font becomes the `ascii`/`hAnsi` default
  and the CJK font the `eastAsia` default (in `docDefaults`), with the CJK sans
  font on heading/title styles and the CJK mono font on Source Code — so CJK text
  renders in the intended font. CJK inside math (`\text{…}`/`\mbox{…}`) is also
  tagged with the East-Asian font on its OMML runs, so formula CJK renders in the
  CJK font instead of a fallback. The choices round-trip back to a XeLaTeX
  preamble. Tested for Chinese in tables, formulas, headings, lists and footnotes
  (`test_cjk_context.py`), plus a LibreOffice render smoke gated on a CI lane that
  installs LibreOffice + `fonts-wqy-zenhei` (`test_cjk_render.py`).

## 0.9.0 — broader LaTeX coverage

Folds in a large batch of front-end coverage and fidelity work, with the test
suite roughly doubling (now 715 tests passing). Highlights from the new tests:
hyperref/`\nameref`, `\index`, glossary entries & `\printglossary`, `csquotes`
(inline + block) and `\enquote`, `endnotes`, `\marginpar`, `epigraph`,
`wrapfigure`, `\substack`, `\nicefrac`, `siunitx` ranges, `\DeclareMathOperator`,
`\lstinline`/`\lstinputlisting`, ORCID author metadata, running heads, language
detection, and more. Packaging is unchanged (MIT, published as `tex2word`).

- **UAT fixtures committed.** The real-paper acceptance suites
  (`tests/uat/arXiv-…`) now ship with the repo, so CI runs the full suite
  (the previous UAT exclusions in `ci.yml` are removed).
- Added `tests/conftest.py`, a `.pre-commit-config.yaml`, and `.python-version`.

## 0.8.2 — rename to `tex2word`

- **Renamed the package `latex2word` → `tex2word`.** The import package
  (`import tex2word`), the CLI command (`tex2word convert`), and the source tree
  (`src/tex2word/`) are now all `tex2word`, matching the PyPI distribution —
  there is a separate, unrelated `latex2word` project on PyPI to avoid. The
  `[tool.uv.build-backend] module-name` override added in 0.8.1 is no longer
  needed and was removed.
- **Fixed `tex2word --help`.** An unescaped `%` in the `benchmark` subcommand's
  help text crashed argparse (`unsupported format character`); now escaped.

## 0.8.1 — PyPI packaging & release tooling

First public PyPI release. No functional changes to the converter — this release
makes the project installable from PyPI and publishable from CI.

- **Distribution published as `tex2word`.** The PyPI distribution name was set to
  `tex2word` (matching the repository); the import package and CLI command were
  still `latex2word` at this point, with `[tool.uv.build-backend] module-name`
  pointing the build backend at the module. The full rename lands in 0.8.2.
- **MIT licensed.** Added a top-level [`LICENSE`](LICENSE) and PEP 639 metadata
  (`license = "MIT"` + `license-files`).
- **Complete packaging metadata.** Author/maintainer, `readme`, keywords, trove
  classifiers, and project URLs (Homepage/Repository/Issues/Changelog).
- **Documented install extras.** `pip install "tex2word[pdf,mathml,csl,mathimg]"`.
- **CI workflow.** ruff + mypy + pytest on Python 3.12 and 3.13, plus an
  sdist/wheel build gated by `twine check`.
- **Release workflow.** Pushing a `vX.Y.Z` tag builds and publishes to PyPI via
  Trusted Publishing (OIDC — no stored token) and cuts a GitHub release. Actions
  pinned to the Node-24 majors (`actions/checkout@v5`, `astral-sh/setup-uv@v6`).
- **Docs.** Fixed broken internal links, corrected the author line, and added
  PyPI install instructions to the README.

## 0.8.0 — templates, collaboration round-trip & class breadth

The v3 arc's first cut: adopt Word templates, round-trip Word reviews (tracked
changes + comments), deepen reconcile, and broaden document-class/bibliography
support — plus a permissive (zero-GPL) dependency posture. 531 tests, ruff +
mypy clean.

- **biblatex support (V5-11).** `\addbibresource{refs.bib}` (preamble or body) +
  `\printbibliography` are now recognised alongside the classic
  `\bibliography`/`bibtex` flow, so biblatex documents get their citations and
  reference list resolved.
- **Structured title blocks: authors, affiliations, keywords (V5-10).**
  `\author{A \and B \and C}` yields **one author per `\and`**; `\institute` /
  `\affiliation` / `\affil` / `\address` / `\email` render as **affiliation
  lines**; `\inst{n}` / `\IEEEauthorrefmark{n}` become superscript markers;
  IEEEtran `\IEEEauthorblockN`/`\IEEEauthorblockA` content is preserved; and
  `\keywords` / `\IEEEkeywords` render a **Keywords** line. All work in the
  preamble or body and round-trip.
- **Semantic round-trip tags for bibliography & figures (V5-4).** The reference
  list and each figure are emitted inside tagged block content controls
  (`w:sdt`), so the round-trip reader recovers them as one `ir.Bibliography` /
  `ir.Figure` — a **sub-figure grid now round-trips as a Figure instead of a
  table** (closes root-cause C3), and the reference text is preserved. The reader
  also **descends into any Word content control**, so content inside
  template/field controls is no longer dropped.
- **Original label names restored on read-back (V5-5).** Sanitised Word bookmarks
  map back to the source label keys: with a manifest, `to_latex` builds an exact
  bookmark→key map (so `\ref` keys are the originals); without one, a heuristic
  reverses common cross-ref prefixes (`eq_e` → `eq:e`, `sec_intro` → `sec:intro`)
  and leaves unknown prefixes untouched.
- **Inline reconcile for mixed paragraphs (V5-5).** A prose edit in a paragraph
  that also contains inline **math** (or footnotes/images) is now merged
  *inline*: the edited words are taken from Word while the **exact manifest
  LaTeX** of the math/footnote/image is kept (no lossy OMML round-trip). It
  splits both paragraphs at their semantic nodes, takes a prose segment from Word
  only where it actually changed, and **falls back to the manifest** paragraph
  whenever it can't merge safely (a `Ref`/`Cite` whose rendering injects prose, a
  changed/extra semantic node) — so unedited paragraphs round-trip to identity.
- **`\todo` → Word comments (V5-3, forward).** `\todo{…}` (todonotes) and
  `\comment`/`\note` (changes) become native Word **review comments**
  (`comments.xml` + anchors), so notes written in LaTeX show up in the Word
  reviewing pane. Completes the comment round-trip loop (LaTeX `\todo` → Word
  comment → back to a `% comment:` line, without duplication through reconcile).
- **Recover Word comments (V5-3).** Review comments (`comments.xml`) are read at
  their anchors and surfaced in LaTeX as `% comment: [author] …` lines, so a
  reviewer's notes aren't lost on the way back. Comments are newline-wrapped so
  they never comment out real text, and they **survive reconcile** — a note on an
  otherwise-unchanged paragraph is grafted onto the kept manifest block.
- **Accept Word tracked changes on read (V5-3).** Reading a `.docx` now accepts
  Track Changes: inserted runs (`w:ins`/`w:moveTo`) are kept, deleted runs
  (`w:del`/`w:moveFrom`) are dropped. So a document a co-author reviewed in Word
  with Track Changes round-trips back to LaTeX as if every change were accepted —
  including through reconcile.
- **Reference Word templates (V5-1).** `tex2word convert … --reference-doc
  TEMPLATE.docx` adopts a journal's or organisation's Word template: the output
  uses the template's **styles** (its `Heading 1`/`Title`/`Caption`/… win;
  tex2word's custom styles like `SourceCode` are merged in so nothing renders
  unstyled), its **theme** (fonts/colours), its **page geometry** (size +
  margins), and its **headers/footers** (running titles + page numbers, **plus
  header/footer logos** — PNG/JPEG/EMF images are carried and namespaced under
  `media/tmpl/`; a part with an unsupported/missing sub-resource is skipped so no
  relationship dangles) — while keeping our live `SEQ`/`REF`/`TOC` fields intact.
  An unreadable reference warns and falls back to the built-in styles.
- **No GPL/AGPL dependencies.** The optional `pdf` extra's PDF rasteriser was
  swapped from **PyMuPDF (AGPL-3.0)** to **pypdfium2 (Apache-2.0/BSD, Google
  PDFium)** + Pillow — both permissive. `backend/raster.py` and the
  `render_check` PDF inspector now use PDFium; tests author fixture PDFs with
  matplotlib. tex2word is now MIT with only Apache-2.0/BSD/MIT/PSF/HPND deps on
  every install path.

## 0.7.0 — round-trip reconcile by default

Word→LaTeX reconcile is now the default, with a signature-stable + edit-safe
merge; the LaTeXML front-end runs end-to-end; the foreign-docx reader recovers
every structured block. 487 tests, ruff + mypy clean.

- **Round-trip reconcile is on by default.** `to_latex` now merges Word edits
  against the manifest by default (was opt-in). A **manifest-biased anchored
  merge** makes it both *signature-stable* — an unedited `.docx` reconciles to
  **identity** (byte-for-byte the original LaTeX; all 7 corpus/UAT docs, CI-gated)
  — and *edit-safe*: prose edits are picked up, but a lossless manifest block is
  never replaced by a lossy read-back. Supporting work: prose-only / synonym-
  folded / citation-artifact-stripped block signatures, `Table N:` caption and
  `Abstract` recovery in the reader, and a `book`-flag fix in the merge path.
  Pass `--no-reconcile` (CLI) / `reconcile=False` for the manifest verbatim.
- **LaTeXML front-end now runs end-to-end (V4-3).** Fixed the silent fallback:
  `run_latexml` wrote to `--dest=-`, which this LaTeXML treats as a *filename*
  (not stdout), so it captured 0 bytes and always fell back to the pure parser.
  It now writes to a temp file and reads it back; the advisory `real-tool` CI
  lane confirms `--frontend latexml` converts all five corpus docs
  (`latexml-ok`), each schema-valid. Still **experimental** (the pure parser
  stays the validated default).
- **Reader recovers algorithm boxes and description lists (V4-16).** The
  foreign-docx reader now maps an `Algorithm N:` ruled box (single-cell table of
  `SourceCode` lines) back to `ir.Algorithm` (caption/label, per-line indent and
  line numbers recovered), and an indented bold-term + definition paragraph back
  to a `description` `ir.ItemList`. With **every structured block now
  recovered**, the round-trip reconcile path is ready to flip on by default.

## 0.6.2 — round-trip depth, perf, tooling

The v2 "tail": reader recovery, performance, citations, packaging, and a
quantitative baseline. 470 tests, ruff + mypy clean.

- **Reader recovery (V4-16/17).** The foreign-docx reader now recovers
  **theorems/proofs** (in addition to figures/quotes/code), and field-based
  citations from **Zotero**, **Mendeley** and **EndNote** map back to `\cite`
  (foreign Word equations and tables already round-tripped).
- **Performance (V4-19).** Identical images are embedded once (content-hash media
  dedup), and the image-math fallback is memoised.
- **Quantitative benchmark (V4-4).** `tex2word benchmark <dir>` reports
  math-OMML %, validity, warnings and aborts (text + JSON), with
  `--fail-on-regression`; CI-gated over the corpus + UATs. Baseline: **100%
  native-OMML math, 100% valid, 0 aborts.**
- **Reproducible builds (V4-18).** The manifest timestamp honours
  `SOURCE_DATE_EPOCH` → byte-identical output.
- **Packaging (V4-20).** `.pre-commit-config.yaml` and a tag-driven PyPI
  `Release` workflow (Trusted Publishing).
- **Front-end honesty.** The default **`pure`** parser is the validated engine;
  `--frontend latexml` is marked **experimental** — an advisory `real-tool` CI
  lane (V4-3) showed it silently falls back, so it is not yet proven end-to-end.

## 0.6.1 — fidelity fixes (real-paper driven)

A patch of forward-conversion fidelity fixes, several driven by a third
real-paper UAT (arXiv:2605.23904v2). 452 tests, ruff + mypy clean.

- **Nested table grids.** A `table*` whose tabular(s) sit inside
  `\resizebox{…}{…}{\begin{minipage}…}` (the "grid of sub-tables" layout) is now
  recovered as real tables instead of dumped as raw LaTeX. `\resizebox`/
  `\scalebox`/`minipage` are transparent containers; block environments inside a
  `{…}` group (e.g. `{\footnotesize \begin{verbatim}…}`) are descended into.
- **`\hphantom`/box macros.** `\phantom`/`\hphantom`/`\vphantom`/`\rule` print
  nothing (no more raw leaks from delta-cell macros); `\mbox`/`\fbox`/`\raisebox`
  emit their content; `\fontsize`/`\selectfont`/`\FloatBarrier`/… are no-ops.
- **`verbatim` bodies.** Fixed an empty-`CodeBlock` bug — code/prompt listings
  (incl. inside a font-size group) now carry their content.
- **Colour `!`-mixes.** `blue!8` is computed (light blue) instead of collapsing
  to base `blue`; `red!40!blue` left-folded.
- **Inline images.** An `\includegraphics` in running text embeds inline (icon/
  logo) instead of forcing a block figure; standalone images stay figures.
- **Round-trip reader.** The foreign-docx reader recovers `Figure`/`Quote`/
  `CodeBlock` blocks (was: flattened to paragraphs).
- **Reproducible builds.** The manifest timestamp honours `SOURCE_DATE_EPOCH`;
  with it set, output is byte-identical (the ZIP was already deterministic).

## 0.6.0 — v2 "trust & depth"

The v2 arc: earn the fidelity claims with real verification, then deepen math,
document, and citation features. 425 tests, ruff + mypy clean.

### Verification (the v2 headline)
- **ECMA-376 content-model validation (V4-2).** `validate.py` now checks the
  child-ordering of the run/paragraph/table property elements (`w:rPr`/`w:pPr`/
  `w:tblPr`/`w:trPr`/`w:tcPr`) against the schema sequence, plus key enum and
  integer attribute values — offline and CI-gated. It immediately caught and
  fixed 6 real ordering bugs in the shipped `styles.xml`.
- **Visual rendering gate (V4-1).** A blocking CI lane renders the corpus through
  LibreOffice and smoke-checks the PDFs (page count + text) via PyMuPDF —
  appearance-level verification, not just structure. `tex2word.render_check`.

### Math
- **`align`/`aligned` alignment (V4-9).** Multi-line aligned math lines up at the
  `&` (a column-justified matrix); single-numbered `equation`+`aligned` keeps one
  number; numbered top-level `align` keeps per-line numbers.
- **Colour and size on math runs.** `\textcolor{red}{$x$}` and `{\large $x$}` now
  style the equation.
- **`mathtools`/`physics` built-ins (V4-11).** `\abs`/`\norm`/`\ceil`/`\floor`/
  `\set`/`\ket`/`\bra`/`\braket`, `\dv`/`\pdv`/`\dd` — used when not user-defined.
- **`siunitx` (V4-11).** `\si`/`\unit`/`\SI`/`\qty`/`\num`/`\ang` → Unicode units
  and numbers (`\SI{9.81}{\meter\per\second\squared}` → `9.81 m/s²`).

### Document structure
- **Table of contents (V4-12).** `\tableofcontents`/`\listoffigures`/
  `\listoftables` → live Word `TOC` fields.
- **Book structure (V4-15).** Book/report documents make `\chapter` the top
  numbered level (sections nest `1.1.1.1`, `Heading1`–`Heading5`); `\appendix`
  switches to lettered headings (`A`, `A.1`); `\part`, `\frontmatter`/
  `\mainmatter`/`\backmatter` accepted.
- **Glossaries/acronyms (V4-15).** `\newacronym` + `\gls`/`\acrshort`/`\acrlong`/
  `\acrfull` (capitalised/plural variants, first-use full form).
- **Table polish (V4-13).** `\cmidrule`/`\cline` partial rules (incl. the `(lr)`
  trim) → per-cell borders; `>{}` column-alignment processors; nested tables.

### Citations
- **Real CSL engine (V4-14).** Optional `csl` extra (`citeproc-py`): `--csl
  STYLE.csl` formats citations and the reference list against a CSL style, with
  the built-in heuristic as a graceful fallback. `\nocite{key}`/`\nocite{*}`.

### Meta
- `csl` packaging extra; this changelog.

## 0.5.0 — V4 inline/table/math fidelity

The fidelity layer real papers need, on top of the V1–V3 pipeline.

- **Colour.** `\textcolor`/`\color`/`\colorbox`/`\fcolorbox`/`\definecolor`/
  `\colorlet`; `rgb`/`RGB`/`HTML`/`gray`/`cmyk` models + `!`-mixes; composes with
  emphasis; group-scoped.
- **`\includegraphics` options.** `width`/`height`/`scale` (extent), `angle`
  (rotation), `trim`+`clip` (crop); source path as image alt-text.
- **Text spans.** `\textsuperscript`/`\textsubscript` (`w:vertAlign`),
  `\sout`/`\xout` (`w:strike`), `\uline` (underline), `\hl` (`w:highlight`),
  font-size groups `\tiny`…`\Huge` (`w:sz`).
- **Tables.** `\cellcolor`/`\rowcolor` shading (`w:shd`), `p{}` column widths.

Everything round-trips (IR ↔ LaTeX ↔ docx).

## 0.1.0 – 0.4.x — foundation (V1–V3)

Pre-changelog. The `front-end → IR → OOXML` pipeline: native OMML math, live
`SEQ`/`REF`/`PAGEREF`/`STYLEREF` fields, BibTeX→CSL and live Zotero citations,
figures (incl. PDF rasterisation + subfigures), theorems and algorithms, the
Word→LaTeX round-trip, the math decision-cascade + image fallback, the LaTeXML
front-end option, and the embedded round-trip manifest.
