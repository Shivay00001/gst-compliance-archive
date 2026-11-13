#!/usr/bin/env python3
"""Live-server tests for gst-compliance-archive.

Run: python3 test_live.py
Starts app.py on a scratch port, exercises the real HTTP endpoints,
then shuts the server down. No LLM key needed (rule mode).
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

import gst_archive_engine as engine

BASE = os.path.dirname(os.path.abspath(__file__))
PORT = 8945
URL = "http://127.0.0.1:%d" % PORT

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


def req(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(URL + path, data=data, method=method,
                               headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def main():
    env = dict(os.environ, PORT=str(PORT))
    proc = subprocess.Popen([sys.executable, "app.py"], cwd=BASE, env=env,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                status, _ = req("GET", "/api/status")
                if status == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            check("server boots", False, "no /api/status after 5s")
            return 1
        check("status ok", status == 200)
        status, body = req("GET", "/")
        check("index serves", status == 200 and b"<form" in body)
        try:
            with urllib.request.urlopen(URL + "/", timeout=10) as resp:
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
            check("security header nosniff", hdrs.get("x-content-type-options") == "nosniff", str(hdrs.get("x-content-type-options")))
            check("security header frame", hdrs.get("x-frame-options") == "SAMEORIGIN", str(hdrs.get("x-frame-options")))
            check("security header csp", "content-security-policy" in hdrs, "")
        except Exception as e:
            check("security headers readable", False, str(e))
        status, body = req("GET", "/api/status")
        check("status body ok", status == 200 and b'"ok": true' in body)
        payload = {"gstin": "09ABCDE1234F1Z5", "fy": "2025-26", "entries": [{"period": "2025-04", "return_type": "GSTR-3B", "filed_date": "2025-05-20", "tax_paid": 45000, "itc_claimed": 38000, "refund": 0, "notice": ""}]}
        status, body = req("POST", "/api/calc", payload)
        check("calc 200", status == 200, str(status) + " " + body[:200].decode(errors="replace"))
        j = json.loads(body)
        check("calc tax total", j["result"]["total_tax_paid"] == 45000.0, str(j["result"]))
        check("calc missing 23", j["result"]["missing_count"] == 23, str(j["result"]["missing_count"]))
        check("calc completeness", j["result"]["completeness_pct"] == 4.2, str(j["result"]["completeness_pct"]))
        status, body = req("POST", "/api/calc", {"__bad__": True})
        check("bad input 400s", status == 400, str(status))
        status, body = req("POST", "/api/save", {"result": j["result"]})
        check("save 200", status == 200, str(status))
        eid = json.loads(body)["id"]
        status, body = req("GET", "/api/items")
        check("list shows saved", status == 200 and eid.encode() in body)
        status, body = req("GET", "/api/item/" + eid)
        check("open saved", status == 200 and eid.encode() in body)
        status, body = req("GET", "/api/export/" + eid + "?fmt=md")
        check("export md", status == 200 and len(body) > 20)
        status, body = req("GET", "/api/export/" + eid + "?fmt=json")
        check("export json", status == 200)
        status, body = req("GET", "/api/export/" + eid + "?fmt=zzz")
        check("export bad fmt 400s", status == 400)
        status, body = req("POST", "/api/delete", {"id": eid})
        check("delete ok", status == 200)
        status, body = req("GET", "/api/item/" + eid)
        check("deleted gone", status == 404)
        status, body = req("POST", "/api/calc", "not a dict")
        check("non-dict body 400s", status == 400)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
