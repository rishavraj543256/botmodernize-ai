"""Generate the executive overview without implying production verification."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "outputs" / "product-presentation" / "Executive-Overview.pdf"
INK = colors.HexColor("#142337")
ACCENT = colors.HexColor("#12634E")

styles = {
    "tag": ParagraphStyle("Tag", fontName="Helvetica-Bold", fontSize=10, leading=14, textColor=ACCENT),
    "title": ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=33, leading=38, textColor=INK),
    "subtitle": ParagraphStyle("Subtitle", fontName="Helvetica", fontSize=14, leading=20, textColor=INK),
    "head": ParagraphStyle("Head", fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=ACCENT),
    "body": ParagraphStyle("Body", fontName="Helvetica", fontSize=11, leading=16, textColor=INK),
}

story = [
    Paragraph("EXECUTIVE PRODUCT OVERVIEW", styles["tag"]), Spacer(1, 12),
    Paragraph("BotModernize AI", styles["title"]), Spacer(1, 7),
    Paragraph("Verifiable migration for supported Excel and VBA automations", styles["subtitle"]),
]
for title, body in (
    ("The operational problem",
     "Business-critical workbooks can conceal calculations, dependencies and exceptions. A replacement adds operational risk if teams cannot explain differences or establish which rule version a reviewer approved."),
    ("The demonstration",
     "An independently created insurance example shows static workbook and VBA inspection, a restricted Python conversion, and a business-key comparison against a separately authored reference. A deliberately changed calculation gives reviewers a concrete discrepancy to investigate."),
    ("The approval decision",
     "Use differences, reconciled amounts and source references to decide whether a supported rule can move forward. Keep unsupported constructs in manual review and retain the original workflow through parallel validation."),
    ("A controlled pilot",
     "Select one to three low-risk automations with named owners. Obtain approved reference outputs before conversion. Track elapsed processing time separately from active supervision and measure benefits on comparable runs."),
    ("Deployment and security",
     "Use a synthetic environment for demonstrations and an isolated private environment for approved enterprise inputs. Define access controls, retention, backup, network restrictions and reviewer responsibilities before onboarding real data."),
    ("Scope of this edition",
     "The analyzer and compiler cover a documented subset. The demonstration does not execute legacy macros or claim general Excel equivalence, enterprise certification, employer adoption, or measured client savings."),
):
    story.extend([Spacer(1, 16), Paragraph(title, styles["head"]), Spacer(1, 3),
                  Paragraph(body, styles["body"])])

def footer(canvas, doc):
    canvas.setStrokeColor(colors.HexColor("#D3DFDB"))
    canvas.line(52, 46, 560, 46)
    canvas.setFillColor(INK)
    canvas.setFont("Helvetica", 9)
    canvas.drawString(52, 28, "Independent synthetic demonstration  |  Rishav Raj")
    canvas.drawRightString(560, 28, str(doc.page))


SimpleDocTemplate(str(OUTPUT), topMargin=52, bottomMargin=58, leftMargin=52, rightMargin=52).build(
    story, onFirstPage=footer, onLaterPages=footer
)
