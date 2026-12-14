"""``analyze --html FILE``: one self-contained HTML page to share, for example with a lecturer or lab assistant.

The page has no scripts and no external resources: it opens offline, can be attached to an e-mail or uploaded to
a course site, and prints cleanly (one file per page). Every value comes from the engine's reports; nothing is
re-analysed here. Labels are in English or Indonesian (``--lang``).
"""

from __future__ import annotations

from datetime import datetime
from html import escape
from typing import Any

import codeslop_engine
from codeslop_engine import AnalysisReport

_SEVERITY_ORDER = ("high", "medium", "low", "info")

_WORDS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Code Slop report", "generated": "Generated", "engine": "engine", "files": "Files",
        "mean": "Mean score", "findings": "Findings", "file": "File", "language": "Language", "score": "Score",
        "lines": "Code lines", "high": "High", "medium": "Medium", "low": "Low", "info": "Info",
        "syntax": "Syntax error", "at": "at line", "dimensions": "Score by dimension", "metrics": "Metrics",
        "functions": "Functions", "mi": "Maintainability index", "cc": "Max cyclomatic complexity",
        "nesting": "Max nesting", "function": "Function", "time": "Time (est.)", "space": "Space (est.)",
        "line": "Line", "rule": "Rule", "severity": "Severity", "message": "What was found", "fix": "Suggestion",
        "none": "No findings.", "strengths": "What is already good", "code": "Code with findings marked",
        "style": "AI-style signals (heuristic, not part of the score)", "trend": "Score history",
        "runs": "runs", "about": "About these numbers", "nofunctions": "No functions.",
        "formula": "How the score is computed", "start": "Starts at line", "flines": "Lines",
    },
    "id": {
        "title": "Laporan Code Slop", "generated": "Dibuat", "engine": "engine", "files": "File",
        "mean": "Skor rata-rata", "findings": "Temuan", "file": "File", "language": "Bahasa", "score": "Skor",
        "lines": "Baris kode", "high": "Tinggi", "medium": "Sedang", "low": "Rendah", "info": "Info",
        "syntax": "Kesalahan sintaks", "at": "di baris", "dimensions": "Skor per dimensi", "metrics": "Metrik",
        "functions": "Fungsi", "mi": "Indeks maintainability", "cc": "Kompleksitas siklomatik maks.",
        "nesting": "Kedalaman nesting maks.", "function": "Fungsi", "time": "Waktu (perkiraan)",
        "space": "Memori (perkiraan)", "line": "Baris", "rule": "Aturan", "severity": "Tingkat",
        "message": "Yang ditemukan", "fix": "Saran", "none": "Tidak ada temuan.",
        "strengths": "Yang sudah baik", "code": "Kode dengan temuan ditandai",
        "style": "Sinyal gaya AI (heuristik, tidak memengaruhi skor)", "trend": "Riwayat skor",
        "runs": "kali", "about": "Tentang angka-angka ini", "nofunctions": "Tidak ada fungsi.",
        "formula": "Cara skor dihitung", "start": "Mulai baris", "flines": "Jumlah baris",
    },
}

