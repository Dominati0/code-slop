import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { SLOPPY } from "../test/helpers";
import { FindingsList } from "./FindingsList";
import { ScoreSummary } from "./ScoreSummary";

it("ScoreSummary shows the overall score and seven dimension meters", () => {
  render(<ScoreSummary score={SLOPPY.score!} />);
  expect(screen.getByTestId("overall-score").textContent).toBe(SLOPPY.score!.overall.toFixed(1));
  const meters = screen.getAllByRole("meter");
  expect(meters).toHaveLength(7);
  expect(meters[0].getAttribute("aria-valuenow")).toBe(String(Math.round(SLOPPY.score!.dimensions[0].score)));
  // The sloppy fixture's findings pile up, so the issue bound, not the dimension average, sets the score.
  const bounds = screen.getByTestId("score-bounds").textContent!;
  expect(bounds).toContain(`dimension average (${SLOPPY.score!.dimension_average.toFixed(1)})`);
  expect(bounds).toContain(`issue bound (${SLOPPY.score!.overall.toFixed(1)}:`);
});

it("FindingsList renders every finding and reports selection", () => {
  const onSelect = vi.fn();
  render(<FindingsList findings={SLOPPY.findings} onSelect={onSelect} />);
  const items = screen.getAllByRole("button");
  expect(items).toHaveLength(SLOPPY.findings.length);
  fireEvent.click(items[1]);
  expect(onSelect).toHaveBeenCalledWith(SLOPPY.findings[1]);
});

it("FindingsList has an empty state", () => {
  render(<FindingsList findings={[]} />);
  expect(screen.getByText(/No findings/)).toBeTruthy();
});
