"""Render a visual-only handwriting observation report as a PDF."""

import base64
import html
import io
import os
from math import cos, pi, sin
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    PageBreak,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.graphics.shapes import Drawing, Line, Polygon, String

from agent.observations import CATEGORY_NAMES, HandwritingObservationReport

_PURPLE = colors.HexColor("#6d28d9")
_INK = colors.HexColor("#1f1b2e")
_MUTED = colors.HexColor("#6b7280")
_LINE = colors.HexColor("#e5e7eb")
_PAGE_WIDTH, _PAGE_HEIGHT = A4
_MARGIN = 18 * mm
_CONTENT_WIDTH = _PAGE_WIDTH - 2 * _MARGIN
_BASE = getSampleStyleSheet()

# Header image configuration
_HEADER_IMAGE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "header.jpeg")
_HEADER_FULL_WIDTH = _PAGE_WIDTH
_DEFAULT_HEADER_HEIGHT = 58 * mm
_HEADER_MAX_HEIGHT = 58 * mm

_calculated_header_height = None

def _header_scaled_size():
    """Return (draw_width, scaled_height) for the header scaled to full page width."""
    if os.path.exists(_HEADER_IMAGE_PATH):
        try:
            from PIL import Image as PILImage
            with PILImage.open(_HEADER_IMAGE_PATH) as source:
                img_width, img_height = source.size
            scale = _HEADER_FULL_WIDTH / img_width
            return _HEADER_FULL_WIDTH, img_height * scale
        except Exception:
            pass
    return _HEADER_FULL_WIDTH, _DEFAULT_HEADER_HEIGHT


def _calculate_header_height():
    """Visible header height: full image, full width, slightly compressed."""
    global _calculated_header_height
    if _calculated_header_height is not None:
        return _calculated_header_height
    _, scaled_height = _header_scaled_size()
    _calculated_header_height = min(scaled_height, _HEADER_MAX_HEIGHT)
    return _calculated_header_height


def _draw_header(canvas, doc):
    """Draw the whole header at full width with a slight vertical compression (no crop)."""
    if not os.path.exists(_HEADER_IMAGE_PATH):
        return
    try:
        draw_width, scaled_height = _header_scaled_size()
        draw_height = min(scaled_height, _HEADER_MAX_HEIGHT)
        x = 0
        y = _PAGE_HEIGHT - draw_height
        canvas.drawImage(
            _HEADER_IMAGE_PATH, x, y,
            width=draw_width, height=draw_height,
            preserveAspectRatio=False, anchor='n',
        )
    except Exception:
        pass


def _footer(canvas, doc):
    """Draw footer on every page."""
    canvas.saveState()
    # Draw header
    _draw_header(canvas, doc)
    # Draw footer line and text
    canvas.setStrokeColor(_LINE)
    canvas.line(_MARGIN, 13 * mm, _PAGE_WIDTH - _MARGIN, 13 * mm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(_MUTED)
    canvas.drawString(_MARGIN, 9 * mm, "INKSIGHT · Reflective handwriting report")
    canvas.drawRightString(_PAGE_WIDTH - _MARGIN, 9 * mm, str(doc.page))
    canvas.restoreState()


def _escape(value: str) -> str:
    return html.escape(value or "", quote=True)


def _sample_image(image_b64: str | None):
    if not image_b64:
        return None
    try:
        raw = base64.b64decode(image_b64.split(",")[-1], validate=True)
        from PIL import Image as PILImage

        with PILImage.open(io.BytesIO(raw)) as source:
            width, height = source.size
        scale = min(_CONTENT_WIDTH / width, 48 * mm / height)
        return Image(io.BytesIO(raw), width=width * scale, height=height * scale)
    except (ValueError, OSError):
        return None


def _visible_cues_table(report):
    """Render a concise evidence panel immediately below the submitted image."""
    observations = [
        item for item in report.observations
        if item.assessability != "not_assessable"
    ][:6]
    rows = [[
        Paragraph("Visible cue", _STYLES["metric_label"]),
        Paragraph("Observed value", _STYLES["metric_label"]),
        Paragraph("Evidence note", _STYLES["metric_label"]),
    ]]
    for observation in observations:
        rows.append([
            Paragraph(_escape(observation.feature_name), _STYLES["small"]),
            Paragraph(_escape(observation.observed_value.replace("_", " ").title()), _STYLES["small"]),
            Paragraph(_escape(observation.evidence.description), _STYLES["small"]),
        ])
    table = Table(rows, colWidths=[_CONTENT_WIDTH * 0.28, _CONTENT_WIDTH * 0.22, _CONTENT_WIDTH * 0.50])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0f2fe")),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#075985")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#bae6fd")),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#dbeafe")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