_CSS = """
:root{--ink:#1d2330;--muted:#5f6b7a;--line:#e3e7ee;--bg:#f7f8fa;--card:#fff;--good:#1f8a4c;--ok:#b7791f;
--bad:#c53030;--high:#c53030;--medium:#b7791f;--low:#2b6cb0;--info:#718096;--mark:#fff4d6}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1040px;margin:0 auto;padding:32px 24px 64px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:20px;margin:0 0 12px}h3{font-size:15px;margin:24px 0 8px}
.meta{color:var(--muted);font-size:13px}.card{background:var(--card);border:1px solid var(--line);
border-radius:10px;padding:20px 24px;margin:20px 0}
.tiles{display:flex;gap:12px;flex-wrap:wrap;margin-top:16px}.tile{border:1px solid var(--line);border-radius:8px;
padding:10px 16px;min-width:120px}.tile b{display:block;font-size:22px}.tile span{color:var(--muted);font-size:13px}
table{border-collapse:collapse;width:100%;font-size:14px}th{text-align:left;color:var(--muted);font-weight:600;
border-bottom:1px solid var(--line);padding:6px 8px}td{border-bottom:1px solid var(--line);padding:6px 8px;
vertical-align:top}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.score{font-weight:700;font-variant-numeric:tabular-nums}.s-good{color:var(--good)}.s-ok{color:var(--ok)}
.s-bad{color:var(--bad)}.big{font-size:40px;line-height:1}.bar{height:8px;background:var(--line);border-radius:4px;
width:160px;display:inline-block;vertical-align:middle;overflow:hidden}.bar i{display:block;height:100%;
background:var(--ink)}.sev{font-size:12px;font-weight:600;padding:1px 8px;border-radius:10px;color:#fff;
white-space:nowrap}.sev-high{background:var(--high)}.sev-medium{background:var(--medium)}
.sev-low{background:var(--low)}.sev-info{background:var(--info)}code,pre{font:13px/1.45 ui-monospace,
SFMono-Regular,Menlo,Consolas,monospace}.rule{font-family:ui-monospace,monospace;font-size:13px}
.fix{color:var(--muted);font-size:13px;margin-top:2px}.head{display:flex;justify-content:space-between;
align-items:flex-start;gap:16px;flex-wrap:wrap}a{color:inherit}
.src{border:1px solid var(--line);border-radius:8px;overflow:auto;background:#fbfcfd}
.src table{font:13px/1.45 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.src td{border:0;padding:0 10px;white-space:pre}.src td.ln{color:#a0aec0;text-align:right;user-select:none;
width:1%}.src tr.flag td{background:var(--mark)}.src tr.note td{white-space:normal;color:var(--muted);
font-family:system-ui,sans-serif;font-size:12.5px;padding:2px 10px 6px}.src tr.note b{color:var(--ink)}
.good li{margin:2px 0}.muted{color:var(--muted)}.err{color:var(--bad);font-weight:600}
details summary{cursor:pointer;color:var(--muted);font-size:14px}svg.spark{vertical-align:middle}
@media print{body{background:#fff}main{padding:0}.card{border:0;padding:0;break-inside:auto}
section.file{break-before:page}details{display:block}details>summary{display:none}}
"""


def _score_class(score: float) -> str:
    return "s-good" if score >= 80 else "s-ok" if score >= 50 else "s-bad"


def _counts(report: AnalysisReport) -> dict[str, int]:
    counts = dict.fromkeys(_SEVERITY_ORDER, 0)
    for f in report.findings:
        counts[f.severity.value] += 1
    return counts


def _anchor(index: int) -> str:
    return f"file-{index + 1}"


def _spark(scores: list[float], width: int = 160, height: int = 32) -> str:
    """A small inline SVG line of scores 0–100, oldest to newest."""
    if len(scores) < 2:
        return ""
    step = width / (len(scores) - 1)
    points = " ".join(f"{i * step:.1f},{height - s / 100 * (height - 4) - 2:.1f}" for i, s in enumerate(scores))
    last_x, last_y = (len(scores) - 1) * step, height - scores[-1] / 100 * (height - 4) - 2
    return (f'<svg class="spark" width="{width + 4}" height="{height}" viewBox="-2 0 {width + 4} {height}" '
            f'role="img" aria-label="{escape(", ".join(f"{s:.1f}" for s in scores))}">'
            f'<polyline points="{points}" fill="none" stroke="currentColor" stroke-width="1.5"/>'
            f'<circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="2.5" fill="currentColor"/></svg>')


