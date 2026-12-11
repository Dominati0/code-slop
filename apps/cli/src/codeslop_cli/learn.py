"""`codeslop analyze --learn`: a short concept and a small exercise for each kind of finding, answers last."""

from __future__ import annotations

import os

from codeslop_engine import AnalysisReport, get_rule
from codeslop_engine.lessons import LANGUAGES, exercise_for, lesson
from rich.console import Console, Group
from rich.panel import Panel
from rich.syntax import Syntax
from rich.text import Text

_WORDS = {
    "en": {"title": "Learn", "intro": "One idea and one exercise per kind of finding. Try the exercises before "
                                      "reading the answers at the end.",
           "lines": "line", "linesp": "lines", "idea": "Idea", "try": "Exercise", "answers": "Answers",
           "yours": "Then fix it in your code too: line", "none": "No findings, so nothing to learn from this "
                                                                  "file. Well done."},
    "id": {"title": "Belajar", "intro": "Satu konsep dan satu latihan untuk setiap jenis temuan. Kerjakan "
                                        "latihannya dulu sebelum melihat kunci jawaban di bagian akhir.",
           "lines": "baris", "linesp": "baris", "idea": "Konsep", "try": "Latihan", "answers": "Kunci jawaban",
           "yours": "Lalu perbaiki juga di kodemu: baris", "none": "Tidak ada temuan, jadi tidak ada yang perlu "
                                                                   "dipelajari dari file ini. Bagus!"},
}
_LEXER = {"c": "c", "cpp": "cpp", "python": "python", "javascript": "javascript", "java": "java", "go": "go"}


def default_language() -> str:
    """`CODESLOP_LANG`, else Indonesian when the system locale is Indonesian, else English."""
    chosen = os.environ.get("CODESLOP_LANG", "").lower()[:2]
    if chosen in LANGUAGES:
        return chosen
    locale = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "").lower()
    return "id" if locale.startswith("id") else "en"


def lessons_json(report: dict, lang: str) -> list[dict]:
    """The lessons for a JSON report's findings, in the order their rules first appear."""
    out = []
    for rule_id in dict.fromkeys(f["rule_id"] for f in report.get("findings", [])):
        ls = lesson(rule_id)
        if ls is None:
            continue
        code_lang, code, answer = exercise_for(ls, report["language"])
        out.append({"rule_id": rule_id, "language": lang, "concept": ls.concept[lang], "task": ls.task[lang],
                    "exercise_language": code_lang, "exercise": code, "answer": answer})
    return out


def render(console: Console, report: AnalysisReport, lang: str) -> None:
    words = _WORDS[lang]
    console.print()
    console.rule(Text(f" {words['title']} ", style="bold blue"), align="left")
    lines_by_rule: dict[str, list[int]] = {}
    for f in report.findings:
        lines_by_rule.setdefault(f.rule_id, []).append(f.location.line)
    taught = [(rule_id, lesson(rule_id)) for rule_id in lines_by_rule]
    taught = [(rule_id, ls) for rule_id, ls in taught if ls is not None]
    if not taught:
        console.print(Text(words["none"], style="green"))
        return
    console.print(Text(words["intro"], style="dim"))
    answers = []
    for number, (rule_id, ls) in enumerate(taught, start=1):
        spec = get_rule(rule_id)
        lines = sorted(set(lines_by_rule[rule_id]))
        where = f"{words['linesp'] if len(lines) > 1 else words['lines']} {', '.join(map(str, lines[:6]))}" + (
            " …" if len(lines) > 6 else "")
        code_lang, code, answer = exercise_for(ls, report.language)
        body = Group(
            Text.assemble((f"{words['idea']}  ", "bold"), ls.concept[lang]),
            Text(),
            Text.assemble((f"{words['try']} {number}  ", "bold"), ls.task[lang]),
            Syntax(code, _LEXER[code_lang], theme="ansi_light", background_color="default", padding=(0, 2)),
            Text(f"{words['yours']} {', '.join(map(str, lines[:6]))}.", style="dim italic"),
        )
        title = Text.assemble((f" {rule_id} ", "bold blue"), f"{spec.name if spec else ''} · {where} ")
        console.print(Panel(body, title=title, title_align="left", border_style="blue", padding=(0, 1)))
        answers.append((number, rule_id, code_lang, answer))
    console.print()
    console.print(Text(words["answers"], style="bold"))
    for number, rule_id, code_lang, answer in answers:
        console.print(Text(f"{number}. {rule_id}", style="bold blue"))
        console.print(Syntax(answer, _LEXER[code_lang], theme="ansi_light", background_color="default",
                             padding=(0, 3)))