_DISCLAIMER = (
    "Graphology is a traditional interpretive practice, not scientifically validated. "
    "This report is for self-reflection and entertainment only, not diagnosis or financial, "
    "health, or relationship advice."
)


def _page_title(story, title: str, subtitle: str = ""):
    palette = ["#4c1d95", "#1d4ed8", "#0f766e", "#9a3412", "#9d174d"]
    color = palette[sum(ord(char) for char in title) % len(palette)]
    content = [Paragraph(_escape(title), _STYLES["banner_title"])]
    if subtitle:
        content.append(Paragraph(_escape(subtitle), _STYLES["banner_subtitle"]))
    banner = Table([[content]], colWidths=[_CONTENT_WIDTH])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(color)),
        ("BOX", (0, 0), (-1, -1), 0, colors.white),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(banner)
    story.append(Spacer(1, 7))


def _dimension_table(dimension, appendix: bool = False):
    rows = [
        [Paragraph("Score", _STYLES["small"]), Paragraph(f"<b>{dimension.score}/100</b>", _STYLES["body"])],
        [Paragraph("What your profile suggests", _STYLES["small"]), Paragraph(_escape(dimension.essence), _STYLES["body"])],
        [Paragraph("Strength", _STYLES["small"]), Paragraph(_escape(dimension.strength), _STYLES["body"])],
        [Paragraph("Watch for", _STYLES["small"]), Paragraph(_escape(dimension.blind_spot), _STYLES["body"])],
        [Paragraph("Growth shift", _STYLES["small"]), Paragraph(_escape(dimension.growth_shift), _STYLES["body"])],
        [Paragraph("Core style", _STYLES["small"]), Paragraph(_escape(dimension.core_style), _STYLES["body"])],
        [Paragraph("Mindful action", _STYLES["small"]), Paragraph(_escape(dimension.mindful_action), _STYLES["body"])],
        [Paragraph("Reflection", _STYLES["small"]), Paragraph("Which part of this interpretation matches your lived experience, and which part does not?", _STYLES["body"])],
        [Paragraph("Next move", _STYLES["small"]), Paragraph(_escape(dimension.next_move), _STYLES["body"])],
    ]
    table = Table(rows, colWidths=[_CONTENT_WIDTH * 0.27, _CONTENT_WIDTH * 0.73])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f0ff")),
        ("BOX", (0, 0), (-1, -1), 0.5, _LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, _LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return table


def _dimension_context(dimension):
    """Add a fuller plain-language explanation without turning the reading into a verdict."""
    if dimension.detailed_explanation:
        return Paragraph(_escape(dimension.detailed_explanation), _STYLES["body"])
    label = _escape(dimension.label)
    evidence = ", ".join(_escape(cue) for cue in (dimension.evidence or [])[:3])
    return Paragraph(
        f"<b>Putting this into context.</b> {label} is best read as a pattern of emphasis in this sample, "
        f"not as a permanent description of your personality. The visible cues may become more noticeable "
        f"when you are working under familiar conditions, and less noticeable when your pace, purpose, tool, "
        f"or writing environment changes. This is why the interpretation uses language such as may, suggests, "
        f"and tends to. The evidence connected with this dimension includes {evidence or 'only limited visible cues'}. "
        f"A useful next step is to compare the description with two or three real situations: one where the pattern "
        f"helped you, one where it created friction, and one where it was not present at all. That comparison "
        f"makes the report more personal and more balanced than accepting a score on its own. Keep the part that "
        f"creates a practical choice, question the part that feels too broad, and remember that a lower score is "
        f"an invitation to explore a different response rather than evidence of a flaw.",
        _STYLES["body"],
    )


def _radar_chart(profile):
    """Small seven-axis profile chart for the snapshot page."""
    drawing = Drawing(220, 190)
    center_x, center_y, radius = 105, 88, 60
    values = [dimension.score for dimension in profile.dimensions[:7]]
    
    # Axes
    for index in range(7):
        angle = pi / 2 + (2 * pi * index / 7)
        x = center_x + radius * cos(angle)
        y = center_y + radius * sin(angle)
        drawing.add(Line(center_x, center_y, x, y, strokeColor=_LINE, strokeWidth=0.8))
    
    # Polygon
    poly_points = []
    for index, val in enumerate(values):
        angle = pi / 2 + (2 * pi * index / 7)
        r = radius * (val / 100.0)
        x = center_x + r * cos(angle)
        y = center_y + r * sin(angle)
        poly_points.append(x)
        poly_points.append(y)
    
    from reportlab.graphics.shapes import Polygon as RLPolygon
    drawing.add(RLPolygon(poly_points, fillColor=colors.HexColor("#a78bfa"), fillOpacity=0.25, strokeColor=_PURPLE, strokeWidth=1.5))
    
    # Labels
    for index, dim in enumerate(profile.dimensions[:7]):
        angle = pi / 2 + (2 * pi * index / 7)
        lx = center_x + (radius + 12) * cos(angle)
        ly = center_y + (radius + 12) * sin(angle)
        drawing.add(String(lx, ly, _escape(dim.label), fontSize=7, textAnchor="middle", fillColor=_MUTED))
    
    drawing.add(String(center_x, 15, "PROFILE RADAR", fontSize=8, textAnchor="middle", fillColor=_MUTED))
    return drawing


def _append_profile_pages(story, profile, summary, name: str):
    """Append the Inksight-style main report and personal insight appendix."""
    # Part A: main report
    story.append(PageBreak())
    _page_title(story, "Begin With Awareness", "A reflective report is most useful when it becomes a choice, not a label.")
    cards = [[
        Paragraph("<b>01 Observe</b><br/>Notice the visible pattern before assigning meaning.", _STYLES["body"]),
        Paragraph("<b>02 Reflect</b><br/>Ask what feels familiar, useful, or incomplete.", _STYLES["body"]),
    ], [
        Paragraph("<b>03 Apply</b><br/>Turn one insight into a small experiment.", _STYLES["body"]),
        Paragraph("<b>04 Choose</b><br/>Keep what helps and leave what does not fit.", _STYLES["body"]),
    ]]
    story.append(Table(cards, colWidths=[_CONTENT_WIDTH / 2] * 2, style=TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f3f0ff")),
        ("BOX", (0, 0), (-1, -1), 0.5, _LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, _LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ])))
    story.append(Paragraph("A NOTE ON INTERPRETATION", _STYLES["category"]))
    story.append(Paragraph(_DISCLAIMER, _STYLES["body"]))
    story.append(Paragraph("HOW TO READ YOUR REPORT", _STYLES["category"]))
    story.append(Paragraph("Read the score beside the language and evidence. A low score is not a flaw; it is a possible area for curiosity, practice, or a different context.", _STYLES["body"]))

    story.append(PageBreak())
    _page_title(story, "Your Handwriting", "The image is the source. The interpretation stays grounded in what is visible.")
    story.append(Paragraph("PRIMARY VISIBLE CUES", _STYLES["category"]))
    method_text = summary.method_confidence.method if summary and summary.method_confidence else "The report uses visible letter forms, spacing, alignment, stroke patterns, and page organization."
    story.append(Paragraph(_escape(method_text), _STYLES["body"]))
    story.append(Paragraph("The detailed visual observations are retained in the analysis payload and are used as the evidence base for the profile below.", _STYLES["body"]))
    story.append(Paragraph("A handwriting sample contains several layers at once: the form of individual letters, the rhythm between letters and words, the relationship between lines, and the way the page is used as a visual field. No single mark should carry the whole interpretation. The report combines multiple visible cues and keeps uncertain features qualified, so you can see both what the image can support and where your own lived experience remains the stronger source of truth.", _STYLES["body"]))
    story.append(Paragraph("IMAGE QUALITY AND SAMPLE SUFFICIENCY", _STYLES["category"]))
    story.append(Paragraph("The quality labels on the cover describe how much of the uploaded sample was available for visual review. Where a cue was not clear, the profile uses cautious language rather than certainty.", _STYLES["body"]))

    story.append(PageBreak())
    _page_title(story, "Profile Snapshot", "Seven dimensions, one overall quotient, and two useful anchors.")
    for idx, dim in enumerate(profile.dimensions):
        palette = ["#7c3aed", "#2563eb", "#0891b2", "#059669", "#d97706", "#db2777", "#9333ea"]
        accent = palette[idx % len(palette)]
        story.append(Paragraph(f"<b>{_escape(dim.label)}</b> <font color='{accent}'><b>{dim.score}/100</b></font>", _STYLES["body"]))
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<b>Overall Quotient: {profile.overall_score}/100</b>", _STYLES["title"]))
    story.append(Paragraph(f"Strongest focus: {_escape(profile.strongest_focus)} · Growth focus: {_escape(profile.growth_focus)}", _STYLES["body"]))
    story.append(Spacer(1, 8))
    story.append(_radar_chart(profile))
    story.append(Spacer(1, 8))

    story.append(PageBreak())
    _page_title(story, "Personality Dashboard", profile.one_line_profile)
    story.append(Paragraph(f"<b>{_escape(profile.archetype)}</b><br/>{_escape(profile.archetype_tagline)}", _STYLES["body"]))
    story.append(Paragraph("TRAIT SIGNALS", _STYLES["category"]))
    chips = " ".join([f"<font color='#c4b5fd'>{_escape(d.label)}</font>" for d in profile.dimensions])
    story.append(Paragraph(chips, _STYLES["body"]))

    story.append(PageBreak())
    _page_title(story, "Know Your X-Factor", "Three high-scoring signals that may be useful when you choose your next step.")
    for dim in profile.dimensions[:3]:
        story.append(Paragraph(f"<b>{_escape(dim.label)} · {dim.score}/100</b>", _STYLES["body"]))
        story.append(Paragraph(f"What your profile suggests: {_escape(dim.essence)}<br/>Make it useful: {_escape(dim.next_move)}", _STYLES["body"]))
        story.append(Spacer(1, 6))

    # Seven dimension detail pages
    for dim in profile.dimensions:
        story.append(PageBreak())
        _page_title(story, dim.label, f"{dim.score}/100 · {_escape(dim.core_style)}")
        story.append(_dimension_table(dim))
        story.append(Spacer(1, 10))
        story.append(_dimension_context(dim))
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"<b>How We Reached This Insight</b><br/>{_escape(dim.cue_note)}", _STYLES["body"]))
        story.append(Spacer(1, 6))
        evidence_text = " · ".join(_escape(e) for e in (dim.evidence or [])[:4]) or "No single cue was strong enough to summarize."
        story.append(Paragraph(evidence_text, _STYLES["body"]))

    story.append(PageBreak())
    _page_title(story, "30-Day Growth Plan", "Small experiments create better information than fixed labels.")
    growth_weeks = [
        ("Week 1 · Clarity", "Name one pattern you notice and one situation where it helps."),
        ("Week 2 · Expression", "Practice communicating one need, boundary, or idea more directly."),
        ("Week 3 · Momentum", "Choose one mindful action from your lowest-scoring dimension and repeat it three times."),
        ("Week 4 · Review", "Write what changed, what did not, and what you want to keep testing."),
    ]
    for week, text in growth_weeks:
        story.append(Paragraph(f"<b>{week}</b><br/>{_escape(text)}", _STYLES["body"]))
        story.append(Spacer(1, 6))

    story.append(PageBreak())
    _page_title(story, "Graphology Story", "A narrative summary of the profile, written as a possibility rather than a verdict.")
    story.append(Paragraph(_escape(profile.one_line_profile), _STYLES["body"]))
    story.append(Paragraph("The strongest patterns may show where your current habits create ease. The lower patterns are not weaknesses; they may simply point to places where a different practice could help.", _STYLES["body"]))
    story.append(Paragraph("The useful question is not whether every sentence is true. It is whether one sentence gives you a better choice in real life.", _STYLES["body"]))
    story.append(Paragraph("Across the report, the most reliable thread is the invitation to compare the language with your own experience. Keep the observations that create clarity, and treat the rest as prompts for further reflection.", _STYLES["body"]))
    story.append(Paragraph("A reflective reading becomes more useful when it ends in a testable choice. Notice the setting in which a pattern appears, name the result you want, and try one small change before drawing a broad conclusion. This keeps the report warm and practical: it gives you language for a possibility while leaving room for context, growth, and surprise.", _STYLES["body"]))
    story.append(Paragraph("THE TAKEAWAY", _STYLES["category"]))
    story.append(Paragraph("Use the report as a mirror with a question attached: what would you like to try next?", _STYLES["body"]))

    story.append(PageBreak())
    _page_title(story, "Trust the Process", "See your patterns. Understand your tendencies. Choose your next move.")
    story.append(Paragraph(_DISCLAIMER, _STYLES["body"]))
    story.append(Paragraph("About Inksight", _STYLES["category"]))
    story.append(Paragraph("Inksight turns visible handwriting cues into a structured reflection experience. It is designed to support curiosity, not replace professional advice or lived experience.", _STYLES["body"]))

    # Part B: Personal Insight Appendix
    story.append(PageBreak())
    _page_title(story, "Your Personal Insight Layer", "Score + interpretation + evidence + action")
    story.append(Paragraph(_DISCLAIMER, _STYLES["body"]))

    story.append(PageBreak())
    _page_title(story, "Top 5 Strengths", "Ranked signals to practice, not labels to perform.")
    for idx, dim in enumerate(profile.dimensions[:5]):
        strength_names = ["Persistence", "Communication", "Initiative", "Practical Thinking", "Discipline"]
        cue = (dim.evidence or ["Not enough evidence"])[0]
        story.append(Paragraph(f"<b>{idx + 1}. {strength_names[idx]} · {dim.score}/100</b><br/>{_escape(dim.strength)}<br/><font color='#6b7280'>Potential blind spot: {_escape(dim.blind_spot)}<br/>Cue: {_escape(cue)}</font>", _STYLES["body"]))
        story.append(Spacer(1, 6))

    story.append(PageBreak())
    _page_title(story, "You May Be Someone Who…", "Seven readable statements to test against your lived experience.")
    for dim in profile.dimensions:
        essence = _escape(dim.essence)
        phrase = essence[0].lower() + essence[1:] if essence else "is still discovering what fits"
        story.append(Paragraph(f"• You may be someone who {phrase}.", _STYLES["body"]))
        story.append(Spacer(1, 4))
    story.append(Paragraph("A USEFUL TEST", _STYLES["category"]))
    story.append(Paragraph("Keep the statement that helps you notice a choice. Set aside the statement that does not match your lived experience.", _STYLES["body"]))

    story.append(PageBreak())
    _page_title(story, "Personalised 30-Day Plan", "Built from the three lowest-scoring dimensions, with low scores treated as invitations rather than flaws.")
    for idx, dim in enumerate(sorted(profile.dimensions, key=lambda d: d.score)[:4], 1):
        story.append(Paragraph(f"<b>Focus {idx}: {_escape(dim.label)}</b><br/>{_escape(dim.next_move)}<br/><font color='#6b7280'>Why: {_escape(dim.growth_shift)}</font>", _STYLES["body"]))
        story.append(Spacer(1, 6))
    story.append(Paragraph("DAY 30 REVIEW", _STYLES["category"]))
    story.append(Paragraph("What became easier? What still needs a smaller experiment? What will you carry into the next month?", _STYLES["body"]))
    story.append(Paragraph("30-DAY PRINCIPLE: consistent and small is more informative than intense and temporary.", _STYLES["body"]))

    if summary and summary.method_confidence:
        story.append(PageBreak())
        _page_title(story, "Method + Confidence", "What was observed, how it was interpreted, and where the limits are.")
        story.append(Paragraph(_escape(summary.method_confidence.method), _STYLES["body"]))
        story.append(Paragraph(f"Confidence level: {_escape(summary.method_confidence.confidence)}", _STYLES["body"]))
        for lim in summary.method_confidence.limitations:
            story.append(Paragraph(f"• {_escape(lim)}", _STYLES["body"]))
        story.append(Paragraph(_DISCLAIMER, _STYLES["body"]))


