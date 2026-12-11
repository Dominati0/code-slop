import { execFile } from "node:child_process";
import * as path from "node:path";
import * as vscode from "vscode";
import { allEdits, fixesForLine, LANGUAGES, Marks, parseOutput, Range, Severity, toMarks } from "./model";

const SEVERITY: Record<Severity, vscode.DiagnosticSeverity> = {
  high: vscode.DiagnosticSeverity.Error,
  medium: vscode.DiagnosticSeverity.Warning,
  low: vscode.DiagnosticSeverity.Information,
  info: vscode.DiagnosticSeverity.Hint,
};

let diagnostics: vscode.DiagnosticCollection;
let decorations: Record<Severity | "good", vscode.TextEditorDecorationType>;
let status: vscode.StatusBarItem;
let output: vscode.OutputChannel;
const marksByFile = new Map<string, Marks>();

export function activate(context: vscode.ExtensionContext): void {
  diagnostics = vscode.languages.createDiagnosticCollection("codeslop");
  output = vscode.window.createOutputChannel("Code Slop");
  status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
  status.command = "codeslop.analyze";
  const icon = (name: string) => ({ gutterIconPath: context.asAbsolutePath(path.join("media", `${name}.svg`)),
    gutterIconSize: "contain" });
  decorations = {
    high: vscode.window.createTextEditorDecorationType(icon("finding-high")),
    medium: vscode.window.createTextEditorDecorationType(icon("finding-medium")),
    low: vscode.window.createTextEditorDecorationType(icon("finding-low")),
    info: vscode.window.createTextEditorDecorationType(icon("finding-info")),
    good: vscode.window.createTextEditorDecorationType(icon("good")),
  };
  context.subscriptions.push(diagnostics, output, status, ...Object.values(decorations));

  context.subscriptions.push(
    vscode.commands.registerCommand("codeslop.analyze", () => {
      const doc = vscode.window.activeTextEditor?.document;
      if (doc) void analyze(doc, true);
    }),
    vscode.commands.registerCommand("codeslop.fixAll", fixAll),
    vscode.commands.registerCommand("codeslop.clear", () => {
      diagnostics.clear();
      marksByFile.clear();
      vscode.window.visibleTextEditors.forEach(paint);
      status.hide();
    }),
    vscode.workspace.onDidSaveTextDocument((doc) => { if (setting("runOnSave", true)) void analyze(doc); }),
    vscode.workspace.onDidOpenTextDocument((doc) => { if (setting("runOnSave", true)) void analyze(doc); }),
    vscode.workspace.onDidCloseTextDocument((doc) => { diagnostics.delete(doc.uri); marksByFile.delete(key(doc)); }),
    vscode.window.onDidChangeVisibleTextEditors((editors) => editors.forEach(paint)),
    vscode.window.onDidChangeActiveTextEditor(updateStatus),
    vscode.languages.registerCodeActionsProvider([...LANGUAGES].map((language) => ({ language, scheme: "file" })),
      { provideCodeActions }, { providedCodeActionKinds: [vscode.CodeActionKind.QuickFix] }),
  );
  if (setting("runOnSave", true)) vscode.workspace.textDocuments.forEach((doc) => void analyze(doc));
}

export function deactivate(): void { /* disposables are in the context */ }

function setting<T>(name: string, fallback: T): T {
  return vscode.workspace.getConfiguration("codeslop").get<T>(name, fallback);
}

function key(doc: vscode.TextDocument): string { return doc.uri.toString(); }

function run(file: string): Promise<string> {
  const command = setting("command", "codeslop");
  const args = [...setting<string[]>("commandArgs", []), "analyze", file, "--format", "json", "--fix"];
  const learn = setting("learn", "off");
  if (learn !== "off") args.push("--learn", "--lang", learn);
  return new Promise((resolve, reject) => {
    execFile(command, args, { cwd: path.dirname(file), maxBuffer: 32 * 1024 * 1024, timeout: 60_000 },
      (error, stdout, stderr) => {
        // Exit 1 (a quality gate) and 3 (syntax error) still print a full report.
        if (stdout.trim().startsWith("{")) resolve(stdout);
        else {
          const err = new Error(stderr.trim() || error?.message || "codeslop printed nothing");
          if ((error as NodeJS.ErrnoException | null)?.code === "ENOENT") (err as NodeJS.ErrnoException).code = "ENOENT";
          reject(err);
        }
      });
  });
}

async function analyze(doc: vscode.TextDocument, explicit = false): Promise<void> {
  if (doc.uri.scheme !== "file" || !LANGUAGES.has(doc.languageId)) return;
  try {
    const marks = toMarks(parseOutput(await run(doc.uri.fsPath)));
    marksByFile.set(key(doc), marks);
    diagnostics.set(doc.uri, toDiagnostics(marks));
  } catch (err) {
    output.appendLine(`${doc.uri.fsPath}: ${(err as Error).message}`);
    if ((err as NodeJS.ErrnoException).code === "ENOENT") {
      void missingTool(explicit);
    } else if (explicit) {
      void vscode.window.showErrorMessage(`Code Slop could not run: ${(err as Error).message}. Check the ` +
        "codeslop.command setting.");
    }
    return;
  }
  vscode.window.visibleTextEditors.filter((e) => e.document === doc).forEach(paint);
  updateStatus();
}

const INSTALL_GUIDE = "https://github.com/Dominati0/code-slop/tree/main/apps/vscode#install-the-codeslop-tool";
let warnedMissing = false;

