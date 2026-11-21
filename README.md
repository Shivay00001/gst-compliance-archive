# GST Historical Compliance Archive

Built by [VisionQuantech](https://visionquantech.com) — AI agents, apps & tools for small businesses.

Year-wise archive: per FY, per GSTIN, returns filed (GSTR-1/3B dates), tax paid, ITC claimed, notices, refunds. Builds a searchable timeline, flags missing periods, and exports a year-end archive pack (JSON + printable HTML). Client-side storage only.

## Run

```bash
python3 app.py            # http://localhost:8000
PORT=9001 python3 app.py  # custom port
```

Stdlib only. No keys, no sign-in, nothing uploaded.

## Tests

```bash
python3 test_sim.py    # engine tests, no server
python3 test_live.py   # live-server HTTP tests
```

## Rules

- Indian FY April–March. A regular monthly filer is expected to file GSTR-1 + GSTR-3B for each of the 12 months (24 returns); anything absent is flagged as missing.
- All figures come from the user's own entries. Verify against gst.gov.in / with a CA before relying on the archive.
- GSTIN, when given, must match the 15-character format.

## Design generations

Method: main-researcher-system — Divergence → Convergence → Validation, with the
10-framework Pattern Library (Scientific Method, Design Thinking, TRIZ, First
Principles, Stage-Gate, Lean Startup, Biomimicry, Open Innovation, Osborn-Parnes
CPS, Heilmeier's Catechism). Dual-track evaluation: Sourced track (write code, run
tests, score objectively) for anything testable; Moonshot track (Heilmeier gate)
where no benchmark exists. No gut-feel architecture picks.

- **Generation 1 (divergence):** three candidate architectures — (A) server-rendered
  app + SQLite store, (B) static single page + localStorage, (C) pure CLI script.
  TRIZ contradiction: rich interactivity vs ₹0 hosting with zero backend. First
  Principles: the app is deterministic maths over user inputs — no server state is
  fundamentally required.
- **Generation 2 (convergence):** hybrid of (B)+(C), matching the existing U-STACK
  reference apps — stdlib-only Python HTTP server + pure-logic engine module +
  fully standalone client-side JS (same maths in both), localStorage + JSON file
  persistence. Stage-Gate pass: ₹0, no dependencies, deployable as a static Cloudflare
  Pages site, testable without a server.
- **Generation 3 (validation):** hardened variant — security headers (nosniff,
  SAMEORIGIN, CSP), strict input validation, all user-rendered output escaped,
  body-size cap, no secrets, no external CDN. Sourced-track validation: sim tests
  (real maths) + live-server HTTP tests, both run and passing; production-readiness
  audit applied (safe-coding-practices, code-review by hand, production-readiness
  gate: P0 = 0). Heilmeier gate: what it does, how it is done today (spreadsheets/
  manual), what is new (instant flags + exports), who cares (small-business owners),
  risks (wrong inputs → wrong outputs; mitigated by showing inputs back), cost ₹0.

### App-specific generations
- **Gen 1:** flat list of filings, manual eyeballing of gaps.
- **Gen 2:** keyed (period, return-type) map over the 12 FY months → automatic missing-period detection (24 expected returns).
- **Gen 3 (chosen):** Gen 2 + searchable timeline + tax/ITC/refund totals + notice tracking + completeness % + JSON/printable-HTML archive pack. Validated by sim tests (full-FY 0-missing case, 21-missing case, totals).