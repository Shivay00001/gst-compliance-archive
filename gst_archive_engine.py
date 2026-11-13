#!/usr/bin/env python3
"""GST Historical Compliance Archive — 270 item #19.

Year-wise archive: per FY, per GSTIN, returns filed (GSTR-1/3B dates),
tax paid, ITC claimed, notices, refunds. Builds a searchable timeline,
flags missing periods, exports a year-end archive pack (JSON + printable HTML).
Client-side storage only; all figures come from user inputs.

Indian FY: April–March. Expected returns for a regular monthly filer:
GSTR-1 + GSTR-3B for each of the 12 months of the FY.
"""
import datetime
import re

GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z0-9]Z[A-Z0-9]$")
RETURNS = ("GSTR-1", "GSTR-3B", "GSTR-9", "CMP-08", "GSTR-4")


def parse_fy(value):
    if not isinstance(value, str):
        raise ValueError("fy must be a string like 2025-26")
    v = value.strip()
    m = re.match(r"^(\d{4})-(\d{2})$", v)
    if not m:
        raise ValueError("fy must be YYYY-YY, e.g. 2025-26")
    y = int(m.group(1))
    yy = int(m.group(2))
    if yy != (y + 1) % 100:
        raise ValueError("fy second part must be the year after the first, e.g. 2025-26")
    return y, v


def fy_months(start_year):
    months = []
    for i in range(12):
        y = start_year + (3 + i) // 12
        m = (3 + i) % 12 + 1
        months.append("%04d-%02d" % (y, m))
    return months


def _num(v, field):
    if v in (None, ""):
        return 0.0
    try:
        n = float(v)
    except (TypeError, ValueError):
        raise ValueError("%s must be a number" % field)
    if n < 0:
        raise ValueError("%s cannot be negative" % field)
    return n


def _date(v, field):
    if not v:
        return None
    if not isinstance(v, str):
        raise ValueError("%s must be YYYY-MM-DD" % field)
    try:
        datetime.date.fromisoformat(v.strip())
    except ValueError:
        raise ValueError("%s must be a valid YYYY-MM-DD date" % field)
    return v.strip()


def parse_inputs(payload):
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    gstin = str(payload.get("gstin", "") or "").strip().upper()
    if gstin and not GSTIN_RE.match(gstin):
        raise ValueError("gstin looks invalid — 15 characters, e.g. 09ABCDE1234F1Z5")
    start_year, fy = parse_fy(payload.get("fy", ""))
    entries = payload.get("entries")
    if entries is None:
        entries = []
    if not isinstance(entries, list) or len(entries) > 500:
        raise ValueError("entries must be a list of at most 500 rows")
    clean = []
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            raise ValueError("entry %d must be an object" % (i + 1))
        period = str(e.get("period", "") or "").strip()
        if not re.match(r"^\d{4}-\d{2}$", period):
            raise ValueError("entry %d: period must be YYYY-MM" % (i + 1))
        rtype = str(e.get("return_type", "") or "").strip().upper()
        if rtype not in RETURNS:
            raise ValueError("entry %d: return_type must be one of %s" % (i + 1, ", ".join(RETURNS)))
        clean.append({
            "period": period,
            "return_type": rtype,
            "filed_date": _date(e.get("filed_date"), "filed_date"),
            "tax_paid": _num(e.get("tax_paid"), "tax_paid"),
            "itc_claimed": _num(e.get("itc_claimed"), "itc_claimed"),
            "notice": str(e.get("notice", "") or "").strip()[:300],
            "refund": _num(e.get("refund"), "refund"),
        })
    return {"gstin": gstin, "fy": fy, "start_year": start_year, "entries": clean}


