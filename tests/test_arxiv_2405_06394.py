"""Fidelity fixes found on arXiv:2405.06394 (an ICLR-style paper).

The paper converted with 3 of 195 formulas falling back without the optional
MathML package (98%), 14 warnings, and every natbib citation printed as its
raw ``.bbl`` label. Each test is a small synthetic case of one cause; none
contains text from the paper.
"""

from __future__ import annotations

import io
import re
import zipfile

import pytest

from tex2word import convert_source
from tex2word.bib.bbl import bbl_style, parse_bbl
from tex2word.mathml import cascade
from tex2word.mathml.cascade import MathCascade
from tex2word.report import ConversionReport

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"


def _paras(docx: bytes) -> list[str]:
    from lxml import etree

    root = etree.fromstring(zipfile.ZipFile(io.BytesIO(docx)).read("word/document.xml"))
    out = []
    for p in root.iter(W + "p"):
        text = "".join(t.text or "" for t in p.iter(W + "t", M + "t"))
        text = re.sub(r"[ \t\u00a0]+", " ", text).strip()
        if text:
            out.append(text)
    return out


def _doc(body: str, preamble: str = "", **kw) -> list[str]:
    return _paras(convert_source(r"\documentclass{article}" + preamble + r"\begin{document}"
                                 + body + r"\end{document}", **kw).docx)


def _native(latex: str, display: bool = False) -> list[tuple[str, str | None, bool]]:
    """Runs ``(text, colour, bold)`` of a formula rendered WITHOUT the MathML
    fallback; fails the test if it is not native OMML."""
    report = ConversionReport()
    engine = MathCascade(report, enable_pmml=False)
    result = engine.block(latex) if display else engine.inline(latex)
    assert result.path == "omml", [w.message for w in report.warnings]
    runs = []
    for omath in result.omath:
        for r in omath.iter(M + "r"):
            color = r.find(f"{W}rPr/{W}color")
            sty = r.find(f"{M}rPr/{M}sty")
            runs.append(("".join(t.text or "" for t in r.iter(M + "t")),
                         color.get(W + "val") if color is not None else None,
                         sty is not None and sty.get(M + "val") == "b"))
    return runs


# -- math: 100% native OMML ---------------------------------------------------- #

def test_italic_correction_in_math_prints_nothing():
    assert [t for t, _, _ in _native(r"\mathbb{E}\/(V\:|\:K=k)")][:2] == ["E", "("]


def test_tie_in_math_is_a_space_not_a_tilde():
    text = "".join(t for t, _, _ in _native(r"f(k) ~=~ g"))
    assert "~" not in text and text.replace(" ", "") == "f(k)=g"


def test_textcolor_in_math_is_native_and_coloured():
    runs = _native(r"v = \psi(\textcolor{purple}{\mathbf{x_{T+1}}}, y)")
    coloured = [(t, b) for t, c, b in runs if c == "BF0040"]
    # every letter of the coloured, bold group -- the subscript too
    assert [t for t, _ in coloured] == ["x", "T", "+", "1"]
    assert all(b for t, b in coloured if t.isalpha())
    assert [c for t, c, _ in runs if t in ("v", "y")] == [None, None]


def test_color_declaration_models_and_mixes():
    runs = dict((t, c) for t, c, _ in _native(
        r"{\color{red} a} + \textcolor[HTML]{00AA00}{b} + \textcolor{blue!50}{c} + d"))
    assert (runs["a"], runs["b"], runs["c"], runs["d"]) == ("FF0000", "00AA00", "8080FF", None)


def test_document_defined_colour_reaches_math():
    docx = convert_source(r"\documentclass{article}\usepackage{xcolor}"
                          r"\definecolor{brand}{RGB}{10,20,30}\begin{document}"
                          r"$\textcolor{brand}{x}+y$\end{document}").docx
    xml = zipfile.ZipFile(io.BytesIO(docx)).read("word/document.xml").decode()
    assert 'w:color w:val="0A141E"' in xml


