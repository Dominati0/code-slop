import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { navigate } from "../lib/router";
import { resetShowcase } from "../lib/showcase";
import { COMPARISON, HEALTH, json, METHODOLOGY, SLOPPY, SLOPPY_CPP, SLOPPY_JS, stubApi, SYNTAX_ERROR } from "../test/helpers";

vi.mock("../components/CodeEditor", () => import("../test/mockEditor"));

function renderAt(path: string) {
  window.history.pushState({}, "", path);
  return render(<App />);
}

describe("landing page", () => {
  beforeEach(() => resetShowcase());

  it("analyses the example live and shows the real score", async () => {
    const fetchMock = stubApi();
    renderAt("/");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Your code runs.But is it good?");
    const score = COMPARISON.original.score!.overall.toFixed(1);
    expect((await screen.findAllByText(score)).length).toBeGreaterThan(0);
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/compare", expect.objectContaining({ method: "POST" }));
  });

  it("shows an error when the API is down", async () => {
    vi.stubGlobal("fetch", async () => {
      throw new TypeError("offline");
    });
    renderAt("/");
    expect((await screen.findByRole("alert")).textContent).toMatch(/unreachable/);
  });

  it("'Open it in the analyzer' loads the example into the editor", async () => {
    stubApi();
    renderAt("/");
    fireEvent.click(screen.getByText(/Open it in the analyzer/));
    const editor = (await screen.findByLabelText("Source code")) as HTMLTextAreaElement;
    expect(editor.value).toContain("def process(orders");
  });
});