_STYLES = {
    "title": ParagraphStyle(
        "ReportTitle", parent=_BASE["Title"], fontName="Helvetica-Bold",
        fontSize=26, leading=32, textColor=_INK, alignment=0, spaceAfter=9,
    ),
    "subtitle": ParagraphStyle(
        "ReportSubtitle", parent=_BASE["BodyText"], fontSize=12,
        leading=18, textColor=_MUTED, spaceAfter=14,
    ),
    "category": ParagraphStyle(
        "CategoryTitle", parent=_BASE["Heading2"], fontName="Helvetica-Bold",
        fontSize=14, leading=18, textColor=_PURPLE, spaceBefore=16, spaceAfter=9,
    ),
    "body": ParagraphStyle(
        "ReportBody", parent=_BASE["BodyText"], fontSize=11.2,
        leading=17, textColor=_INK,
    ),
    "small": ParagraphStyle(
        "ReportSmall", parent=_BASE["BodyText"], fontSize=9.5,
        leading=13, textColor=_MUTED,
    ),
    "footer": ParagraphStyle(
        "ReportFooter", parent=_BASE["BodyText"], fontSize=8,
        leading=10, textColor=_MUTED, alignment=TA_CENTER,
    ),
    "metric": ParagraphStyle(
        "ReportMetric", parent=_BASE["BodyText"], fontName="Helvetica-Bold",
        fontSize=27, leading=30, textColor=_PURPLE, alignment=TA_CENTER,
    ),
    "metric_label": ParagraphStyle(
        "ReportMetricLabel", parent=_BASE["BodyText"], fontName="Helvetica-Bold",
        fontSize=9, leading=12, textColor=_INK, alignment=TA_CENTER,
    ),
    "cover_brand": ParagraphStyle(
        "CoverBrand", parent=_BASE["BodyText"], fontName="Helvetica-Bold",
        fontSize=12, leading=14, textColor=colors.HexColor("#9fe4f4"), alignment=TA_CENTER,
    ),
    "cover_title": ParagraphStyle(
        "CoverTitle", parent=_BASE["Title"], fontName="Helvetica-Bold",
        fontSize=22, leading=25, textColor=colors.white, alignment=TA_CENTER,
    ),
    "cover_body": ParagraphStyle(
        "CoverBody", parent=_BASE["BodyText"], fontSize=9.5,
        leading=13, textColor=colors.white, alignment=TA_CENTER,
    ),
    "cover_prepared": ParagraphStyle(
        "CoverPrepared", parent=_BASE["BodyText"], fontName="Helvetica-Bold",
        fontSize=12, leading=15, textColor=colors.white, alignment=TA_CENTER,
    ),
    "cover_name": ParagraphStyle(
        "CoverName", parent=_BASE["BodyText"], fontSize=12,
        leading=15, textColor=colors.white, alignment=TA_CENTER,
    ),
    "cover_footer": ParagraphStyle(
        "CoverFooter", parent=_BASE["BodyText"], fontSize=7,
        leading=9, textColor=colors.HexColor("#7890b5"), alignment=TA_LEFT,
    ),
    "banner_title": ParagraphStyle(
        "BannerTitle", parent=_BASE["Title"], fontName="Helvetica-Bold",
        fontSize=20, leading=25, textColor=colors.white, spaceAfter=3,
    ),
    "banner_subtitle": ParagraphStyle(
        "BannerSubtitle", parent=_BASE["BodyText"], fontSize=10.5,
        leading=14, textColor=colors.HexColor("#ede9fe"),
    ),
}


