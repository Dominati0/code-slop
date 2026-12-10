import { expect, it } from "vitest";
import { SLOPPY } from "../test/helpers";
import { deductionsByFinding } from "./report";

it("pairs every finding with exactly one engine deduction", () => {
  const pairs = deductionsByFinding(SLOPPY);
  expect(pairs.size).toBe(SLOPPY.findings.length);
  expect(new Set(pairs.values()).size).toBe(SLOPPY.findings.length);
  for (const [finding, deduction] of pairs) {
    expect(deduction.source).toBe(finding.rule_id);
    expect(deduction.line).toBe(finding.location.line);
  }
});

it("distinguishes two findings of the same rule on the same line", () => {
  const sameLine = SLOPPY.findings.filter((f) => f.rule_id === "CS012");
  expect(sameLine).toHaveLength(2);
  const pairs = deductionsByFinding(SLOPPY);
  expect(pairs.get(sameLine[0])).not.toBe(pairs.get(sameLine[1]));
});