describe("analyzer", () => {
  beforeEach(() => stubApi());

  it("starts empty with the Analyze button disabled", async () => {
    renderAt("/analyze");
    expect(screen.getByText(/Paste Python code/)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Analyze" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("sends the editor contents and renders score, findings and metrics", async () => {
    const fetchMock = stubApi();
    renderAt("/analyze");
    fireEvent.change(await screen.findByLabelText("Source code"), { target: { value: "def f(a=[]):\n    return a\n" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    expect(await screen.findByTestId("overall-score")).toBeTruthy();
    const body = JSON.parse(String(fetchMock.mock.calls.find((c) => String(c[0]).endsWith("/analyze"))![1]!.body));
    expect(body.source).toBe("def f(a=[]):\n    return a\n");
    expect(screen.getByRole("tab", { name: /Issues/ }).textContent).toContain(String(SLOPPY.findings.length));
    fireEvent.click(screen.getByRole("tab", { name: "Complexity" }));
    expect(screen.getByText("Time complexity by function")).toBeTruthy();
    expect(screen.getByTestId("marked-lines").textContent).toContain(String(SLOPPY.findings[0].location.line));
  });

  it("clicking a finding reveals its line and shows the suggestion", async () => {
    renderAt("/analyze");
    fireEvent.change(await screen.findByLabelText("Source code"), { target: { value: "x = 1\n" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    await screen.findByTestId("overall-score");
    const target = SLOPPY.findings[2];
    fireEvent.click(screen.getByText(target.message));
    expect(screen.getByTestId("revealed-line").textContent).toBe(String(target.location.line));
    expect(screen.getByText(target.suggestion)).toBeTruthy();
  });

  it("marks results as stale after the code changes", async () => {
    renderAt("/analyze");
    const editor = await screen.findByLabelText("Source code");
    fireEvent.change(editor, { target: { value: "x = 1\n" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    await screen.findByTestId("overall-score");
    fireEvent.change(editor, { target: { value: "x = 2\n" } });
    expect(screen.getByText(/modified since analysis/)).toBeTruthy();
  });

  it("shows syntax errors from the engine", async () => {
    stubApi(() => json(SYNTAX_ERROR));
    renderAt("/analyze");
    fireEvent.change(await screen.findByLabelText("Source code"), { target: { value: "def f(:\n" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    expect((await screen.findByRole("alert")).textContent).toMatch(/Syntax error on line 1/);
  });

  it("shows API errors", async () => {
    stubApi(() => json({ detail: "Source is 300000 bytes; the limit is 200000." }, 413));
    renderAt("/analyze");
    fireEvent.change(await screen.findByLabelText("Source code"), { target: { value: "x = 1\n" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    expect((await screen.findByRole("alert")).textContent).toMatch(/the limit is 200000/);
  });

  it("sends the chosen language and switches the editor grammar", async () => {
    const fetchMock = stubApi(() => json(SLOPPY_JS));
    renderAt("/analyze");
    fireEvent.change(screen.getByLabelText("Language"), { target: { value: "javascript" } });
    expect(screen.getByTestId("editor-language").textContent).toBe("javascript");
    expect(screen.getByText("untitled.js")).toBeTruthy();
    expect(screen.getByText(/rules that rest on Python semantics are skipped/)).toBeTruthy();
    fireEvent.change(await screen.findByLabelText("Source code"), { target: { value: "let x = 1;\n" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    expect(await screen.findByTestId("overall-score")).toBeTruthy();
    const body = JSON.parse(String(fetchMock.mock.calls.find((c) => String(c[0]).endsWith("/analyze"))![1]!.body));
    expect(body.language).toBe("javascript");
    expect(screen.queryByText("Optimize in Lab")).toBeNull(); // the Lab is Python only
  });

  it("analyses C++ with the C++ grammar and a preprocessor note", async () => {
    const fetchMock = stubApi(() => json(SLOPPY_CPP));
    renderAt("/analyze");
    fireEvent.change(screen.getByLabelText("Language"), { target: { value: "cpp" } });
    expect(screen.getByTestId("editor-language").textContent).toBe("cpp");
    expect(screen.getByText("untitled.cpp")).toBeTruthy();
    expect(screen.getByText(/macros count as unknown calls/)).toBeTruthy();
    fireEvent.change(await screen.findByLabelText("Source code"), { target: { value: "int x;\n" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    expect(await screen.findByTestId("overall-score")).toBeTruthy();
    const body = JSON.parse(String(fetchMock.mock.calls.find((c) => String(c[0]).endsWith("/analyze"))![1]!.body));
    expect(body.language).toBe("cpp");
    expect(screen.getAllByText(/CS008/).length).toBeGreaterThan(0);
  });

  it("uploading a .c file selects C", async () => {
    renderAt("/analyze");
    fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["int x;\n"], "main.c")] } });
    await waitFor(() => expect(screen.getByTestId("editor-language").textContent).toBe("c"));
  });

  it("loads the example for the selected language", async () => {
    renderAt("/analyze");
    fireEvent.change(screen.getByLabelText("Language"), { target: { value: "typescript" } });
    fireEvent.click(screen.getByRole("button", { name: "Example" }));
    expect((screen.getByLabelText("Source code") as HTMLTextAreaElement).value).toContain("interface Order");
    expect(screen.getAllByText("sloppy.ts").length).toBeGreaterThan(0);
  });

  it("disables languages the server cannot analyse", async () => {
    stubApi(undefined, {
      routes: { "/api/v1/health": () => json({ ...HEALTH, supported_languages: ["python"] }) },
    });
    renderAt("/analyze");
    const option = screen.getByRole("option", { name: /JavaScript/ }) as HTMLOptionElement;
    await waitFor(() => expect(option.disabled).toBe(true));
    expect(option.textContent).toMatch(/not on this server/);
  });

  it("uploading a .ts file selects TypeScript", async () => {
    renderAt("/analyze");
    fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["let x = 1;\n"], "a.ts")] } });
    await waitFor(() => expect(screen.getByTestId("editor-language").textContent).toBe("typescript"));
    expect((screen.getByLabelText("Language") as HTMLSelectElement).value).toBe("typescript");
  });

  it("loads an uploaded .py file and rejects other files", async () => {
    renderAt("/analyze");
    const input = screen.getByTestId("file-input");
    fireEvent.change(input, { target: { files: [new File(["print('hi')\n"], "hello.py")] } });
    await waitFor(() =>
      expect((screen.getByLabelText("Source code") as HTMLTextAreaElement).value).toBe("print('hi')\n"),
    );
    expect(screen.getByText("hello.py")).toBeTruthy();
    fireEvent.change(input, { target: { files: [new File(["x"], "notes.txt")] } });
    expect((await screen.findByRole("alert")).textContent).toMatch(/only Python, JavaScript, TypeScript, C, C\+\+, Java, Go files/);
  });
});

describe("report page", () => {
  it("has an empty state before any analysis", () => {
    stubApi();
    renderAt("/report");
    expect(screen.getByText("No analysis yet")).toBeTruthy();
  });

  it("shows findings with rationale, deductions and complexity reasoning", async () => {
    stubApi();
    renderAt("/analyze");
    fireEvent.change(await screen.findByLabelText("Source code"), { target: { value: "x = 1\n" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    await screen.findByTestId("overall-score");
    act(() => navigate("/report"));
    expect(await screen.findByText("Analysis report")).toBeTruthy();
    const rationale = METHODOLOGY.rules.find((r) => r.rule_id === SLOPPY.findings[0].rule_id)!.rationale;
    expect((await screen.findAllByText(rationale)).length).toBeGreaterThan(0);
    expect(screen.getByText("Where points were deducted")).toBeTruthy();
    expect(screen.getByText("Reasoning behind each estimate")).toBeTruthy();
    const findings = screen.getByRole("heading", { name: /^Findings/ }).closest("section")!;
    expect(within(findings).getAllByRole("listitem")).toHaveLength(SLOPPY.findings.length);
  });
});

describe("docs page", () => {
  it("renders the rule catalogue and weights from the API", async () => {
    stubApi();
    renderAt("/docs");
    expect(await screen.findByText("CS017")).toBeTruthy();
    expect(screen.getByTestId("languages-CS004").textContent).toBe("py js ts c c++ java go");
    expect(screen.getByTestId("languages-CS009").textContent).toBe("py js ts c++ java go");
    expect(screen.getByTestId("languages-CS014").textContent).toBe("py");
    expect(screen.getByText("Dimension weights")).toBeTruthy();
    expect(screen.getAllByText(METHODOLOGY.limitations[0]).length).toBeGreaterThan(0);
  });
});

it("unknown routes show a not-found page", () => {
  stubApi();
  renderAt("/nope");
  expect(screen.getByText("Page not found")).toBeTruthy();
});
