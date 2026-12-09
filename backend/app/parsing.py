"""Turn an uploaded or pasted document into numbered clauses with page references."""
from __future__ import annotations

import io
import re

NUM_RE = re.compile(r"^(\d+(?:\.\d+)*)[.)]?\s+(\S.*)$")
FOOTER_RE = re.compile(r"^(page\s+\d+(\s+of\s+\d+)?|-\s*\d+\s*-)$", re.I)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def split_clauses(lines: list[tuple[str, int]]) -> list[dict]:
    """lines: (text, page). A numbered line starts a numbered clause. Blank lines end a clause.
    Other text starts a paragraph clause (reference like ¶3). Wrapped lines are joined."""
    clauses: list[dict] = []
    cur: dict | None = None
    para = 0
    for text, page in lines:
        t = text.strip()
        if not t:
            cur = None
            continue
        if FOOTER_RE.match(t):
            continue
        m = NUM_RE.match(t)
        if m:
            cur = {"ref": m.group(1), "text": m.group(2), "page": page}
            clauses.append(cur)
        elif cur is not None:
            cur["text"] += " " + t
        else:
            para += 1
            cur = {"ref": f"¶{para}", "text": t, "page": page}
            clauses.append(cur)
    for c in clauses:
        c["text"] = _norm(c["text"])
    return clauses


def parse_pdf(data: bytes) -> list[dict]:
    import pdfplumber

    lines: list[tuple[str, int]] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            for ln in (page.extract_text() or "").splitlines():
                lines.append((ln, i))
            lines.append(("", i))
    return split_clauses(lines)


def parse_docx(data: bytes) -> list[dict]:
    from docx import Document

    d = Document(io.BytesIO(data))
    lines: list[tuple[str, int]] = []
    page = 1
    for p in d.paragraphs:
        has_break = 'w:type="page"' in p._p.xml
        if p.text.strip():
            lines.append((p.text, page))
            lines.append(("", page))  # each Word paragraph is its own clause
        if has_break:
            page += 1
    for tbl in d.tables:
        for row in tbl.rows:
            lines.append((" | ".join(c.text.strip() for c in row.cells), page))
            lines.append(("", page))
    return split_clauses(lines)


def parse_text(text: str) -> list[dict]:
    return split_clauses([(ln, 1) for ln in text.replace("\r\n", "\n").split("\n")])


def parse_document(filename: str | None, data: bytes | None, text: str | None) -> list[dict]:
    if data is not None:
        name = (filename or "").lower()
        if name.endswith(".pdf") or data[:4] == b"%PDF":
            return parse_pdf(data)
        if name.endswith(".docx") or data[:2] == b"PK":
            return parse_docx(data)
        return parse_text(data.decode("utf-8", errors="replace"))
    return parse_text(text or "")


def clauses_to_prompt(clauses: list[dict]) -> str:
    return "\n".join(f"[{c['ref']}] (page {c['page']}) {c['text']}" for c in clauses)
