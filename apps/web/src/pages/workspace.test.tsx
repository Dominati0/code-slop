import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { formatNotation, parseOrder, scalePosition } from "../lib/bigo";
import { json, SLOPPY, stubApi } from "../test/helpers";

vi.mock("../components/CodeEditor", () => import("../test/mockEditor"));

function renderAt(path: string) {
  window.history.pushState({}, "", path);
  return render(<App />);
}

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
});

describe("big-O notation", () => {
  it("reads the engine's notation", () => {
    expect(parseOrder("O(1)")).toEqual({ degree: 0, log: 0 });
    expect(parseOrder("O(n log n)")).toEqual({ degree: 1, log: 1 });
    expect(parseOrder("O(n^2)")).toEqual({ degree: 2, log: 0 });
    expect(parseOrder("unknown")).toBeNull();
    expect(scalePosition({ degree: 2, log: 0 })).toBe(4);
    expect(formatNotation("O(n^2)")).toBe("O(n²)");
  });
});

describe("dashboard", () => {
  it("says so when there is no history instead of inventing numbers", () => {
    stubApi();
    renderAt("/dashboard");
    expect(screen.getByText("No analyses yet")).toBeTruthy();
  });

  it("lists analyses run in this browser", async () => {
    stubApi();
    renderAt("/analyze");
    fireEvent.change(await screen.findByLabelText("Source code"), { target: { value: "x = 1\n" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    await screen.findByTestId("overall-score");
    fireEvent.click(screen.getAllByRole("link", { name: "Dashboard" })[0]);
    expect(await screen.findByText("Recent analyses")).toBeTruthy();
    expect(screen.getAllByText(String(SLOPPY.findings.length)).length).toBeGreaterThan(0);
  });
});

describe("fix", () => {
  it("shows the engine's verified plan and applies it with a new analysis", async () => {
    const plan = {
      language: "python",
      fixable_rules: ["CS013"],
      applied: [{ rule_id: "CS013", line: 4, title: "`except:` → `except Exception:`", note: null, resolved: true, support: false, edits: [] }],
      rejected: null,
      score_before: 40,
      score_after: 55,
      fixed: "fixed source\n",
      changed: true,
      skipped: 0,
      comparison: null,
    };
    const fetchMock = stubApi(undefined, { routes: { "/api/v1/fix": () => json(plan) } });
    renderAt("/analyze");
    fireEvent.change(await screen.findByLabelText("Source code"), { target: { value: "x = 1\n" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    await screen.findByTestId("overall-score");
    fireEvent.click(screen.getByRole("button", { name: "Fix" }));
    expect(await screen.findByText(/1 verified/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Apply and re-analyse/ }));
    expect((screen.getByLabelText("Source code") as HTMLTextAreaElement).value).toBe("fixed source\n");
    const last = fetchMock.mock.calls.filter((c) => String(c[0]).endsWith("/analyze")).pop()!;
    expect(JSON.parse(String(last[1]!.body)).source).toBe("fixed source\n");
  });
});
