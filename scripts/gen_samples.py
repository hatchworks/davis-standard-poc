#!/usr/bin/env python3
"""Generate the synthetic data pack: sample quotes (PDF / DOCX / pasted email), T&C annex,
test variants, ground-truth extraction JSON and the answer key.

EVERYTHING GENERATED HERE IS INVENTED. Names are fictional; check them against real
companies before using them in front of a client.

Run:  .venv/bin/python scripts/gen_samples.py
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import yaml
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "backend" / "data"

SUPPLIER = "Norvane Extrusion Systems"
CUSTOMER = "Pellmoor Packaging Group"

BASE = dict(
    list=2_400_000, discount=4, adv=30, ret=10, net=30, tied=True, deemed=True,
    inc="FCA", validity=60, wc=12, ws=18, fuzzy=False, labor=False, wear=False, screws=False,
    og=True, og_tol=True, ld=("cap", 5), liab=100, conseq=True, buried=False, bond=False,
    legal_no=5, fmt="pdf",
)


def spec(**kw) -> dict:
    s = copy.deepcopy(BASE)
    s.update(kw)
    return s


def money(x: float) -> str:
    return f"{x:,.0f}"


def build_sections(sp: dict) -> list[list[dict]]:
    """Return sections; each is a list of clauses {text, touches}. Numbers are assigned later."""
    secs: list[list[dict]] = []

    def C(text, **touches):
        return {"text": text, "touches": touches}

    # Section 1: price
    s1 = []
    if sp["list"] is not None:
        s1.append(C(f"Equipment. One (1) 7-layer blown-film line, Model NX-3200, per Technical Specification TS-2291. "
                    f"List price USD {money(sp['list'])}.", list_price_usd=sp["list"]))
    if sp["discount"] is not None:
        net_price = sp["list"] * (1 - sp["discount"] / 100) if sp["list"] else None
        tail = f", for a net price of USD {money(net_price)}" if net_price else ""
        s1.append(C(f"Discount. Seller grants a discount of {sp['discount']:g}% off list price{tail}.",
                    discount_pct=sp["discount"]))
    secs.append(s1)

    # Section 2: payment
    s2 = []
    if sp["adv"] is not None:
        mid = 100 - sp["adv"] - sp["ret"]
        s2.append(C(f"Payment schedule. {sp['adv']:g}% of the net price with order, {mid:g}% before shipment following "
                    f"successful factory acceptance test, and {sp['ret']:g}% at commissioning.",
                    advance_pct=sp["adv"], retention_pct=sp["ret"]))
    if sp["net"] is not None:
        s2.append(C(f"Invoice terms. Invoices are payable net {sp['net']:g} days from invoice date.", net_days=sp["net"]))
    if sp["tied"] is not None:
        if sp["tied"] and sp["deemed"]:
            s2.append(C("Acceptance. Final payment is due on the Buyer's signed acceptance certificate. Equipment is deemed "
                        "accepted 15 days after commissioning is offered if the Buyer has not notified a material "
                        "non-conformity.", payment_tied_to_acceptance=True, deemed_acceptance=True))
        elif sp["tied"]:
            s2.append(C("Acceptance. Final payment is due on the Buyer's signed acceptance certificate.",
                        payment_tied_to_acceptance=True, deemed_acceptance=False))
        else:
            s2.append(C("Acceptance. Final payment is due on commissioning.", payment_tied_to_acceptance=False,
                        deemed_acceptance=False))
    secs.append(s2)

    # Section 3: delivery
    s3 = []
    if sp["inc"] is not None:
        s3.append(C(f"Delivery. {sp['inc']} (Incoterms 2020), Seller's works. Quotation valid {sp['validity']:g} days "
                    f"from its date.", incoterms=sp["inc"], price_validity_days=sp["validity"]))
    secs.append(s3)

    # Section 4: warranty
    s4 = []
    if sp["wc"] is not None:
        if sp["fuzzy"]:
            words = {12: "one year", 18: "eighteen months", 24: "two years"}.get(sp["wc"], f"{sp['wc']} months")
            term = C(f"Warranty. The warranty runs {words} from start-up.", warranty_months_commissioning=sp["wc"])
        else:
            term = C(f"Warranty. The Seller warrants the equipment for {sp['wc']:g} months from commissioning or "
                     f"{sp['ws']:g} months from shipment, whichever occurs first.",
                     warranty_months_commissioning=sp["wc"], warranty_months_shipment=sp["ws"])
        s4.append(term)
        labor = "parts and labor, including site costs" if sp["labor"] else "replacement parts only; labor and site costs are excluded"
        wear = "Wear parts and consumables are covered." if sp["wear"] else "Wear parts and consumables are excluded."
        scr = ("Screws, barrels and dies are covered for the full warranty period." if sp["screws"]
               else "Screws, barrels and dies are excluded.")
        s4.append(C(f"Coverage. The warranty covers {labor}. {wear} {scr}",
                    warranty_labor_included=sp["labor"], warranty_wear_parts_covered=sp["wear"],
                    warranty_screws_barrels_dies_covered=sp["screws"]))
    if sp["og"]:
        if sp["og_tol"]:
            s4.append(C("Output guarantee. Seller guarantees 1,450 kg/h at the agreed test conditions, with a tolerance "
                        "of plus or minus 3%.", output_guarantee=True, output_guarantee_has_tolerance=True))
        else:
            s4.append(C("Output guarantee. Seller guarantees 1,450 kg/h output.", output_guarantee=True,
                        output_guarantee_has_tolerance=False))
    secs.append(s4)

    # Section 5 (or 11): legal
    s5 = []
    if sp["ld"]:
        if sp["ld"][0] == "cap":
            s5.append(C(f"Delay. Liquidated damages for delay are 0.5% of the contract price per full week of delay, capped "
                        f"at {sp['ld'][1]:g}% of the contract price, and are the sole remedy for delay.",
                        ld_present=True, ld_cap_pct=sp["ld"][1]))
        else:
            s5.append(C("Delay. Seller shall pay liquidated damages of 1% of the contract price per week of delay until "
                        "delivery.", ld_present=True, ld_cap_pct=None))
    if sp["liab"] is not None:
        s5.append(C(f"Liability. The Seller's total liability under this Agreement is limited to {sp['liab']:g}% of the "
                    f"contract price.", liability_cap_pct=sp["liab"]))
    if sp["buried"]:
        s5.append(C("Indemnity. Seller shall indemnify and hold the Buyer harmless from all losses, claims and expenses "
                    "arising out of the design, supply or operation of the equipment, including loss of profit, loss of "
                    "production and other consequential loss, without limit.",
                    liability_cap_pct=None, consequential_excluded=False))
    elif sp["conseq"] is not None:
        if sp["conseq"]:
            s5.append(C("Consequential loss. Neither party is liable for indirect, special or consequential damages, "
                        "including loss of profit or production.", consequential_excluded=True))
        else:
            s5.append(C("Consequential loss. The Seller is liable for the Buyer's direct and consequential losses arising "
                        "from the equipment.", consequential_excluded=False))
    if sp["bond"]:
        s5.append(C("Bond. Seller shall furnish an on-demand performance bond for 10% of the contract price.", bond=True))
    secs.append(s5)
    return secs


def number_clauses(sp: dict, secs: list[list[dict]]) -> list[dict]:
    """Assign refs and pages. Returns flat clause list in document order.
    Email format: sections 1-4 are prose paragraphs (ref = paragraph number); legal section is numbered."""
    flat: list[dict] = []
    page = 1
    if sp["fmt"] == "email":
        para = 1  # paragraph 1 is the greeting
        para += 1  # paragraph 2 is the intro
        for i, sec in enumerate(secs):
            for j, c in enumerate(sec):
                if i < 4:
                    para += 1
                    c["ref"] = f"¶{para}"
                    c["kind"] = "para"
                else:
                    c["ref"] = f"{sp['legal_no']}.{j + 1}"
                    c["kind"] = "num"
                c["page"] = 1
                flat.append(c)
        return flat
    for i, sec in enumerate(secs):
        sec_no = sp["legal_no"] if i == 4 else i + 1
        for j, c in enumerate(sec):
            c["ref"] = f"{sec_no}.{j + 1}"
            c["kind"] = "num"
            c["page"] = page if sp["fmt"] in ("pdf", "docx") else 1
            flat.append(c)
        if sec and sp["fmt"] in ("pdf", "docx") and i in (1, 3):
            page += 1
    return flat


def truth_for(sp: dict, flat: list[dict]) -> dict:
    terms: dict = {}
    concerns: list[dict] = []
    for c in flat:
        for k, v in c["touches"].items():
            if k == "bond":
                concerns.append({
                    "text": "Seller must furnish an on-demand performance bond for 10% of the contract price. "
                            "This is not covered by the standard terms sheet.",
                    "clause_ref": c["ref"], "source_text": c["text"]})
                continue
            terms[k] = {"value": v, "clause_ref": c["ref"], "page": c["page"], "source_text": c["text"], "confidence": 0.95}
    return {
        "meta": {"supplier": SUPPLIER, "customer": CUSTOMER, "list_price_usd": sp["list"]},
        "terms": terms,
        "other_concerns": concerns,
    }


# ------------------------------------------------------------------ renderers
def render_pdf(path: Path, sp: dict, flat: list[dict], title: str):
    st = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=st["Normal"], fontSize=10.5, leading=15, spaceAfter=8)
    h = ParagraphStyle("h", parent=st["Heading1"], fontSize=15)
    doc = SimpleDocTemplate(str(path), pagesize=letter, leftMargin=60, rightMargin=60, topMargin=60, bottomMargin=60)

    def footer(canvas, d):
        canvas.setFont("Helvetica", 8)
        canvas.drawString(60, 30, f"Page {d.page} of 3")

    story = [Paragraph(f"{SUPPLIER.upper()} - QUOTATION", h),
             Paragraph(f"Quotation Q-24-0815 for {CUSTOMER}. Blown-film line NX-3200.", body), Spacer(1, 8)]
    # PDF contents start on page 1, so intro lines above are not clauses we index (they become paragraphs and are ignored)
    last_page = 1
    for c in flat:
        if c["page"] != last_page:
            story.append(PageBreak())
            last_page = c["page"]
        story.append(Paragraph(f"{c['ref']}&nbsp;&nbsp;{c['text']}", body))
    # make sure we always render 3 pages
    while last_page < 3:
        story.append(PageBreak())
        last_page += 1
        story.append(Paragraph("&nbsp;", body))
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def render_docx(path: Path, sp: dict, flat: list[dict], title: str):
    d = Document()
    d.add_heading(f"{SUPPLIER} - {title}", level=1)
    d.add_paragraph(f"Quotation for {CUSTOMER}. Blown-film line NX-3200.")
    page = 1
    for c in flat:
        if c["page"] != page:
            d.add_page_break()
            page = c["page"]
        d.add_paragraph(f"{c['ref']}  {c['text']}")
    d.save(path)


def render_email(path: Path, sp: dict, flat: list[dict], title: str):
    lines = ["Hi Marta,", "",
             "Thanks for the call yesterday. To get line NX-3200 over the line before your board meets, we have "
             "sharpened the numbers. Here is where we landed:", ""]
    paras = [c for c in flat if c["kind"] == "para"]
    nums = [c for c in flat if c["kind"] == "num"]
    for c in paras:
        lines += [c["text"], ""]
    if nums:
        lines += ["Please find our contract terms excerpt below.", ""]
        for c in nums:
            lines.append(f"{c['ref']}  {c['text']}")
        lines.append("")
    lines += ["Let me know if you want to jump on a quick call.", "", "Best,", "Jordan Reyes", f"{SUPPLIER}"]
    path.write_text("\n".join(lines), encoding="utf-8")


# ------------------------------------------------------------------ definitions
SAMPLES = {
    "quote_a": dict(sp=spec(fmt="pdf"), file="quote_a_clean.pdf", label="Quote A - clean (PDF)",
                    desc="Standard terms throughout. Expect green and auto-approve.",
                    expect=dict(deviations=[], band="green")),
    "quote_b": dict(sp=spec(fmt="docx", discount=8, net=60), file="quote_b_moderate.docx",
                    label="Quote B - moderate (Word)", desc="8% discount and net 60. Expect amber.",
                    expect=dict(deviations=["discount_pct", "net_days"], band="amber")),
    "quote_c": dict(sp=spec(fmt="email", discount=14, adv=10, ret=10, wc=24, ws=None, fuzzy=True, labor=True, wear=True,
                            ld=("uncapped",), liab=None, buried=True, bond=True, legal_no=11),
                    file="quote_c_high_risk_email.txt", label="Quote C - high risk (pasted email)",
                    desc="14% discount, 10% advance, 24-month warranty with labor and wear parts, uncapped LDs, and a buried indemnity clause. Expect red, about 78.",
                    expect=dict(deviations=["discount_pct", "advance_pct", "warranty_term", "warranty_labor",
                                            "warranty_wear_parts", "ld_cap", "liability_cap", "consequential_damages"],
                                band="red", score=78)),
    "tc_annex": dict(sp=spec(fmt="docx", list=None, discount=None, adv=None, ret=None, net=None, tied=None, inc=None,
                             wc=None, ws=None, og=False, ld=("cap", 8), liab=150, conseq=False),
                     file="tc_annex_contract.docx", label="Contract T&C annex (Word)",
                     desc="Legal terms only. Shows the same engine checking contract T&Cs.",
                     expect=dict(deviations=["ld_cap", "liability_cap", "consequential_damages"])),
}

VARIANTS = {
    "v01_minor_discount": (dict(discount=6.5), ["discount_pct"]),
    "v02_net_75": (dict(net=75), ["net_days"]),
    "v03_low_advance": (dict(adv=20), ["advance_pct"]),
    "v04_retention_15": (dict(ret=15), ["retention_pct"]),
    "v05_no_deemed_acceptance": (dict(deemed=False), ["deemed_acceptance"]),
    "v06_warranty_labor": (dict(labor=True), ["warranty_labor"]),
    "v07_screws_covered": (dict(screws=True), ["warranty_screws_barrels_dies"]),
    "v08_output_no_tolerance": (dict(og_tol=False), ["output_guarantee_tolerance"]),
    "v09_liability_missing": (dict(liab=None, conseq=None), ["liability_cap", "consequential_damages"]),
    "v10_ld_incoterms_validity": (dict(ld=("cap", 10), inc="DDP", validity=120), ["ld_cap", "incoterms", "price_validity"]),
    "v11_fuzzy_long_warranty": (dict(wc=18, ws=None, fuzzy=True), ["warranty_term"]),
    "v12_mixed": (dict(discount=9, net=60, adv=25), ["discount_pct", "net_days", "advance_pct"]),
}


def main():
    (DATA / "samples").mkdir(parents=True, exist_ok=True)
    (DATA / "variants").mkdir(parents=True, exist_ok=True)
    (DATA / "truth").mkdir(parents=True, exist_ok=True)
    manifest, key = [], {"samples": {}, "variants": {}}

    for sid, d in SAMPLES.items():
        sp = d["sp"]
        flat = number_clauses(sp, build_sections(sp))
        path = DATA / "samples" / d["file"]
        {"pdf": render_pdf, "docx": render_docx, "email": render_email}[sp["fmt"]](path, sp, flat, d["label"])
        (DATA / "truth" / f"{sid}.json").write_text(json.dumps(truth_for(sp, flat), indent=2, ensure_ascii=False))
        manifest.append({"id": sid, "label": d["label"], "file": d["file"], "format": sp["fmt"], "description": d["desc"]})
        key["samples"][sid] = d["expect"]

    for vid, (over, expected) in VARIANTS.items():
        sp = spec(fmt="email", **over)
        flat = number_clauses(sp, build_sections(sp))
        path = DATA / "variants" / f"{vid}.txt"
        render_email(path, sp, flat, vid)
        (DATA / "truth" / f"{vid}.json").write_text(json.dumps(truth_for(sp, flat), indent=2, ensure_ascii=False))
        key["variants"][vid] = {"deviations": expected}

    (DATA / "samples" / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (DATA / "answer_key.yaml").write_text(
        "# Hand-written expectations, independent of the rules engine. Business unit: DSBU.\n"
        + yaml.safe_dump(key, sort_keys=False))
    print("generated", len(SAMPLES), "samples and", len(VARIANTS), "variants")


if __name__ == "__main__":
    main()
