"""Export accepted redlines as a Word document with real tracked changes (w:ins / w:del)."""
from __future__ import annotations

import io

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

AUTHOR = "Terms Checker"
DATE = "2026-01-01T00:00:00Z"


def _tracked(paragraph, text: str, kind: str, rid: int):
    el = OxmlElement(f"w:{kind}")
    el.set(qn("w:id"), str(rid))
    el.set(qn("w:author"), AUTHOR)
    el.set(qn("w:date"), DATE)
    run = OxmlElement("w:r")
    t = OxmlElement("w:delText" if kind == "del" else "w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    run.append(t)
    el.append(run)
    paragraph._p.append(el)


def build_redline_docx(result: dict, redlines: list[dict], customer: str | None, filename: str | None) -> bytes:
    d = Document()
    d.add_heading("Proposed redlines", level=1)
    sub = d.add_paragraph()
    sub.add_run(
        f"{customer or 'Customer'} - {filename or 'quote'}. Scored {result['score']} ({result['band'].upper()}) against "
        f"{result['business_unit']} standard terms. Approver: {result['band_approver']}. Demo with invented data."
    ).italic = True
    rid = 1
    accepted = [r for r in redlines if r.get("status") in ("accepted", "edited")]
    if not accepted:
        d.add_paragraph("No redlines were accepted.")
    for r in accepted:
        ref = f"Clause {r['clause_ref']}" if r.get("clause_ref") else "New clause"
        d.add_heading(f"{ref}: {r['term']}", level=3)
        p = d.add_paragraph()
        if r.get("original"):
            _tracked(p, r["original"], "del", rid)
            rid += 1
            p.add_run(" ")
        _tracked(p, r["replacement"], "ins", rid)
        rid += 1
        n = d.add_paragraph()
        run = n.add_run("Negotiation note: " + r["note"])
        run.italic = True
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