def test_amsmath_capital_accents_with_braces_and_colour():
    latex = (r"\begin{aligned} k &= \mathrm{Norm}\big(\textcolor{purple}{\Bar{k}_T}\big) "
             r"&\text{with} \quad \overbrace{\Bar{k}_T = \textcolor{blue}{\tilde{k}_T} + "
             r"\lambda \Bar{k}_{T-1}}^{\text{leaky average over t = T, {T-1}\dots, 1}} \\ "
             r"v &= \underbrace{\Tilde{v}_T + \Hat{w}}_{\text{convolution}} \end{aligned}")
    assert any(c == "0000FF" for _, c, _ in _native(latex, display=True))


def test_paper_like_document_is_fully_native_without_the_mathml_package(monkeypatch):
    monkeypatch.setattr(cascade, "_pmml_available", lambda: False)
    result = convert_source(
        r"\documentclass{article}\usepackage{amsmath,xcolor}\begin{document}"
        r"\begin{equation} f ~=~ \mathbb{E}\/(V) \end{equation}"
        r"\begin{equation} v = \psi(\textcolor{purple}{\mathbf{x_{T+1}}}) \end{equation}"
        r"\end{document}")
    assert (result.report.math_raw, result.report.math_omml) == (0, 2)
    assert result.report.warnings == []


# -- \if0 ... \fi ----------------------------------------------------------------- #

def test_if0_comment_out_idiom_is_skipped():
    assert _doc("A\n\\if0\nhidden \\textbf{text}\n\\fi\nB") == ["A B"]
    assert _doc("A \\if0\\begin{center}hidden\\end{center}\\fi B") == ["A B"]


def test_if_on_literal_tokens_and_ifnum_on_literals():
    assert _doc(r"\if00 yes\else no\fi") == ["yes"]
    assert _doc(r"\if01 no\else yes\fi") == ["yes"]
    assert _doc(r"\ifnum0=1 no\else yes\fi \ifnum 2>1 also\fi") == ["yes also"]


def test_if_with_macros_is_left_alone():
    # not decidable without running TeX: nothing is dropped
    result = convert_source(r"\documentclass{article}\begin{document}"
                            r"$a \iff b$ and \ifx\a\b x\fi done\end{document}")
    assert "done" in " ".join(_paras(result.docx))


# -- NFSS font selection and glue --------------------------------------------------- #

def test_usefont_becomes_bold_and_hfil_prints_nothing():
    result = convert_source(
        r"\documentclass{article}\begin{document}\begin{table}"
        r"\usefont{OT1}{ptm}{m}{n}\def\bf{\usefont{OT1}{ptm}{b}{n}}"
        r"\begin{tabular}{p{.4\linewidth}!{\color{white}~~}p{.3\linewidth}}"
        r"\hfil\bf Prompt & \hfil\bf Model \\ plain & text \\ \end{tabular}"
        r"\end{table}\end{document}")
    assert result.report.warnings == []
    assert _paras(result.docx) == ["Prompt", "Model", "plain", "text"]
    xml = zipfile.ZipFile(io.BytesIO(result.docx)).read("word/document.xml").decode()
    bold = re.findall(r"<w:r>(?:(?!</w:r>).)*<w:b/>(?:(?!</w:r>).)*<w:t[^>]*>([^<]*)", xml)
    assert "Prompt" in "".join(bold) and "plain" not in "".join(bold)


def test_fontseries_and_fontshape():
    xml = zipfile.ZipFile(io.BytesIO(convert_source(
        r"\documentclass{article}\begin{document}{\fontseries{b}\selectfont Strong} and "
        r"{\fontshape{it}\selectfont slanted}\end{document}").docx)).read(
            "word/document.xml").decode()
    assert re.search(r"<w:b/>(?:(?!</w:r>).)*Strong", xml)
    assert re.search(r"<w:i/>(?:(?!</w:r>).)*slanted", xml)


# -- natbib citations from a .bbl -------------------------------------------------- #