/** The codeslop executable was not found: say how to install it, once per session unless asked. */
async function missingTool(explicit: boolean): Promise<void> {
  if (warnedMissing && !explicit) return;
  warnedMissing = true;
  const guide = "How to install";
  const settings = "Open settings";
  const choice = await vscode.window.showWarningMessage(
    `Code Slop needs the \`${setting("command", "codeslop")}\` command-line tool, and it was not found. ` +
    "Install it, or point the codeslop.command setting at it.", guide, settings);
  if (choice === guide) void vscode.env.openExternal(vscode.Uri.parse(INSTALL_GUIDE));
  if (choice === settings) void vscode.commands.executeCommand("workbench.action.openSettings", "codeslop.command");
}

function toRange(r: Range, doc?: vscode.TextDocument): vscode.Range {
  const range = new vscode.Range(r.start.line, r.start.character, r.end.line,
    Math.min(r.end.character, 1_000_000));
  return doc ? doc.validateRange(range) : range;
}

function toDiagnostics(marks: Marks): vscode.Diagnostic[] {
  if (marks.syntaxError) {
    const d = new vscode.Diagnostic(toRange(marks.syntaxError.range), `Syntax error: ${marks.syntaxError.message}`,
      vscode.DiagnosticSeverity.Error);
    d.source = "codeslop";
    return [d];
  }
  return marks.findings.map((f) => {
    const lesson = f.lesson ? `\n\n${f.lesson}` : "";
    const d = new vscode.Diagnostic(toRange(f.range), `${f.message}\nfix: ${f.suggestion}${lesson}`,
      SEVERITY[f.severity]);
    d.source = "codeslop";
    d.code = { value: f.ruleId, target: vscode.Uri.parse("https://github.com/Dominati0/code-slop/blob/main/docs/rules.md") };
    return d;
  });
}

function paint(editor: vscode.TextEditor): void {
  const marks = marksByFile.get(key(editor.document));
  const lines: Record<Severity | "good", vscode.DecorationOptions[]> = { high: [], medium: [], low: [], info: [],
    good: [] };
  const flagged = new Set<number>();
  for (const f of marks?.findings ?? []) {
    if (flagged.has(f.range.start.line)) continue;
    flagged.add(f.range.start.line);
    const worst = marks!.findings.filter((g) => g.range.start.line === f.range.start.line)
      .map((g) => g.severity).sort((a, b) => order(b) - order(a))[0];
    lines[worst].push({ range: new vscode.Range(f.range.start.line, 0, f.range.start.line, 0),
      hoverMessage: `▶ ${f.ruleId} ${f.message}` });
  }
  if (setting("showGood", true)) {
    for (const g of marks?.good ?? []) {
      if (flagged.has(g.line)) continue;
      lines.good.push({ range: new vscode.Range(g.line, 0, g.line, 0), hoverMessage: `✓ ${g.message}` });
    }
  }
  for (const kind of Object.keys(lines) as (Severity | "good")[]) {
    editor.setDecorations(decorations[kind], lines[kind]);
  }
}

function order(s: Severity): number { return ["info", "low", "medium", "high"].indexOf(s); }

function updateStatus(): void {
  const doc = vscode.window.activeTextEditor?.document;
  const marks = doc ? marksByFile.get(key(doc)) : undefined;
  if (!marks) { status.hide(); return; }
  status.text = marks.parsed ? `$(pulse) Slop ${marks.score?.toFixed(0) ?? "?"} · ${marks.findings.length} ▶` +
    (marks.fixes.length ? ` · ${marks.fixes.filter((f) => !f.support).length} fixable` : "")
    : "$(error) Slop: syntax error";
  status.tooltip = "Code Slop quality score, findings and safe fixes. Click to re-analyse.";
  status.show();
}

function provideCodeActions(doc: vscode.TextDocument, range: vscode.Range): vscode.CodeAction[] {
  const marks = marksByFile.get(key(doc));
  if (!marks || doc.isDirty) return [];  // edits are positions in the saved file
  const actions: vscode.CodeAction[] = [];
  for (let line = range.start.line; line <= range.end.line; line++) {
    for (const fix of fixesForLine(marks, line)) {
      const action = new vscode.CodeAction(`Code Slop: ${fix.title}`, vscode.CodeActionKind.QuickFix);
      action.edit = new vscode.WorkspaceEdit();
      for (const e of fix.edits) action.edit.replace(doc.uri, toRange(e.range, doc), e.newText);
      action.diagnostics = [];
      action.isPreferred = true;
      actions.push(action);
    }
  }
  if (actions.length && marks.fixes.length > 1) {
    const all = new vscode.CodeAction("Code Slop: apply every safe fix in this file", vscode.CodeActionKind.QuickFix);
    all.command = { command: "codeslop.fixAll", title: "Apply every safe fix" };
    actions.push(all);
  }
  return actions;
}

async function fixAll(): Promise<void> {
  const editor = vscode.window.activeTextEditor;
  const marks = editor ? marksByFile.get(key(editor.document)) : undefined;
  if (!editor || !marks || marks.fixes.length === 0) {
    void vscode.window.showInformationMessage("Code Slop: nothing in this file can be fixed automatically.");
    return;
  }
  if (editor.document.isDirty) {
    void vscode.window.showWarningMessage("Code Slop: save the file first, so the fixes match it.");
    return;
  }
  const edit = new vscode.WorkspaceEdit();
  for (const e of allEdits(marks)) edit.replace(editor.document.uri, toRange(e.range, editor.document), e.newText);
  await vscode.workspace.applyEdit(edit);
}