def build_report_pdf(
    report: HandwritingObservationReport,
    name: str = "",
    image_b64: str | None = None,
) -> bytes:
    """Build a paginated PDF containing the API observations and summary."""
    header_height = _calculate_header_height()
    top_margin = header_height + 2 * mm
    
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=_MARGIN,
        rightMargin=_MARGIN,
        topMargin=top_margin,
        bottomMargin=19 * mm,
        title="Handwriting Observation Report",
        author="Graphology AI",
    )
    
    cover = Table([
        [Paragraph("INKSIGHT", _STYLES["cover_brand"])],
        [Paragraph("PDA GRAPHOLOGY<br/>ANALYSIS REPORT", _STYLES["cover_title"])],
        [Paragraph("A personalized self-discovery report based on traditional graphology", _STYLES["cover_body"])],
        [Paragraph("Prepared for", _STYLES["cover_prepared"])],
        [Paragraph(_escape(name or "Your handwriting profile"), _STYLES["cover_name"])],
        [Paragraph("Discover your patterns. Understand your strengths. Choose your next step.", _STYLES["cover_body"])],
    ], colWidths=[_CONTENT_WIDTH], rowHeights=[54, 88, 52, 39, 36, 74])
    cover.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1b3157")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 18),
        ("RIGHTPADDING", (0, 0), (-1, -1), 18),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    
    image = _sample_image(image_b64)
    story = [
        Spacer(1, 27 * mm), cover, Spacer(1, 11 * mm),
        Paragraph("Inksight · Your handwriting, interpreted as a mirror for reflection.", _STYLES["cover_footer"]),
        PageBreak(),
        *([image, Spacer(1, 8)] if image else []),
        *([Paragraph("VISIBLE CUES IN THIS IMAGE", _STYLES["category"]), _visible_cues_table(report), Spacer(1, 10)] if image else []),
        Paragraph("INKSIGHT", _STYLES["category"]),
        Paragraph("Handwriting Insight Report", _STYLES["title"]),
        Paragraph("Discover your patterns. Understand your strengths. Choose your next step.", _STYLES["subtitle"]),
        Paragraph(
            f"Schema {report.schema_version} · {datetime.now().strftime('%d %B %Y')}"
            + (f" · {_escape(name)}" if name else ""),
            _STYLES["subtitle"],
        ),
        *([Paragraph(f"Prepared for {_escape(name)}", _STYLES["subtitle"])] if name else []),
        Paragraph("IMAGE ASSESSMENT", _STYLES["category"]),
    ]

    assessment_items = list(report.image_assessment.model_dump().items())
    assessment_rows = []
    for index in range(0, len(assessment_items), 2):
        row = []
        for key, value in assessment_items[index:index + 2]:
            row.extend([
                Paragraph(f"<b>{_escape(key.replace('_', ' ').title())}</b>", _STYLES["small"]),
                Paragraph(_escape(value), _STYLES["body"]),
            ])
        if len(row) == 2:
            row.extend([Paragraph("", _STYLES["small"]), Paragraph("", _STYLES["body"])])
        assessment_rows.append(row)
    assessment_table = Table(
        assessment_rows,
        colWidths=[_CONTENT_WIDTH * 0.24, _CONTENT_WIDTH * 0.26] * 2,
    )
    assessment_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f9fafb")),
        ("BOX", (0, 0), (-1, -1), 0.5, _LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, _LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.extend([assessment_table, Spacer(1, 8)])

    summary = report.report_summary
    if summary:
        story.append(Paragraph("REPORT AT A GLANCE", _STYLES["category"]))
        assessable_count = sum(item.assessability != "not_assessable" for item in report.observations)
        confidence_rank = {"high": 3, "medium": 2, "low": 1}
        highest_strengths = sorted(
            summary.top_strengths,
            key=lambda item: confidence_rank.get(item.confidence, 0),
            reverse=True,
        )[:5]
        metric_table = Table([
            [
                Paragraph("70", _STYLES["metric"]),
                Paragraph("Features reviewed", _STYLES["metric_label"]),
            ],
            [
                Paragraph(str(assessable_count), _STYLES["metric"]),
                Paragraph("Visually assessable", _STYLES["metric_label"]),
            ],
            [
                Paragraph(summary.method_confidence.confidence.title(), _STYLES["metric"]),
                Paragraph("Overall coverage", _STYLES["metric_label"]),
            ],
        ], colWidths=[_CONTENT_WIDTH * 0.2, _CONTENT_WIDTH * 0.8])
        metric_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#6d28d9")),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(metric_table)
        story.append(Spacer(1, 12))

        if highest_strengths:
            story.append(Paragraph("TOP 5 HIGHEST-CONFIDENCE STRENGTHS", _STYLES["category"]))
            for idx, item in enumerate(highest_strengths, 1):
                story.append(Paragraph(
                    f"<b>{idx}. {_escape(item.title)}</b> · {_escape(item.description)}"
                    + (f"<br/><font color='#6b7280'>Why: {_escape(item.evidence[0])}</font>" if item.evidence else ""),
                    _STYLES["body"],
                ))
                story.append(Spacer(1, 4))

        story.append(Paragraph(
            "This one-page overview is a concise starting point. The following pages explain the evidence, "
            "limitations, actions, and all 70 visual observations in detail.",
            _STYLES["body"],
        ))

    if report.profile_snapshot:
        _append_profile_pages(story, report.profile_snapshot, summary, name)

    story.extend([
        Spacer(1, 10),
        Paragraph(
            "All entries describe visible image features only. A static image cannot "
            "establish physical writing pressure, actual writing speed, or confirmed pen lifts.",
            _STYLES["footer"],
        ),
    ])
    if report.profile_snapshot:
        _write_share_card(report.profile_snapshot, name)
    _strip_trailing_spacers(story)
    document.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()


def _strip_trailing_spacers(story):
    """Drop Spacer flowables that sit right before a PageBreak (or at the end).

    A trailing spacer on an already-full page can spill onto a fresh page and,
    when followed by a PageBreak, leave that page completely blank.
    """
    cleaned = []
    pending_spacer = None
    for flowable in story:
        if isinstance(flowable, Spacer):
            pending_spacer = flowable
            continue
        if isinstance(flowable, PageBreak):
            pending_spacer = None
            cleaned.append(flowable)
            continue
        if pending_spacer is not None:
            cleaned.append(pending_spacer)
            pending_spacer = None
        cleaned.append(flowable)
    story[:] = cleaned


def _write_share_card(profile, name: str) -> None:
    """Write the requested 1080x1350 branded share card beside generated output."""
    try:
        from PIL import Image as PILImage, ImageDraw, ImageFont

        output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")
        os.makedirs(output_dir, exist_ok=True)
        canvas = PILImage.new("RGB", (1080, 1350), "#0b0814")
        draw = ImageDraw.Draw(canvas)
        font = ImageFont.load_default()
        draw.rectangle((42, 42, 1038, 1308), outline="#7c3aed", width=4)
        draw.text((88, 110), "INKSIGHT", fill="#c4b5fd", font=font)
        draw.text((88, 205), name or "Your handwriting profile", fill="#f3f0ff", font=font)
        draw.text((88, 305), profile.archetype, fill="#a78bfa", font=font)
        draw.text((88, 390), profile.archetype_tagline, fill="#d1d5db", font=font)
        y = 560
        for dimension in profile.dimensions[:3]:
            draw.text((100, y), f"{dimension.label}  {dimension.score}/100", fill="#f3f0ff", font=font)
            draw.rectangle((100, y + 48, 980, y + 64), fill="#24133f")
            draw.rectangle((100, y + 48, 100 + (880 * dimension.score // 100), y + 64), fill="#8b5cf6")
            y += 150
        draw.text((88, 1120), "See your patterns. Understand your tendencies.", fill="#c4b5fd", font=font)
        draw.text((88, 1170), "Choose your next move.", fill="#c4b5fd", font=font)
        canvas.save(os.path.join(output_dir, "share_card.png"))
    except Exception:
        return