BBL = r"""\begin{thebibliography}{3}
\bibitem[Aky{\"u}rek et~al.(2024)Aky{\"u}rek, Wang, and Kim]{a24}
Ekin Aky{\"u}rek. \newblock Title one. \newblock \emph{Venue}, 2024.
\bibitem[Bach \& Jordan(2004{\natexlab{a}})Bach and Jordan]{b04a}
Francis Bach. \newblock Title two. 2004{\natexlab{a}}.
\bibitem[Bach \& Jordan(2004{\natexlab{b}})Bach and Jordan]{b04b}
Francis Bach. \newblock Title three. 2004{\natexlab{b}}.
\bibitem[Bengio(2013)]{b13}
Yoshua Bengio. \newblock Title four. 2013.
\end{thebibliography}
"""


def test_natbib_label_is_parsed_into_author_year_and_full_list():
    items = parse_bbl(BBL)
    f = items["a24"].csl_fields
    assert (f["_short"], f["_year"], f["_long"]) == ("Akyürek et al.", "2024",
                                                     "Akyürek, Wang, and Kim")
    assert items["b04a"].csl_fields["_year"] == "2004a"
    assert "_label" not in f and bbl_style(items) == "author-year"


def test_opaque_labels_stay_labels():
    items = parse_bbl(r"\begin{thebibliography}{9}\bibitem[Knu84]{k}Knuth."
                      r"\end{thebibliography}")
    assert items["k"].csl_fields["_label"] == "Knu84" and bbl_style(items) == "numeric"


@pytest.fixture
def cited(tmp_path):
    (tmp_path / "main.bbl").write_text(BBL, encoding="utf-8")
    (tmp_path / "refs.bib").write_text("", encoding="utf-8")

    def run(body: str, preamble: str = r"\usepackage{natbib}", bst: str = "myconf") -> str:
        src = (r"\documentclass{article}" + preamble + r"\begin{document}" + body
               + r"\bibliographystyle{" + bst + r"}\bibliography{refs}\end{document}")
        return _paras(convert_source(src, base_dir=str(tmp_path)).docx)[0]

    return run


def test_citep_citet_and_friends_follow_natbib(cited):
    assert cited(r"\citep{a24,b13}") == "(Akyürek et al., 2024; Bengio, 2013)"
    assert cited(r"\citet{a24}") == "Akyürek et al. (2024)"
    assert cited(r"\citet{a24,b13}") == "Akyürek et al. (2024); Bengio (2013)"
    assert cited(r"\citealp{a24,b13}") == "Akyürek et al., 2024; Bengio, 2013"
    assert cited(r"\citealt{b13}") == "Bengio 2013"
    assert cited(r"\citeauthor{a24}") == "Akyürek et al."
    assert cited(r"\citeyear{b13} \citeyearpar{b13}") == "2013 (2013)"
    assert cited(r"\citet*{a24}") == "Akyürek, Wang, and Kim (2024)"


def test_bare_cite_is_textual_under_natbib_author_year(cited):
    assert cited(r"\cite{b13}") == "Bengio (2013)"
    # ... but parenthetical as soon as it has an optional argument
    assert cited(r"\cite[p.~9]{b13} \cite[]{b13}") == "(Bengio, 2013, p. 9) (Bengio, 2013)"


def test_notes_and_same_author_years(cited):
    assert cited(r"\citep[see][p.~3]{b13}") == "(see Bengio, 2013, p. 3)"
    assert cited(r"\citet[ch.~2]{b13}") == "Bengio (2013, ch. 2)"
    # \citet repeats the pre-note for every work, the post-note closes the last
    assert cited(r"\citet[see][p.~3]{a24,b13}") == (
        "Akyürek et al. (see 2024); Bengio (see 2013, p. 3)")
    assert cited(r"\citep{b04a,b13,b04b}") == (
        "(Bach & Jordan, 2004a; Bengio, 2013; Bach & Jordan, 2004b)")
    assert cited(r"\citep{b04a,b04b}") == "(Bach & Jordan, 2004a,b)"


