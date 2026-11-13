#!/usr/bin/env python3
"""Sim tests for gst-compliance-archive (no server, no LLM)."""
import sys
import gst_archive_engine as E

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


def main():
    base = {"gstin": "09ABCDE1234F1Z5", "fy": "2025-26", "entries": [
        {"period": "2025-04", "return_type": "GSTR-1", "filed_date": "2025-05-11", "tax_paid": 0, "itc_claimed": 0, "refund": 0, "notice": ""},
        {"period": "2025-04", "return_type": "GSTR-3B", "filed_date": "2025-05-20", "tax_paid": 45000, "itc_claimed": 38000, "refund": 0, "notice": ""},
        {"period": "2025-05", "return_type": "GSTR-3B", "filed_date": "2025-06-20", "tax_paid": 52000, "itc_claimed": 41000, "refund": 2000, "notice": "Scrutiny"},
    ]}
    r = E.build(E.parse_inputs(base))
    check("fy months Apr25-Mar26", r["months"][0] == "2025-04" and r["months"][-1] == "2026-03" and len(r["months"]) == 12, str(r["months"]))
    check("missing 21 of 24", r["missing_count"] == 21, str(r["missing_count"]))
    check("completeness 12.5%", r["completeness_pct"] == 12.5, str(r["completeness_pct"]))
    check("total tax 97000", r["total_tax_paid"] == 97000.0, str(r["total_tax_paid"]))
    check("total itc 79000", r["total_itc_claimed"] == 79000.0, str(r["total_itc_claimed"]))
    check("net tax cash 18000", r["net_tax_cash"] == 18000.0, str(r["net_tax_cash"]))
    check("refunds 2000", r["total_refunds"] == 2000.0)
    check("notice count 1", r["notice_count"] == 1)
    check("timeline sorted", [e["period"] for e in r["timeline"]] == ["2025-04", "2025-04", "2025-05"])
    check("missing includes 2025-05 GSTR-1", {"period": "2025-05", "return_type": "GSTR-1"} in r["missing"])
    check("missing excludes filed 2025-04 3B", {"period": "2025-04", "return_type": "GSTR-3B"} not in r["missing"])
    # full FY -> zero missing
    full = {"gstin": "", "fy": "2025-26", "entries": [
        {"period": m, "return_type": rt, "filed_date": "2025-05-20", "tax_paid": 1000, "itc_claimed": 500, "refund": 0, "notice": ""}
        for m in E.fy_months(2025) for rt in ("GSTR-1", "GSTR-3B")]}
    r2 = E.build(E.parse_inputs(full))
    check("full FY zero missing", r2["missing_count"] == 0 and r2["completeness_pct"] == 100.0)
    check("full FY tax 24000", r2["total_tax_paid"] == 24000.0, str(r2["total_tax_paid"]))
    # validation
    for bad, why in [({"fy": "2025-27"}, "bad fy"), ({"fy": "2025-26", "gstin": "BAD"}, "bad gstin"),
                     ({"fy": "2025-26", "entries": [{"period": "2025-4", "return_type": "GSTR-1"}]}, "bad period"),
                     ({"fy": "2025-26", "entries": [{"period": "2025-04", "return_type": "GSTR-2"}]}, "bad return"),
                     ({"fy": "2025-26", "entries": [{"period": "2025-04", "return_type": "GSTR-1", "tax_paid": -5}]}, "neg tax")]:
        try:
            E.parse_inputs(bad)
            check("rejects " + why, False)
        except ValueError:
            check("rejects " + why, True)
    # export
    check("export md has title", "GST Compliance Archive FY 2025-26" in E.export_text(r, "md"))
    check("export html has table", "<table" in E.export_text(r, "html") and "2025-04" in E.export_text(r, "html"))
    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
