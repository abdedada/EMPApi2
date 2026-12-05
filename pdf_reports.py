from collections import OrderedDict
from html import escape
from html.parser import HTMLParser
from io import BytesIO
import json
import re
from pathlib import Path
import unicodedata

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib.enums import TA_CENTER
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from crud import _answers_match, _question_score


def _paragraph(text, style):
    return Paragraph(text, style)


def _display_text(text):
    if any(unicodedata.bidirectional(char) in {"R", "AL"} for char in text):
        return get_display(arabic_reshaper.reshape(text))
    return text


def _register_arabic_fonts():
    font_pairs = (
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
         Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"),
         Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf")),
    )
    for regular_path, bold_path in font_pairs:
        if regular_path.is_file() and bold_path.is_file():
            if "CahierArabic" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("CahierArabic", str(regular_path)))
                pdfmetrics.registerFont(TTFont("CahierArabic-Bold", str(bold_path)))
                pdfmetrics.registerFontFamily(
                    "CahierArabic",
                    normal="CahierArabic",
                    bold="CahierArabic-Bold",
                    italic="CahierArabic",
                    boldItalic="CahierArabic-Bold",
                )
            return
    raise RuntimeError(
        "A Unicode font supporting Arabic is required to generate this PDF"
    )


class _HTMLReportLabParser(HTMLParser):
    _block_tags = {"address", "article", "blockquote", "div", "ol", "p", "pre", "section", "ul"}
    _inline_tags = {
        "b": "b",
        "strong": "b",
        "i": "i",
        "em": "i",
        "u": "u",
        "sub": "sub",
        "sup": "super",
    }
    _heading_sizes = {"h1": 14, "h2": 12, "h3": 10}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.ignored_tag_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.ignored_tag_depth += 1
        elif not self.ignored_tag_depth:
            if tag == "br":
                self.parts.append("<br/>")
            elif tag == "font":
                color = dict(attrs).get("color", "")
                if re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
                    self.parts.append(f'<font color="{color}">')
            elif tag == "li":
                self.parts.append("<br/>- ")
            elif tag in self._heading_sizes:
                size = self._heading_sizes[tag]
                self.parts.append(f'<br/><font size="{size}"><b>')
            elif tag in self._inline_tags:
                self.parts.append(f"<{self._inline_tags[tag]}>")
            elif tag in self._block_tags:
                self.parts.append("<br/>")

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.ignored_tag_depth:
            self.ignored_tag_depth -= 1
        elif not self.ignored_tag_depth:
            if tag in self._heading_sizes:
                self.parts.append("</b></font><br/>")
            elif tag == "font":
                self.parts.append("</font>")
            elif tag in self._inline_tags:
                self.parts.append(f"</{self._inline_tags[tag]}>")
            elif tag in self._block_tags:
                self.parts.append("<br/>")

    def handle_data(self, data):
        if not self.ignored_tag_depth:
            self.parts.append(escape(_display_text(data)))

    def markup(self):
        markup = re.sub(r"(?:<br/>){2,}", "<br/>", "".join(self.parts))
        return re.sub(r"^(?:<br/>)+|(?:<br/>)+$", "", markup)


def _html_to_reportlab(content):
    parser = _HTMLReportLabParser()
    parser.feed(content or "")
    parser.close()
    return parser.markup()