def build(inp):
    months = fy_months(inp["start_year"])
    filed = {}
    for e in inp["entries"]:
        filed.setdefault((e["period"], e["return_type"]), e)
    missing = []
    for m in months:
        for r in ("GSTR-1", "GSTR-3B"):
            if (m, r) not in filed:
                missing.append({"period": m, "return_type": r})
    timeline = sorted(inp["entries"], key=lambda e: (e["period"], e["return_type"]))
    total_tax = sum(e["tax_paid"] for e in timeline)
    total_itc = sum(e["itc_claimed"] for e in timeline)
    total_refund = sum(e["refund"] for e in timeline)
    notices = [e for e in timeline if e["notice"]]
    unfiled_dates = [e for e in timeline if not e["filed_date"]]
    months_filed = len({e["period"] for e in timeline if e["return_type"] in ("GSTR-1", "GSTR-3B")})
    completeness = round(100.0 * (24 - len(missing)) / 24, 1) if True else 0.0
    return {
        "title": "GST Compliance Archive FY %s%s" % (inp["fy"], (" — " + inp["gstin"]) if inp["gstin"] else ""),
        "gstin": inp["gstin"],
        "fy": inp["fy"],
        "months": months,
        "timeline": timeline,
        "missing": missing,
        "missing_count": len(missing),
        "months_with_filings": months_filed,
        "completeness_pct": completeness,
        "total_tax_paid": round(total_tax, 2),
        "total_itc_claimed": round(total_itc, 2),
        "total_refunds": round(total_refund, 2),
        "net_tax_cash": round(total_tax - total_itc, 2),
        "notices": notices,
        "notice_count": len(notices),
        "entries_without_filed_date": len(unfiled_dates),
        "flags": _flags(missing, notices, unfiled_dates),
    }


def _flags(missing, notices, unfiled_dates):
    flags = []
    if missing:
        flags.append("%d expected monthly return(s) missing for this FY — file or confirm non-applicability." % len(missing))
    if notices:
        flags.append("%d filing(s) carry a notice — keep the notice text with the archive." % len(notices))
    if unfiled_dates:
        flags.append("%d filing(s) have no filed date — add the date from the portal before archiving." % len(unfiled_dates))
    if not missing and not notices:
        flags.append("No missing monthly returns and no notices recorded for this FY.")
    return flags


def export_text(r, fmt):
    if fmt == "html":
        rows = "".join(
            "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                e["period"], e["return_type"], e["filed_date"] or "—",
                "%.2f" % e["tax_paid"], "%.2f" % e["itc_claimed"],
                (e["notice"] or "—")) for e in r["timeline"])
        miss = "".join("<li>%s %s</li>" % (m["period"], m["return_type"]) for m in r["missing"]) or "<li>None</li>"
        return ("<!doctype html><html><head><meta charset='utf-8'><title>%s</title></head>"
                "<body><h1>%s</h1><p>FY %s | GSTIN %s | Completeness %s%%</p>"
                "<p>Total tax paid Rs %.2f | ITC claimed Rs %.2f | Refunds Rs %.2f | Notices %d</p>"
                "<table border='1'><tr><th>Period</th><th>Return</th><th>Filed</th><th>Tax paid</th><th>ITC</th><th>Notice</th></tr>%s</table>"
                "<h2>Missing returns</h2><ul>%s</ul></body></html>") % (
                    r["title"], r["title"], r["fy"], r["gstin"] or "—", r["completeness_pct"],
                    r["total_tax_paid"], r["total_itc_claimed"], r["total_refunds"], r["notice_count"], rows, miss)
    lines = [r["title"], "FY: %s  GSTIN: %s" % (r["fy"], r["gstin"] or "—"),
             "Completeness: %s%%  Missing returns: %d" % (r["completeness_pct"], r["missing_count"]),
             "Total tax paid: Rs %.2f  ITC claimed: Rs %.2f  Refunds: Rs %.2f  Notices: %d" % (
                 r["total_tax_paid"], r["total_itc_claimed"], r["total_refunds"], r["notice_count"]),
             "", "Timeline:"]
    for e in r["timeline"]:
        lines.append("%s %s filed %s tax %.2f itc %.2f refund %.2f %s" % (
            e["period"], e["return_type"], e["filed_date"] or "no-date",
            e["tax_paid"], e["itc_claimed"], e["refund"], ("notice: " + e["notice"]) if e["notice"] else ""))
    lines.append("")
    lines.append("Missing returns:")
    for m in r["missing"]:
        lines.append("%s %s" % (m["period"], m["return_type"]))
    lines.append("")
    for f in r["flags"]:
        lines.append("FLAG: " + f)
    return "\n".join(lines) + "\n"