def render(reports: list[AnalysisReport], sources: list[str], *, lang: str = "en", title: str | None = None,
           history: dict[str, list[dict[str, Any]]] | None = None, history_keys: list[str | None] | None = None,
           generated: datetime | None = None) -> str:
    """The whole page. ``history`` maps a history key to its runs; ``history_keys`` gives each report's key."""
    w = _WORDS.get(lang, _WORDS["en"])
    when = (generated or datetime.now().astimezone()).strftime("%Y-%m-%d %H:%M %Z").strip()
    scored = [r.score.overall for r in reports if r.parsed and r.score]
    mean = sum(scored) / len(scored) if scored else None
    total = sum(len(r.findings) for r in reports)
    heading = escape(title or w["title"])
    out = [f'<!DOCTYPE html>\n<html lang="{lang}"><head><meta charset="utf-8">'
           f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{heading}</title>'
           f'<style>{_CSS}</style></head><body><main>']
    out.append(f'<header><h1>{heading}</h1><div class="meta">{w["generated"]} {escape(when)} · Code Slop '
               f'{w["engine"]} {escape(codeslop_engine.__version__)}</div>')
    out.append('<div class="tiles">')
    if mean is not None:
        out.append(f'<div class="tile"><b class="score {_score_class(mean)}">{mean:.1f}</b>'
                   f'<span>{w["mean"]}</span></div>')
    out.append(f'<div class="tile"><b>{len(reports)}</b><span>{w["files"]}</span></div>'
               f'<div class="tile"><b>{total}</b><span>{w["findings"]}</span></div></div></header>')

    if len(reports) > 1:
        out.append(f'<div class="card"><table><tr><th>{w["file"]}</th><th>{w["language"]}</th>'
                   f'<th class="n">{w["score"]}</th><th class="n">{w["findings"]}</th><th class="n">{w["high"]}</th>'
                   f'<th class="n">{w["medium"]}</th><th class="n">{w["low"]}</th><th class="n">{w["lines"]}</th>'
                   '</tr>')
        for i, r in enumerate(reports):
            name = escape(r.filename or "<stdin>")
            link = f'<a href="#{_anchor(i)}">{name}</a>'
            if not r.parsed or r.score is None:
                out.append(f'<tr><td>{link}</td><td>{escape(r.language)}</td>'
                           f'<td class="n err" colspan="6">{w["syntax"]}</td></tr>')
                continue
            c = _counts(r)
            out.append(f'<tr><td>{link}</td><td>{escape(r.language)}</td><td class="n score '
                       f'{_score_class(r.score.overall)}">{r.score.overall:.1f}</td><td class="n">{len(r.findings)}'
                       f'</td><td class="n">{c["high"]}</td><td class="n">{c["medium"]}</td><td class="n">{c["low"]}'
                       f'</td><td class="n">{r.metrics.code_lines if r.metrics else ""}</td></tr>')
        out.append('</table></div>')

    for i, (report, source) in enumerate(zip(reports, sources, strict=True)):
        runs = (history or {}).get((history_keys or [None] * len(reports))[i] or "", [])
        out.append(_file_section(report, source, i, w, runs))

    limitations = next((r.score.limitations for r in reports if r.parsed and r.score), [])
    formula = next((r.score.formula for r in reports if r.parsed and r.score), "")
    if limitations or formula:
        out.append(f'<div class="card"><h2>{w["about"]}</h2>')
        if formula:
            out.append(f'<p><b>{w["formula"]}:</b> {escape(formula)}</p>')
        out.append("<ul>" + "".join(f"<li>{escape(x)}</li>" for x in limitations) + "</ul></div>")
    out.append('</main></body></html>\n')
    return "".join(out)