def test_natbib_options_change_brackets_and_separator(cited):
    assert cited(r"\citep{a24,b13}", r"\usepackage[square,comma]{natbib}") == (
        "[Akyürek et al., 2024, Bengio, 2013]")
    assert cited(r"\citep{a24,b13} \citet{b13}", r"\usepackage[numbers]{natbib}") == (
        "[1, 4] Bengio [4]")
    # numbers: works of the same authors share the name; years lose their a/b
    assert cited(r"\citet{b04a,b04b} \citealt{a24,b13} \citeyear{b04a}",
                 r"\usepackage[numbers]{natbib}") == (
        "Bach & Jordan [2, 3] Akyürek et al. 1, Bengio 4 2004")
    assert cited(r"\citep{a24,b04a,b04b}", r"\usepackage{natbib}"
                 r"\setcitestyle{authoryear,round,citesep={;},aysep={,},yysep={;}}") == (
        "(Akyürek et al., 2024; Bach & Jordan, 2004a;b)")
    assert cited(r"\citep{a24,b13}", r"\usepackage{natbib}\bibpunct{<}{>}{/}{a}{:}{+}") == (
        "<Akyürek et al.: 2024/ Bengio: 2013>")


def test_natbib_presets_follow_the_bibliography_style(cited):
    """natbib picks the punctuation from the \\bibliographystyle unless an
    option, \\setcitestyle or \\bibpunct chose it (all verified with pdflatex)."""
    nat = r"\usepackage{natbib}"
    assert cited(r"\citep{a24,b13} \citet{b13}", nat, "plainnat") == (
        "[Akyürek et al., 2024, Bengio, 2013] Bengio [2013]")
    assert cited(r"\citep{b13}", r"\usepackage[authoryear]{natbib}", "abbrvnat") == (
        "[Bengio, 2013]")
    assert cited(r"\citep{a24,b13}", r"\usepackage[round]{natbib}", "plainnat") == (
        "(Akyürek et al., 2024; Bengio, 2013)")
    assert cited(r"\citep{b13}", nat + r"\setcitestyle{round}", "plainnat") == "(Bengio, 2013)"
    assert cited(r"\citep{a24,b13}", nat, "agsm") == "(Akyürek et al. 2024, Bengio 2013)"
    assert cited(r"\citep{a24,b13}", nat, "dcu") == "(Akyürek et al.; 2024; Bengio; 2013)"
    assert cited(r"\citep{b04a,b04b}", nat + r"\citestyle{agu}", "plainnat") == (
        "[Bach & Jordan, 2004a, b]")
    assert cited(r"\citep{a24,b13}", nat, "unsrt") == "[1, 4]"  # the plain family: numbers


def test_style_file_sets_the_citation_style(tmp_path, cited):
    (tmp_path / "myconf.sty").write_text(
        "\\RequirePackage{natbib}\n% \\setcitestyle{square}\n"
        "\\setcitestyle{authoryear,round,citesep={;},aysep={,},yysep={;}}\n", encoding="utf-8")
    assert cited(r"\citep{b04a,b04b} \cite{b13}", r"\usepackage{myconf}", "myconf") == (
        "(Bach & Jordan, 2004a;b) Bengio (2013)")


HARVARD_BBL = r"""\begin{thebibliography}{xx}
\harvarditem[Akyurek et~al.]{Akyurek, Wang \harvardand\ Kim}{2024}{a24}
Akyurek, E., Wang, B. \harvardand\ Kim, Y.  \harvardyearleft
  2024\harvardyearright , `Title one', {\em Venue} .
\harvarditem{Bach \harvardand\ Jordan}{2004{\em b}}{d04a}
Bach, F. \harvardand\ Jordan, M.  \harvardyearleft 2004{\em b}\harvardyearright
  , `Title two', {\em Venue} .
\end{thebibliography}
"""


