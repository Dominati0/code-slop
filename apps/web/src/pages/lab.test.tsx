import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { pair } from "../components/DiffView";
import { COMPARISON, DEDUPE, DEDUPE_REPORT, EXPLANATION, json, OPTIMIZATION, stubApi } from "../test/helpers";

vi.mock("../components/CodeEditor", () => import("../test/mockEditor"));

function renderAt(path: string) {
  window.history.pushState({}, "", path);
  return render(<App />);
}

function seedSession(source: string, report = DEDUPE_REPORT) {
  sessionStorage.setItem(
    "codeslop.session.v1",
    JSON.stringify({ source, filename: "dedupe.py", report, analyzedSource: source }),
  );
}

const posted = (fetchMock: ReturnType<typeof stubApi>, path: string) =>
  fetchMock.mock.calls.filter((c) => String(c[0]).endsWith(path)).map((c) => JSON.parse(String(c[1]!.body)));

describe("optimization lab", () => {
  it("is turned off with a note when the analyzer session is not Python", async () => {
    stubApi();
    sessionStorage.setItem(
      "codeslop.session.v1",
      JSON.stringify({ source: "let x = 1;\n", filename: "a.js", language: "javascript", report: null }),
    );
    renderAt("/lab");
    expect((await screen.findByRole("note")).textContent).toMatch(/Python only for now/);
    fireEvent.change(await screen.findByLabelText("Proposed code"), { target: { value: "let x = 2;\n" } });
    expect((screen.getByRole("button", { name: "Compare" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("compares a hand-written proposal without AI", async () => {
    const fetchMock = stubApi();
    seedSession(DEDUPE.original);
    renderAt("/lab");
    expect(((await screen.findByLabelText("Original code")) as HTMLTextAreaElement).value).toBe(DEDUPE.original);
    const compare = screen.getByRole("button", { name: "Compare" }) as HTMLButtonElement;
    expect(compare.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Proposed code"), { target: { value: DEDUPE.proposed } });
    fireEvent.click(compare);
    expect((await screen.findByTestId("validation-status")).textContent).toBe("static checks passed");
    expect(posted(fetchMock, "/compare")[0]).toMatchObject({ original: DEDUPE.original, proposed: DEDUPE.proposed });
    const before = COMPARISON.original.score!.overall.toFixed(1);
    const after = COMPARISON.proposed.score!.overall.toFixed(1);
    expect(screen.getByTestId("score-change").textContent).toBe(`${before} → ${after}`);
    expect(screen.getByText(/resolved: CS008/)).toBeTruthy();
    expect(screen.getByText("O(n^2) → O(n)")).toBeTruthy();
    expect(screen.getByText(/Behaviour is not verified/)).toBeTruthy();
    // AI is off on this server: no AI button, an explanation instead
    expect(screen.queryByRole("button", { name: /Ask AI/ })).toBeNull();
    expect(screen.getByText(/AI features are off on this server/)).toBeTruthy();
  });

  it("marks the comparison stale after an edit, and reject clears it", async () => {
    stubApi();
    seedSession(DEDUPE.original);
    renderAt("/lab");
    fireEvent.change(await screen.findByLabelText("Proposed code"), { target: { value: DEDUPE.proposed } });
    fireEvent.click(screen.getByRole("button", { name: "Compare" }));
    await screen.findByTestId("validation-status");
    fireEvent.change(screen.getByLabelText("Proposed code"), { target: { value: DEDUPE.proposed + "# edit\n" } });
    expect(screen.getByText(/changed since this comparison/)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Accept into analyzer" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Reject" }));
    expect(screen.queryByTestId("validation-status")).toBeNull();
    expect((screen.getByLabelText("Proposed code") as HTMLTextAreaElement).value).toBe("");
  });

  it("accept moves the proposal into the analyzer", async () => {
    stubApi();
    seedSession(DEDUPE.original);
    renderAt("/lab");
    fireEvent.change(await screen.findByLabelText("Proposed code"), { target: { value: DEDUPE.proposed } });
    fireEvent.click(screen.getByRole("button", { name: "Compare" }));
    fireEvent.click(await screen.findByRole("button", { name: "Accept into analyzer" }));
    const editor = (await screen.findByLabelText("Source code")) as HTMLTextAreaElement;
    expect(window.location.pathname).toBe("/analyze");
    expect(editor.value).toBe(DEDUPE.proposed);
  });

  it("asks for consent before an AI proposal and shows the model's claims separately", async () => {
    const fetchMock = stubApi(undefined, { ai: true });
    seedSession(DEDUPE.original);
    renderAt("/lab");
    expect(await screen.findByText(/Anthropic API \(api.anthropic.com\)/, { selector: "span" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Ask AI/ })).toBeNull();
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Ask AI for a proposal" }));
    expect(await screen.findByText(OPTIMIZATION.summary)).toBeTruthy();
    expect(posted(fetchMock, "/optimize")[0]).toMatchObject({ source: DEDUPE.original, third_party_consent: true });
    expect((screen.getByLabelText("Proposed code") as HTMLTextAreaElement).value).toBe(OPTIMIZATION.proposed_code);
    expect(screen.getByText(/AI proposal · anthropic · claude-opus-5-5/)).toBeTruthy();
    expect(screen.getByTestId("validation-status").textContent).toBe("static checks passed");
  });

  it("shows provider errors", async () => {
    stubApi(undefined, { ai: true, routes: { "/api/v1/optimize": () => json({ detail: "The model declined." }, 422) } });
    seedSession(DEDUPE.original);
    renderAt("/lab");
    fireEvent.click(await screen.findByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Ask AI for a proposal" }));
    expect((await screen.findByRole("alert")).textContent).toContain("The model declined.");
  });
});

describe("AI explanation on the report", () => {
  it("is hidden behind consent and flags claims the engine did not make", async () => {
    const fetchMock = stubApi(undefined, { ai: true });
    seedSession(DEDUPE.original);
    renderAt("/report");
    const section = (await screen.findByRole("heading", { name: /AI explanation/ })).closest("section")!;
    await within(section).findByRole("checkbox");
    expect(within(section).queryByRole("button", { name: "Explain with AI" })).toBeNull();
    fireEvent.click(within(section).getByRole("checkbox"));
    fireEvent.click(within(section).getByRole("button", { name: "Explain with AI" }));
    expect(await within(section).findByText(EXPLANATION.summary)).toBeTruthy();
    expect(posted(fetchMock, "/explain")[0]).toMatchObject({ source: DEDUPE.original, third_party_consent: true });
    expect(within(section).getByText("O(n log n)")).toBeTruthy(); // unverified claim marker
    expect(within(section).getByTestId("ai-style").textContent).toBe("Insufficient evidence");
    expect(within(section).getByText(/not a determination of authorship/)).toBeTruthy();
    // the engine score is untouched
    expect(screen.getByTestId("overall-score").textContent).toBe(DEDUPE_REPORT.score!.overall.toFixed(1));
  });

  it("consent is remembered for the session", async () => {
    stubApi(undefined, { ai: true });
    seedSession(DEDUPE.original);
    sessionStorage.setItem("codeslop.ai-consent.v1", "Anthropic API (api.anthropic.com)");
    renderAt("/report");
    expect(await screen.findByRole("button", { name: "Explain with AI" })).toBeTruthy();
  });

  it("explains that AI is off when the server has no provider", async () => {
    stubApi();
    seedSession(DEDUPE.original);
    renderAt("/report");
    await waitFor(() => expect(screen.getByText(/AI features are off on this server/)).toBeTruthy());
    expect(screen.queryByRole("button", { name: "Explain with AI" })).toBeNull();
  });
});

describe("diff pairing", () => {
  it("pairs removals with additions and keeps equal lines aligned", () => {
    const rows = pair(COMPARISON.diff);
    for (const [left, right] of rows) {
      if (left?.kind === "equal") expect(right).toBe(left);
      if (left) expect(left.kind).not.toBe("added");
      if (right) expect(right.kind).not.toBe("removed");
    }
    const changed = COMPARISON.diff.filter((d) => d.kind !== "equal").length;
    const paired = rows.filter(([l, r]) => l?.kind !== "equal" && r?.kind !== "equal").length;
    expect(paired).toBeLessThanOrEqual(changed);
  });
});
