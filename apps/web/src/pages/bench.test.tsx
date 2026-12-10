import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { formatBytes, formatDuration } from "../components/BenchmarkPanel";
import { BENCHMARK, DEDUPE, DEDUPE_REPORT, json, stubApi } from "../test/helpers";

vi.mock("../components/CodeEditor", () => import("../test/mockEditor"));

// `ai: true` in stubApi serves the "full" server: AI and benchmarks enabled.
async function compared(options: Parameters<typeof stubApi>[1] = {}) {
  const fetchMock = stubApi(undefined, options);
  sessionStorage.setItem(
    "codeslop.session.v1",
    JSON.stringify({ source: DEDUPE.original, filename: "dedupe.py", report: DEDUPE_REPORT, analyzedSource: DEDUPE.original }),
  );
  window.history.pushState({}, "", "/lab");
  render(<App />);
  fireEvent.change(await screen.findByLabelText("Proposed code"), { target: { value: DEDUPE.proposed } });
  fireEvent.click(screen.getByRole("button", { name: "Compare" }));
  await screen.findByTestId("validation-status");
  return fetchMock;
}

describe("benchmark panel", () => {
  it("runs both versions and shows measured times, speedup and output check", async () => {
    const fetchMock = await compared({ ai: true });
    fireEvent.click(await screen.findByRole("button", { name: "Run benchmark" }));
    const result = await screen.findByTestId("benchmark-result");
    const call = fetchMock.mock.calls.find((c) => String(c[0]).endsWith("/benchmark"))!;
    expect(JSON.parse(String(call[1]!.body))).toEqual({
      original: DEDUPE.original,
      proposed: DEDUPE.proposed,
      function: "dedupe",
      input_kind: "list[int]",
      sizes: [100, 1000, 10000],
    });
    expect(result.textContent).toContain("Same output for every generated input.");
    expect(result.textContent).toContain(`${BENCHMARK.sizes[2].speedup}×`);
    expect(result.textContent).toContain(formatDuration(BENCHMARK.original.results[0].median_ns));
    expect(result.textContent).toContain(`n${BENCHMARK.original.growth!.exponent}`);
  });

  it("says outputs differ", async () => {
    const mismatch = { ...BENCHMARK, all_outputs_match: false, sizes: BENCHMARK.sizes.map((s) => ({ ...s, outputs_match: false })) };
    await compared({ ai: true, routes: { "/api/v1/benchmark": () => json(mismatch) } });
    fireEvent.click(await screen.findByRole("button", { name: "Run benchmark" }));
    expect((await screen.findByTestId("benchmark-result")).textContent).toContain("Outputs differ");
  });

  it("shows sandbox errors from the server", async () => {
    await compared({ ai: true, routes: { "/api/v1/benchmark": () => json({ detail: "The benchmark was stopped by the CPU time limit." }, 422) } });
    fireEvent.click(await screen.findByRole("button", { name: "Run benchmark" }));
    expect((await screen.findByRole("alert")).textContent).toContain("CPU time limit");
  });

  it("explains how to benchmark locally when the server has it off", async () => {
    await compared();
    expect(await screen.findByText(/Benchmarking is off on this server/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Run benchmark" })).toBeNull();
  });
});

describe("formatting", () => {
  it("formats durations and sizes", () => {
    expect(formatDuration(1_500)).toBe("1.50 µs");
    expect(formatDuration(2_340_000)).toBe("2.34 ms");
    expect(formatDuration(12)).toBe("12.0 ns");
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2.00 KB");
  });
});