def build_cahier_de_texte_pdf(classe, sequences):
    """Construire le PDF du cahier de texte, groupé par module et chapitre."""
    _register_arabic_fonts()
    groups = OrderedDict()
    for sequence in sequences:
        chapitre = sequence.chapitre
        group = groups.setdefault(
            chapitre.id,
            {"chapitre": chapitre, "sessions": OrderedDict()},
        )
        seance = sequence.seance
        session = group["sessions"].setdefault(
            seance.id,
            {"seance": seance, "sequences": []},
        )
        session["sequences"].append(sequence)

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
    )
    styles = {
        "header_left": ParagraphStyle(
            "HeaderLeft", fontName="Helvetica-Bold", fontSize=9, leading=12,
            alignment=TA_LEFT,
        ),
        "header_right": ParagraphStyle(
            "HeaderRight", fontName="Helvetica-Bold", fontSize=9, leading=12,
            alignment=TA_RIGHT,
        ),
        "column_header": ParagraphStyle(
            "ColumnHeader", fontName="Helvetica-Bold", fontSize=9, leading=11,
            textColor=colors.white, alignment=TA_LEFT,
        ),
        "cell": ParagraphStyle(
            "Cell", fontName="CahierArabic", fontSize=8, leading=10,
        ),
    }
    column_widths = [75, 220, 145, 90]
    story = []

    if not groups:
        groups[None] = {"chapitre": None, "sessions": OrderedDict()}

    for index, group in enumerate(groups.values()):
        if index:
            story.append(PageBreak())

        chapitre = group["chapitre"]
        module_title = chapitre.module.titre if chapitre else "—"
        chapter_title = (
            f"{chapitre.num} - {chapitre.titre}" if chapitre else "—"
        )
        rows = [
            [
                _paragraph(f"Classe : {escape(classe.label)}", styles["header_left"]),
                _paragraph(
                    f"Lycée : {escape(classe.lycee.nom if classe.lycee else '')}",
                    styles["header_left"],
                ),
                "",
                _paragraph(
                    f"Année scolaire : {escape(classe.schoolYear.label)}",
                    styles["header_right"],
                ),
                "",
            ],
            [
                _paragraph(f"Module : {escape(module_title)}", styles["header_left"]),
                "",
                _paragraph(f"Chapitre : {escape(chapter_title)}", styles["header_right"]),
                "",
            ],
            [
                _paragraph("Date", styles["column_header"]),
                _paragraph("Contenu", styles["column_header"]),
                _paragraph("Absences", styles["column_header"]),
                _paragraph("Remarque", styles["column_header"]),
            ],
        ]

        for session in group["sessions"].values():
            seance = session["seance"]
            ligne = seance.timeTableLine
            date_and_hours = (
                f"{seance.date:%d/%m/%Y}<br/>"
                f"{ligne.startAt:%H:%M} - {ligne.endAt:%H:%M}"
            )
            content_lines = []
            for sequence_index, sequence in enumerate(session["sequences"]):
                sequence_type = getattr(sequence.type, "value", sequence.type)
                content = _html_to_reportlab(sequence.contenu)
                if str(sequence_type).casefold() != "autre":
                    type_label = str(sequence_type)
                    if type_label:
                        type_label = type_label[0].upper() + type_label[1:]
                    type_heading = escape(_display_text(type_label))
                    content = (
                        f'<font size="12"><b><u>{type_heading}</u></b></font>'
                        f"<br/>{content}"
                    )
                content_lines.append(_paragraph(content, styles["cell"]))
                if sequence_index < len(session["sequences"]) - 1:
                    content_lines.append(Spacer(1, 18))

            absence_lines = []
            for absence in sorted(
                seance.absences,
                key=lambda item: item.student.nom.casefold(),
            ):
                absence_text = escape(_display_text(absence.student.nom))
                # if absence.raison:
                #     absence_text += (
                #         f" ({escape(_display_text(absence.raison))})"
                #     )
                absence_lines.append(f"- {absence_text}")

            rows.append(
                [
                    _paragraph(date_and_hours, styles["cell"]),
                    content_lines,
                    _paragraph("<br/>".join(absence_lines), styles["cell"]),
                    "",
                ]
            )

        if not group["sessions"]:
            rows.append(
                [
                    _paragraph("Aucune séance avec séquence", styles["cell"]),
                    "",
                    "",
                    "",
                ]
            )

        table = Table(
            rows,
            colWidths=column_widths,
            repeatRows=3,
            hAlign="LEFT",
        )
        table.setStyle(
            TableStyle(
                [
                    ("SPAN", (0, 0), (1, 0)),
                    ("SPAN", (2, 0), (3, 0)),
                    ("SPAN", (0, 1), (1, 1)),
                    ("SPAN", (2, 1), (3, 1)),
                    ("ALIGN", (0, 0), (1, 1), "LEFT"),
                    ("ALIGN", (2, 0), (3, 1), "RIGHT"),
                    ("BACKGROUND", (0, 0), (-1, 1), colors.whitesmoke),
                    ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#365F91")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(table)

    document.build(story)
    return buffer.getvalue()


def _format_answer(answer):
    if answer is None:
        return "Aucune réponse"
    if isinstance(answer, bool):
        return "Vrai" if answer else "Faux"
    if isinstance(answer, (dict, list)):
        return json.dumps(answer, ensure_ascii=False, indent=2)
    return str(answer)


def _answer_paragraph(label, value, style, color):
    display = escape(_display_text(_format_answer(value)))
    return Paragraph(
        f"<b>{escape(label)}</b> "
        f"<font color='{color}'>{display or '—'}</font>",
        style,
    )


def _exam_answer_area(question, answer, styles):
    question_type = question.type.casefold()
    content = question.content or {}
    correct = _correct_answer_for_exam(question)

    if question_type == "qcm":
        options = content.get("options")
        if isinstance(options, list) and options:
            option_rows = []
            for index, option in enumerate(options):
                label = chr(65 + index) if index < 26 else str(index + 1)
                is_selected = _answers_match(option, answer, normalize_text=True)
                is_correct = _answers_match(option, correct, normalize_text=True)
                option_color = (
                    "#008000" if is_correct and is_selected
                    else "#cc0000" if is_selected and not is_correct
                    else "#008000" if is_correct
                    else "#263238"
                )
                marker = "✓" if is_selected else ""
                option_rows.append([
                    Paragraph(marker, styles["checkbox"]),
                    Paragraph(f"<b>{label}.</b>", styles["option_label"]),
                    Paragraph(
                        f"<font color='{option_color}'>"
                        f"{escape(_display_text(_format_answer(option)))}</font>",
                        styles["option"],
                    ),
                ])
            table = Table(option_rows, colWidths=[22, 24, 450], hAlign="LEFT")
            table.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            return table

    if question_type == "vrai/faux":
        rows = []
        for choice, label in ((True, "Vrai"), (False, "Faux")):
            is_selected = type(answer) is bool and answer is choice
            is_correct = type(correct) is bool and correct is choice
            color = (
                "#008000" if is_correct and is_selected
                else "#cc0000" if is_selected and not is_correct
                else "#008000" if is_correct
                else "#263238"
            )
            marker = "✓" if is_selected else ""
            rows.append(
                f"<font color='{color}'>{marker} &nbsp;{label}</font>"
            )
        return Paragraph(
            "&nbsp;&nbsp;&nbsp;&nbsp;".join(rows),
            styles["answer"],
        )

    if question_type in {"reponse_courte", "texte"}:
        is_correct = _question_score(question, answer) >= float(question.points or 0) - 1e-8
        answer_color = "#008000" if is_correct else "#cc0000"
        lines = [_answer_paragraph("Réponse de l'élève :", answer, styles["answer"], answer_color)]
        if not is_correct and correct is not None:
            lines.append(_answer_paragraph("Réponse juste :", correct, styles["answer"], "#008000"))
        return lines

    if question_type == "texte_a_trous":
        expected_answers = correct if isinstance(correct, list) else []
        actual_answers = answer if isinstance(answer, list) else [answer]
        enonce = question.enonce or ""
        blanks = re.findall(r"\{[^{}]*\}", enonce)
        if blanks:
            for index, blank in enumerate(blanks):
                actual = actual_answers[index] if index < len(actual_answers) else None
                expected = expected_answers[index] if index < len(expected_answers) else None
                is_correct = (
                    expected is not None
                    and _answers_match(expected, actual, normalize_text=True)
                )
                answer_color = "#008000" if is_correct else "#cc0000"
                value = escape(_display_text(_format_answer(actual or "_____")))
                replacement = f'<font color="{answer_color}"><b>{value}</b></font>'
                if not is_correct and expected is not None:
                    replacement += (
                        f' <font color="#008000">({escape(_display_text(_format_answer(expected)))})</font>'
                    )
                enonce = enonce.replace(blank, replacement, 1)
            return Paragraph(_html_to_reportlab(enonce), styles["question"])

        rows = []
        count = max(len(expected_answers), len(actual_answers))
        for index in range(count):
            actual = actual_answers[index] if index < len(actual_answers) else None
            expected = expected_answers[index] if index < len(expected_answers) else None
            is_correct = expected is not None and _answers_match(
                expected, actual, normalize_text=True
            )
            rows.append(_answer_paragraph(
                f"Réponse {index + 1} :",
                actual,
                styles["answer"],
                "#008000" if is_correct else "#cc0000",
            ))
            if not is_correct and expected is not None:
                rows.append(_answer_paragraph("Réponse juste :", expected, styles["answer"], "#008000"))
        return rows

    if question_type == "association":
        pairs = content.get("paires")
        if isinstance(pairs, list) and pairs:
            rows = [[
                Paragraph("<b>Éléments</b>", styles["association_header"]),
                Paragraph("<b>Réponse de l'élève</b>", styles["association_header"]),
                Paragraph("<b>Réponse juste si différente</b>", styles["association_header"]),
            ]]
            for pair in pairs:
                if not isinstance(pair, dict):
                    continue
                left = pair.get("gauche", "")
                expected = pair.get("droite")
                actual = answer.get(left) if isinstance(answer, dict) else None
                is_correct = (
                    expected is not None
                    and _answers_match(expected, actual, normalize_text=True)
                )
                rows.append([
                    Paragraph(escape(_display_text(str(left))), styles["option"]),
                    Paragraph(
                        f"<font color='{'#008000' if is_correct else '#cc0000'}'>"
                        f"{escape(_display_text(_format_answer(actual)))}</font>",
                        styles["option"],
                    ),
                    Paragraph(
                        "" if is_correct else
                        f"<font color='#008000'>{escape(_display_text(_format_answer(expected)))}</font>",
                        styles["option"],
                    ),
                ])
            table = Table(rows, colWidths=[160, 180, 170], hAlign="LEFT")
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF0F8")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))
            return table

    if question_type == "ordonnancement":
        elements = content.get("elements")
        if isinstance(elements, list) and elements:
            actual_order = answer if isinstance(answer, list) else []
            expected_order = correct if isinstance(correct, list) else []
            rows = []
            for index, element in enumerate(actual_order):
                is_correct = (
                    index < len(expected_order)
                    and _answers_match(expected_order[index], element, normalize_text=True)
                )
                rows.append(_answer_paragraph(
                    f"{index + 1}.",
                    element,
                    styles["answer"],
                    "#008000" if is_correct else "#cc0000",
                ))
            if not rows:
                rows = [_answer_paragraph("Réponse :", None, styles["answer"], "#cc0000")]
            if expected_order and actual_order != expected_order:
                rows.append(_answer_paragraph("Ordre juste :", expected_order, styles["answer"], "#008000"))
            return rows

    line_count = 2 if question_type == "reponse_courte" else 4
    is_correct = _question_score(question, answer) >= float(question.points or 0) - 1e-8
    result = [_answer_paragraph(
        "Réponse de l'élève :",
        answer,
        styles["answer"],
        "#008000" if is_correct else "#cc0000",
    )]
    if not is_correct and correct is not None:
        result.append(_answer_paragraph("Réponse juste :", correct, styles["answer"], "#008000"))
    return result


def _correct_answer_for_exam(question):
    content = question.content or {}
    question_type = question.type.casefold()
    if question_type in {"qcm", "vrai/faux", "reponse_courte", "texte"}:
        return content.get("reponse")
    if question_type == "texte_a_trous":
        return content.get("reponses")
    if question_type == "association":
        pairs = content.get("paires")
        if isinstance(pairs, list):
            return {
                pair["gauche"]: pair["droite"]
                for pair in pairs
                if isinstance(pair, dict)
                and isinstance(pair.get("gauche"), str)
                and "droite" in pair
            }
    if question_type == "ordonnancement":
        return content.get("ordre_attendu", content.get("ordre"))
    return None


def _exam_page_footer(canvas, document):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas.line(36, 27, A4[0] - 36, 27)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(36, 15, "Copie d'évaluation — à rendre à la fin de l'épreuve")
    canvas.drawRightString(A4[0] - 36, 15, f"Page {document.page}")
    canvas.restoreState()


def build_evaluation_copy_pdf(reponse):
    """Construire un sujet d'évaluation imprimable et à remplir sur papier."""
    evaluation = reponse.evaluation
    student = reponse.student
    classe = student.classe
    questions_by_id = {question.id: question for question in evaluation.questions}
    submitted_questions = (
        reponse.content.get("questions", [])
        if isinstance(reponse.content, dict)
        else []
    )
    if not isinstance(submitted_questions, list):
        submitted_questions = []

    _register_arabic_fonts()
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    styles = {
        "title": ParagraphStyle(
            "CopyTitle",
            fontName="CahierArabic-Bold",
            fontSize=18,
            leading=23,
            alignment=TA_CENTER,
            textColor=colors.white,
            spaceAfter=0,
        ),
        "header": ParagraphStyle(
            "CopyHeader",
            fontName="CahierArabic-Bold",
            fontSize=9,
            leading=13,
        ),
        "instructions": ParagraphStyle(
            "CopyInstructions",
            fontName="CahierArabic-Bold",
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#365F91"),
        ),
        "question": ParagraphStyle(
            "CopyQuestion",
            fontName="CahierArabic-Bold",
            fontSize=10,
            leading=14,
            spaceAfter=4,
        ),
        "answer": ParagraphStyle(
            "CopyAnswer",
            fontName="CahierArabic",
            fontSize=9,
            leading=17,
            leftIndent=6,
        ),
        "option": ParagraphStyle(
            "CopyOption",
            fontName="CahierArabic",
            fontSize=9,
            leading=12,
        ),
        "option_label": ParagraphStyle(
            "CopyOptionLabel",
            fontName="CahierArabic-Bold",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#365F91"),
        ),
        "checkbox": ParagraphStyle(
            "CopyCheckbox",
            fontName="CahierArabic-Bold",
            fontSize=15,
            leading=16,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#365F91"),
        ),
        "association_header": ParagraphStyle(
            "CopyAssociationHeader",
            fontName="CahierArabic-Bold",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#1E3A5F"),
        ),
    }

    answer_by_id = {}
    for submitted in submitted_questions:
        if not isinstance(submitted, dict):
            continue
        question_data = submitted.get("question")
        if not isinstance(question_data, dict):
            continue
        question_id = question_data.get("id")
        if (
            type(question_id) is int
            and question_id in questions_by_id
            and question_id not in answer_by_id
        ):
            answer_by_id[question_id] = submitted.get("answer")

    selected_questions = []
    question_results = []
    for question_id, answer in answer_by_id.items():
        question = questions_by_id[question_id]
        selected_questions.append(question)
        question_results.append((question, answer))

    earned_score = sum(
        _question_score(question, answer)
        for question, answer in question_results
    )
    possible_score = sum(float(question.points or 0) for question in selected_questions)
    score_out_of_20 = (
        earned_score * 20 / possible_score if possible_score > 0 else 0.0
    )
    score_text = (
        str(int(round(score_out_of_20)))
        if score_out_of_20.is_integer()
        else f"{score_out_of_20:.2f}".rstrip("0").rstrip(".")
    )

    evaluation_title = getattr(evaluation, "nom", None) or evaluation.num
    banner = Table(
        [[
            Paragraph(
                escape(_display_text(f"ÉVALUATION — {evaluation_title}")),
                styles["title"],
            )
        ]],
        colWidths=[523],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#17365D")),
        ("BOX", (0, 0), (-1, -1), 0, colors.HexColor("#17365D")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))
    identity = Table([
        [
            Paragraph(f"<b>Nom :</b> {escape(_display_text(student.nom))}", styles["header"]),
            Paragraph(f"<b>N° :</b> {escape(_display_text(student.num))}", styles["header"]),
            Paragraph(f"<b>Code Massar :</b> {escape(_display_text(student.idMassar or '—'))}", styles["header"]),
        ],
        [
            Paragraph(f"<b>Note :</b> {score_text} / 20", styles["header"]),
            Paragraph(f"<b>Durée :</b> {evaluation.duree} min", styles["header"]),
            Paragraph(f"<b>Date :</b> {evaluation.date:%d/%m/%Y}", styles["header"]),
        ],
    ], colWidths=[523 / 3] * 3)
    identity.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#CBD5E1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D7E0EA")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story = [
        banner,
        Spacer(1, 10),
        identity,
        Spacer(1, 10),
        Paragraph(
            "Lisez chaque question attentivement. Cochez une seule réponse pour les QCM. "
            "Rédigez lisiblement dans les espaces prévus.",
            styles["instructions"],
        ),
        Spacer(1, 8),
    ]

    for index, (question, answer) in enumerate(question_results, start=1):
        question_type = question.type.replace("_", " ").capitalize()
        prompt = Paragraph(
            f"<font color='#365F91'><b>{index:02d}.</b></font> "
            f"{_html_to_reportlab(question.enonce)}"
            f"<font color='#64748B'> &nbsp;[{escape(question_type)}]</font>",
            styles["question"],
        )
        question_row = Table(
            [[
                prompt,
            ]],
            colWidths=[523],
        )
        question_row.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("LINEBEFORE", (0, 0), (0, 0), 2, colors.HexColor("#365F91")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ])
        )
        block = [question_row, Spacer(1, 5)]
        answer_area = _exam_answer_area(question, answer, styles)
        if isinstance(answer_area, list):
            block.extend(answer_area)
        else:
            block.append(answer_area)
        block.append(Spacer(1, 11))
        story.append(KeepTogether(block))

    if not selected_questions:
        story.append(Paragraph("Aucune question enregistrée dans cette copie.", styles["header"]))

    document.build(story, onFirstPage=_exam_page_footer, onLaterPages=_exam_page_footer)
    return buffer.getvalue()
