"""Learning mode: every rule teaches its idea with an exercise, in English and Indonesian."""

import ast

import pytest
from codeslop_engine import all_rules, rule_languages
from codeslop_engine.lessons import LANGUAGES, LESSONS, exercise_for

RULES = [r.rule_id for r in all_rules() if r.rule_id.startswith("CS")]


@pytest.mark.parametrize("rule_id", RULES)
def test_every_rule_has_a_lesson_in_every_language(rule_id):
    lesson = LESSONS[rule_id]
    for lang in LANGUAGES:
        assert lesson.concept[lang].strip() and lesson.task[lang].strip()
    assert lesson.code and set(lesson.code) == set(lesson.answer)


@pytest.mark.parametrize("rule_id", RULES)
def test_exercises_are_in_languages_the_rule_covers(rule_id):
    covered = set(rule_languages(rule_id)) | {"javascript" if "typescript" in rule_languages(rule_id) else ""}
    for code_lang in LESSONS[rule_id].code:
        assert code_lang in covered or (code_lang == "c" and "cpp" in covered), (rule_id, code_lang)


@pytest.mark.parametrize("rule_id", RULES)
def test_python_exercises_and_answers_parse(rule_id):
    lesson = LESSONS[rule_id]
    if "python" in lesson.code:
        ast.parse(lesson.code["python"])
        ast.parse(lesson.answer["python"])


def test_exercise_falls_back_to_the_nearest_language():
    assert exercise_for(LESSONS["CS028"], "cpp")[0] == "c"
    assert exercise_for(LESSONS["CS042"], "typescript")[0] == "javascript"
    assert exercise_for(LESSONS["CS001"], "typescript")[0] == "python"