def test_other_label_formats_natbib_reads():
    items = parse_bbl(HARVARD_BBL, harvard_and="&")
    f = items["a24"].csl_fields
    assert (f["_short"], f["_year"], f["_long"]) == ("Akyurek et al.", "2024",
                                                     "Akyurek, Wang & Kim")
    assert f["note"].startswith("Akyurek, E., Wang, B. & Kim, Y. (2024), ")
    assert items["d04a"].csl_fields["_year"] == "2004b"
    chicago = parse_bbl(r"\begin{thebibliography}{}\bibitem[\protect\citeauthoryear{Bach and "
                        "Jordan}{Bach and\n  Jordan}{2004a}]{k} Bach (2004a)."
                        r"\end{thebibliography}")
    assert (chicago["k"].csl_fields["_short"], chicago["k"].csl_fields["_year"]) == (
        "Bach and Jordan", "2004a")
    plainnat = parse_bbl(r"\begin{thebibliography}{1}\bibitem[Bach(2004{\natexlab{a}})]{k}"
                         r"F. Bach. \newblock Title, 2004{\natexlab{a}}.\end{thebibliography}")
    assert plainnat["k"].csl_fields["note"] == "F. Bach. Title, 2004a."


def test_apalike_labels_need_natbib_to_be_read(tmp_path):
    (tmp_path / "main.bbl").write_text(
        r"\begin{thebibliography}{}\bibitem[Bengio, 2013]{b13} Bengio, Y. (2013). Title."
        r"\bibitem[Bach and Jordan, 2004a]{b04} Bach, F. (2004a). Title."
        r"\end{thebibliography}", encoding="utf-8")
    (tmp_path / "refs.bib").write_text("", encoding="utf-8")

    def run(preamble: str) -> str:
        src = (r"\documentclass{article}" + preamble + r"\begin{document}\cite{b13,b04} "
               r"\cite[p.~2]{b13}\bibliographystyle{apalike}\bibliography{refs}\end{document}")
        return _paras(convert_source(src, base_dir=str(tmp_path)).docx)[0]

    assert run("") == "[Bengio, 2013, Bach and Jordan, 2004a] [Bengio, 2013, p. 2]"
    assert run(r"\usepackage{apalike}") == (
        "(Bengio, 2013; Bach and Jordan, 2004a) (Bengio, 2013, p. 2)")
    assert run(r"\usepackage{natbib}") == (
        "Bengio (2013); Bach and Jordan (2004a) (Bengio, 2013, p. 2)")


# -- the title date ----------------------------------------------------------------- #

def test_conference_style_prints_no_date(tmp_path):
    (tmp_path / "myconf.sty").write_text(
        "\\def\\maketitle{\\par\\@maketitle}\n\\def\\@maketitle{{\\LARGE\\@title\\par}\\@author}\n",
        encoding="utf-8")
    body = r"\title{T}\author{A}\begin{document}\maketitle Body\end{document}"
    with_style = convert_source(r"\documentclass{article}\usepackage{myconf}" + body,
                                base_dir=str(tmp_path))
    assert _paras(with_style.docx) == ["T", "A", "Body"]
    known = convert_source(r"\documentclass{article}\usepackage{iclr2025_conference}" + body)
    assert _paras(known.docx) == ["T", "A", "Body"]
    assert len(_paras(convert_source(r"\documentclass{article}" + body).docx)) == 4


# -- a typeset reference list prints every entry -------------------------------- #

def test_thebibliography_keeps_uncited_entries_and_their_numbers():
    paras = _doc(r"See \cite{b}.\begin{thebibliography}{9}\bibitem{a} First A."
                 r"\bibitem{b} Second B.\bibitem{c} Third C.\end{thebibliography}")
    assert paras[0] == "See [2]."
    assert [re.sub(r"\s+", " ", p) for p in paras[2:]] == [
        "[1] First A.", "[2] Second B.", "[3] Third C."]


# -- cross-references: labels inside captions, captions under an image grid ------ #

def test_label_inside_a_caption_names_its_own_float():
    paras = _doc(r"\section{One}\label{sec:one}"
                 r"\begin{figure}\rule{1cm}{1cm}\caption{First.}\label{fig:a}\end{figure}"
                 r"\begin{figure}\rule{1cm}{1cm}\caption{\label{fig:b}Second.}\end{figure}"
                 r"\begin{table}\caption{\label{tab:t}Tab.}\begin{tabular}{l}x\end{tabular}"
                 r"\end{table}See \ref{fig:a}, \ref{fig:b}, \ref{tab:t}, \ref{sec:one}.")
    assert paras[-1] == "See 1, 2, 1, 1."
    assert "Figure 2: Second." in paras and "Table 1: Tab." in paras


