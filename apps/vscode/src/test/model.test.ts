import { strict as assert } from "node:assert";
import { test } from "node:test";
import { allEdits, fixesForLine, parseOutput, toMarks } from "../model";

const REPORT = {
  parsed: true,
  score: { overall: 81.5 },
  findings: [{
    rule_id: "CS028", name: "unbounded-string-write", severity: "medium", message: "`scanf` reads `%s`…",
    suggestion: "Use `%49s`", location: { line: 5, column: 5, end_line: 5, end_column: 22 },
  }],
  strengths: [{ check_id: "GP003", message: "checked", location: { line: 7, column: 5 } }],
  metrics: { functions: [
    { qualified_name: "main", location: { line: 3, column: 1, end_line: 9 } },
    { qualified_name: "helper", location: { line: 11, column: 1, end_line: 13 } },
  ] },
  fixes: { applied: [
    { rule_id: "CS028", line: 5, title: "give `scanf` a width", note: null, support: false,
      edits: [{ start: { line: 5, column: 13 }, end: { line: 5, column: 13 }, text: "49" }] },
    { rule_id: "CS028", line: 2, title: "add #include", note: null, support: true,
      edits: [{ start: { line: 2, column: 1 }, end: { line: 2, column: 1 }, text: "#include <string.h>\n" }] },
  ] },
  lessons: [{ rule_id: "CS028", concept: "Arrays have a fixed size." }],
};

test("findings become 0-based ranges with their lesson", () => {
  const marks = toMarks(REPORT);
  assert.equal(marks.score, 81.5);
  assert.deepEqual(marks.findings[0].range, { start: { line: 4, character: 4 }, end: { line: 4, character: 21 } });
  assert.equal(marks.findings[0].lesson, "Arrays have a fixed size.");
});

test("strengths and functions without findings are marked good", () => {
  const good = toMarks(REPORT).good.map((g) => g.line).sort((a, b) => a - b);
  assert.deepEqual(good, [6, 10]);
});

test("a quick fix carries the supporting edits it needs", () => {
  const marks = toMarks(REPORT);
  const [fix] = fixesForLine(marks, 4);
  assert.equal(fix.edits.length, 2);
  assert.deepEqual(fix.edits[0], { range: { start: { line: 4, character: 12 }, end: { line: 4, character: 12 } },
    newText: "49" });
  assert.equal(fixesForLine(marks, 1).length, 0);  // a supporting edit is not a fix on its own
  assert.equal(allEdits(marks).length, 2);
});

test("a syntax error is one mark", () => {
  const marks = toMarks({ parsed: false, syntax_error: { message: "expected ;", line: 3, column: 7 } });
  assert.equal(marks.parsed, false);
  assert.deepEqual(marks.syntaxError?.range.start, { line: 2, character: 6 });
});

test("the multi-file wrapper is unwrapped", () => {
  assert.equal(parseOutput(JSON.stringify({ reports: [REPORT] })).score.overall, 81.5);
  assert.equal(parseOutput(JSON.stringify(REPORT)).score.overall, 81.5);
});
