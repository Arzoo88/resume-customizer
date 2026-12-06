"""Render a structured resume to TXT, DOCX or PDF."""
import io
from xml.sax.saxutils import escape

from docx import Document
from docx.shared import Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer


def to_text(r: dict) -> str:
    out = [r.get("name", ""), r.get("contact", ""), ""]
    if r.get("summary"):
        out += ["SUMMARY", r["summary"], ""]
    if r.get("skills"):
        out += ["SKILLS", ", ".join(r["skills"]), ""]
    if r.get("experience"):
        out.append("EXPERIENCE")
        for e in r["experience"]:
            out.append(f'{e["title"]} - {e["company"]} ({e["dates"]})')
            out += [f"  - {b}" for b in e["bullets"]]
            out.append("")
    if r.get("projects"):
        out.append("PROJECTS")
        for p in r["projects"]:
            out.append(p["name"])
            out += [f"  - {b}" for b in p["bullets"]]
            out.append("")
    if r.get("education"):
        out += ["EDUCATION", *r["education"], ""]
    if r.get("certifications"):
        out += ["CERTIFICATIONS", *r["certifications"], ""]
    return "\n".join(out).strip() + "\n"


def to_docx(r: dict) -> bytes:
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)
    doc.add_heading(r.get("name") or "Resume", level=0)
    if r.get("contact"):
        doc.add_paragraph(r["contact"])

    def heading(text):
        doc.add_heading(text, level=1)

    if r.get("summary"):
        heading("Summary")
        doc.add_paragraph(r["summary"])
    if r.get("skills"):
        heading("Skills")
        doc.add_paragraph(", ".join(r["skills"]))
    if r.get("experience"):
        heading("Experience")
        for e in r["experience"]:
            p = doc.add_paragraph()
            p.add_run(f'{e["title"]}, {e["company"]}').bold = True
            p.add_run(f'  {e["dates"]}')
            for b in e["bullets"]:
                doc.add_paragraph(b, style="List Bullet")
    if r.get("projects"):
        heading("Projects")
        for pr in r["projects"]:
            doc.add_paragraph().add_run(pr["name"]).bold = True
            for b in pr["bullets"]:
                doc.add_paragraph(b, style="List Bullet")
    if r.get("education"):
        heading("Education")
        for x in r["education"]:
            doc.add_paragraph(x)
    if r.get("certifications"):
        heading("Certifications")
        for x in r["certifications"]:
            doc.add_paragraph(x, style="List Bullet")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def to_pdf(r: dict) -> bytes:
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=20, alignment=0, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("b", parent=styles["BodyText"], fontSize=10, leading=13)
    esc = escape

    story = [Paragraph(esc(r.get("name") or "Resume"), h1)]
    if r.get("contact"):
        story.append(Paragraph(esc(r["contact"]), body))

    def bullets(items):
        return ListFlowable(
            [ListItem(Paragraph(esc(b), body), leftIndent=12) for b in items], bulletType="bullet", start="•"
        )

    if r.get("summary"):
        story += [Paragraph("Summary", h2), Paragraph(esc(r["summary"]), body)]
    if r.get("skills"):
        story += [Paragraph("Skills", h2), Paragraph(esc(", ".join(r["skills"])), body)]
    if r.get("experience"):
        story.append(Paragraph("Experience", h2))
        for e in r["experience"]:
            story.append(Paragraph(f'<b>{esc(e["title"])}, {esc(e["company"])}</b>  {esc(e["dates"])}', body))
            if e["bullets"]:
                story.append(bullets(e["bullets"]))
            story.append(Spacer(1, 4))
    if r.get("projects"):
        story.append(Paragraph("Projects", h2))
        for p in r["projects"]:
            story.append(Paragraph(f'<b>{esc(p["name"])}</b>', body))
            if p["bullets"]:
                story.append(bullets(p["bullets"]))
    if r.get("education"):
        story.append(Paragraph("Education", h2))
        story += [Paragraph(esc(x), body) for x in r["education"]]
    if r.get("certifications"):
        story += [Paragraph("Certifications", h2), bullets(r["certifications"])]

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm).build(story)
    return buf.getvalue()