def _file_section(report: AnalysisReport, source: str, index: int, w: dict[str, str],
                  runs: list[dict[str, Any]]) -> str:
    name = escape(report.filename or "<stdin>")
    out = [f'<section class="file card" id="{_anchor(index)}"><div class="head"><div><h2>{name}</h2>'
           f'<div class="meta">{escape(report.language)}</div></div>']
    if not report.parsed or report.score is None or report.metrics is None:
        err = report.syntax_error
        where = f' {w["at"]} {err.line}' if err and err.line else ""
        out.append(f'</div><p class="err">{w["syntax"]}{where}: {escape(err.message if err else "")}</p>')
        out.append(_source_table(source, {}))
        out.append('</section>')
        return "".join(out)
    score = report.score
    out.append(f'<div><div class="big score {_score_class(score.overall)}">{score.overall:.1f}</div>'
               f'<div class="meta">/ 100</div></div></div>')
    if len(runs) >= 2:
        scores = [r["score"] for r in runs]
        out.append(f'<h3>{w["trend"]}</h3><div class="{_score_class(scores[-1])}">{_spark(scores)} '
                   f'<span class="muted">{" → ".join(f"{s:.1f}" for s in scores[-6:])} '
                   f'({len(scores)} {w["runs"]})</span></div>')

    out.append(f'<h3>{w["dimensions"]}</h3><table>')
    for d in score.dimensions:
        out.append(f'<tr><td>{escape(d.dimension.value.capitalize())}</td><td><span class="bar"><i style="width:'
                   f'{max(0.0, min(100.0, d.score)):.0f}%"></i></span></td><td class="n">{d.score:.0f}</td>'
                   f'<td class="n muted">×{d.weight:.2f}</td></tr>')
    out.append('</table>')

    m = report.metrics
    out.append(f'<h3>{w["metrics"]}</h3><div class="tiles">'
               f'<div class="tile"><b>{m.code_lines}</b><span>{w["lines"]}</span></div>'
               f'<div class="tile"><b>{m.function_count}</b><span>{w["functions"]}</span></div>'
               f'<div class="tile"><b>{m.maintainability_index:.0f}</b><span>{w["mi"]}</span></div>'
               f'<div class="tile"><b>{m.max_cyclomatic_complexity}</b><span>{w["cc"]}</span></div>'
               f'<div class="tile"><b>{m.max_nesting_depth}</b><span>{w["nesting"]}</span></div></div>')
    if m.functions:
        out.append(f'<h3>{w["functions"]}</h3><table><tr><th>{w["function"]}</th><th class="n">{w["start"]}</th>'
                   f'<th class="n">{w["flines"]}</th><th class="n">CC</th><th>{w["time"]}</th><th>{w["space"]}</th>'
                   '</tr>')
        for f in m.functions:
            out.append(f'<tr><td><code>{escape(f.qualified_name)}</code></td><td class="n">{f.location.line}</td>'
                       f'<td class="n">{f.lines}</td><td class="n">{f.cyclomatic_complexity}</td>'
                       f'<td>{escape(f.time_complexity.notation or "?")}</td>'
                       f'<td>{escape(f.space_complexity.notation or "?")}</td></tr>')
        out.append('</table>')

    findings = sorted(report.findings, key=lambda f: (f.location.line, _SEVERITY_ORDER.index(f.severity.value)))
    out.append(f'<h3>{w["findings"]} ({len(findings)})</h3>')
    if findings:
        out.append(f'<table><tr><th class="n">{w["line"]}</th><th>{w["rule"]}</th><th>{w["severity"]}</th>'
                   f'<th>{w["message"]}</th></tr>')
        for f in findings:
            sev = f.severity.value
            out.append(f'<tr><td class="n">{f.location.line}</td><td class="rule">{escape(f.rule_id)}</td>'
                       f'<td><span class="sev sev-{sev}">{w[sev]}</span></td><td>{escape(f.message)}'
                       f'<div class="fix">{w["fix"]}: {escape(f.suggestion)}</div></td></tr>')
        out.append('</table>')
    else:
        out.append(f'<p class="muted">{w["none"]}</p>')

    if report.strengths:
        out.append(f'<h3>{w["strengths"]}</h3><ul class="good">')
        for s in report.strengths:
            out.append(f'<li><span class="rule">{escape(s.check_id)}</span> {w["line"].lower()} '
                       f'{s.location.line}: {escape(s.message)}</li>')
        out.append('</ul>')

    style = report.ai_style
    if style is not None and style.assessment != "insufficient_evidence" and style.signals:
        out.append(f'<h3>{w["style"]}</h3><table>')
        for sig in style.signals:
            lines = ", ".join(str(n) for n in sig.lines[:8]) + (" …" if len(sig.lines) > 8 else "")
            out.append(f'<tr><td class="rule">{escape(sig.signal_id)}</td><td class="n">{lines}</td>'
                       f'<td>{escape(sig.message)}</td></tr>')
        out.append(f'</table><p class="meta">{escape(style.disclaimer)}</p>')

    marks: dict[int, list] = {}
    for f in findings:
        marks.setdefault(f.location.line, []).append(f)
    out.append(f'<h3>{w["code"]}</h3>')
    out.append(_source_table(source, marks, w))
    out.append('</section>')
    return "".join(out)


def _source_table(source: str, marks: dict[int, list], w: dict[str, str] | None = None) -> str:
    rows = ['<div class="src"><table>']
    for number, line in enumerate(source.splitlines(), 1):
        flagged = number in marks
        rows.append(f'<tr{" class=flag" if flagged else ""}><td class="ln">{number}</td>'
                    f'<td>{escape(line.expandtabs(4)) or " "}</td></tr>')
        for f in marks.get(number, []):
            sev = f.severity.value
            label = w[sev] if w else sev
            rows.append(f'<tr class="note"><td></td><td><span class="sev sev-{sev}">{label}</span> '
                        f'<b class="rule">{escape(f.rule_id)}</b> {escape(f.message)}</td></tr>')
    rows.append('</table></div>')
    return "".join(rows)