def test_images_in_one_table_row_captions_in_the_next():
    paras = _doc(r"\begin{figure}\begin{tabular}{p{.4\linewidth}p{.4\linewidth}}"
                 r"\includegraphics{a.png} & \includegraphics{b.png} \\"
                 "\\caption{\\label{fig:l}%\n Left.} & \\caption{\\label{fig:r}Right.}"
                 r"\end{tabular}\end{figure}"
                 r"\begin{figure}\includegraphics{a.png}\includegraphics{b.png}"
                 r"\caption{Both.}\label{fig:both}\end{figure}"
                 r"See \ref{fig:l}, \ref{fig:r} and \ref{fig:both}.",
                 r"\usepackage{graphicx}")
    captions = [p for p in paras if p.startswith("Figure")]
    assert captions == ["Figure 1: Left.", "Figure 2: Right.", "Figure 3: Both."]
    assert paras[-1] == "See 1, 2 and 3."


def test_saved_title_is_available_in_the_body():
    paras = _doc(r"\maketitle Text.\begin{center}{\LARGE\zetitle{} -- Appendix}\end{center}",
                 r"\title{My Paper\thanks{Funded.}}\author{A. B.}\date{}"
                 r"\makeatletter\let\zetitle=\@title\makeatother")
    assert paras[-1] == "My Paper – Appendix"


def test_bbl_line_breaking_hints_and_urls():
    items = parse_bbl(r"\begin{thebibliography}{1}\bibitem[A(1991)]{a} A. \newblock "
                      r"\emph{Journal}, 12\penalty0 (1):\penalty0 79--94, 1991. \newblock URL "
                      r"\url{https://example.org/Corpus_ID:120?a=1&b=2}.\end{thebibliography}")
    assert items["a"].csl_fields["note"] == (
        "A. Journal, 12(1):79–94, 1991. URL https://example.org/Corpus_ID:120?a=1&b=2.")


# -- found by the probes texprobe generated from the paper ------------------------ #

def test_braces_that_end_at_a_sum_still_give_it_an_operand():
    report = ConversionReport()
    result = MathCascade(report, enable_pmml=False).inline(
        r"f = {\sum_{i=1}^{n} \frac{1}{Z}}~e^{-b} \quad Z={\sum_{i=1}^{n}} e^{-\beta} + 1")
    operands = ["".join(t.text or "" for t in nary.find(M + "e").iter(M + "t"))
                for nary in result.omath[0].iter(M + "nary")]
    assert operands == ["1Z", "e−β"]  # an empty one shows as a dotted box in Word


def test_equations_beside_the_image_of_a_figure_are_kept():
    result = convert_source(
        r"\documentclass{article}\usepackage{graphicx,amsmath}\begin{document}"
        r"\begin{figure}\centering\begin{minipage}{.3\linewidth}\includegraphics{a.png}"
        r"\end{minipage}\begin{minipage}{.4\linewidth}\begin{align*}"
        r"N_h &= 1 \text{~or~} 3\\ y &= W x\end{align*}\end{minipage}"
        r"\caption{An architecture.}\label{fig:arch}\end{figure}See \ref{fig:arch}."
        r"\end{document}")
    text = " ".join(_paras(result.docx))
    assert "or" in text.split() and "Figure 1: An architecture." in text
    assert text.endswith("See 1.")
    xml = zipfile.ZipFile(io.BytesIO(result.docx)).read("word/document.xml").decode()
    assert "<m:oMathPara" in xml and "a.png" in " ".join(
        w.message for w in result.report.warnings)  # the image is still placed


def test_heading_command_inside_a_box_prints_its_title():
    result = convert_source(r"\documentclass{article}\begin{document}"
                            r"\fbox{\parbox{5cm}{\paragraph{Head} body}}\end{document}")
    assert _paras(result.docx) == ["Head body"] and result.report.warnings == []
