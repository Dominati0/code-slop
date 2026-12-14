// Monaco, bundled locally (no CDN) with only the editor core and the grammars of the analysed languages
// (syntax colouring only: no TypeScript language service or worker).
import * as monaco from "monaco-editor/editor/editor.api";
import "monaco-editor/languages/definitions/cpp/register";
import "monaco-editor/languages/definitions/go/register";
import "monaco-editor/languages/definitions/java/register";
import "monaco-editor/languages/definitions/javascript/register";
import "monaco-editor/languages/definitions/python/register";
import "monaco-editor/languages/definitions/typescript/register";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";
import { useEffect, useRef } from "react";
import { useTheme } from "../lib/theme";

self.MonacoEnvironment = { getWorker: () => new EditorWorker() };

// Two editor themes tuned to the site's palette: near-monochrome syntax, with colour kept for meaning
// (coral finding lines, violet focus) rather than decoration.
monaco.editor.defineTheme("codeslop-light", {
  base: "vs",
  inherit: true,
  rules: [
    { token: "", foreground: "0a0a0a" },
    { token: "comment", foreground: "9a9a96", fontStyle: "italic" },
    { token: "keyword", foreground: "0a0a0a", fontStyle: "bold" },
    { token: "string", foreground: "5f6b52" },
    { token: "number", foreground: "8a5a2b" },
    { token: "type", foreground: "3d3d3b" },
    { token: "delimiter", foreground: "7a7a76" },
  ],
  colors: {
    "editor.background": "#ffffff",
    "editor.foreground": "#0a0a0a",
    "editorLineNumber.foreground": "#bdbdb9",
    "editorLineNumber.activeForeground": "#0a0a0a",
    "editor.lineHighlightBackground": "#f7f7f5",
    "editor.lineHighlightBorder": "#00000000",
    "editor.selectionBackground": "#7c3aed22",
    "editor.inactiveSelectionBackground": "#0000000d",
    "editorCursor.foreground": "#0a0a0a",
    "editorBracketHighlight.foreground1": "#7a7a76",
    "editorBracketHighlight.foreground2": "#7a7a76",
    "editorBracketHighlight.foreground3": "#7a7a76",
    "editorBracketHighlight.foreground4": "#7a7a76",
    "editorBracketHighlight.foreground5": "#7a7a76",
    "editorBracketHighlight.foreground6": "#7a7a76",
    "editorBracketHighlight.unexpectedBracket.foreground": "#7a7a76",
    "editorIndentGuide.background1": "#efefec",
    "editorIndentGuide.activeBackground1": "#d4d4d1",
    "editorGutter.background": "#ffffff",
    "scrollbarSlider.background": "#00000014",
    "scrollbarSlider.hoverBackground": "#00000024",
  },
});
monaco.editor.defineTheme("codeslop-dark", {
  base: "vs-dark",
  inherit: true,
  rules: [
    { token: "", foreground: "e8e8e4" },
    { token: "comment", foreground: "6a6a66", fontStyle: "italic" },
    { token: "keyword", foreground: "ffffff", fontStyle: "bold" },
    { token: "string", foreground: "a9b69a" },
    { token: "number", foreground: "d6a774" },
    { token: "type", foreground: "cfcfcb" },
    { token: "delimiter", foreground: "8a8a86" },
  ],
  colors: {
    "editor.background": "#0d0d0d",
    "editor.foreground": "#e8e8e4",
    "editorLineNumber.foreground": "#4a4a48",
    "editorLineNumber.activeForeground": "#f7f7f5",
    "editor.lineHighlightBackground": "#161616",
    "editor.lineHighlightBorder": "#00000000",
    "editor.selectionBackground": "#a78bfa33",
    "editor.inactiveSelectionBackground": "#ffffff10",
    "editorCursor.foreground": "#f7f7f5",
    "editorBracketHighlight.foreground1": "#8a8a86",
    "editorBracketHighlight.foreground2": "#8a8a86",
    "editorBracketHighlight.foreground3": "#8a8a86",
    "editorBracketHighlight.foreground4": "#8a8a86",
    "editorBracketHighlight.foreground5": "#8a8a86",
    "editorBracketHighlight.foreground6": "#8a8a86",
    "editorBracketHighlight.unexpectedBracket.foreground": "#8a8a86",
    "editorIndentGuide.background1": "#1c1c1c",
    "editorIndentGuide.activeBackground1": "#333333",
    "editorGutter.background": "#0d0d0d",
    "scrollbarSlider.background": "#ffffff14",
    "scrollbarSlider.hoverBackground": "#ffffff24",
  },
});

// Monaco measures glyphs once; re-measure when the web font finishes loading.
document.fonts?.ready.then(() => monaco.editor.remeasureFonts());

export interface Reveal {
  line: number;
  nonce: number; // changes on every request so the same line can be revealed twice
}

interface Props {
  value: string;
  onChange: (value: string) => void;
  markedLines?: number[];
  reveal?: Reveal | null;
  onRun?: () => void;
  onCursor?: (line: number, column: number) => void;
  readOnly?: boolean;
  ariaLabel?: string;
  language?: string;
}

export default function CodeEditor({
  value,
  onChange,
  markedLines = [],
  reveal,
  onRun,
  onCursor,
  readOnly,
  ariaLabel,
  language = "python",
}: Props) {
  const host = useRef<HTMLDivElement>(null);
  const editor = useRef<monaco.editor.IStandaloneCodeEditor | null>(null);
  const decorations = useRef<monaco.editor.IEditorDecorationsCollection | null>(null);
  const focus = useRef<monaco.editor.IEditorDecorationsCollection | null>(null);
  const { theme } = useTheme();
  const callbacks = useRef({ onChange, onRun, onCursor });
  callbacks.current = { onChange, onRun, onCursor };

  useEffect(() => {
    if (!host.current) return;
    const instance = monaco.editor.create(host.current, {
      value,
      language,
      theme: theme === "dark" ? "codeslop-dark" : "codeslop-light",
      automaticLayout: true,
      minimap: { enabled: false },
      fontFamily: '"Geist Mono Variable", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
      fontSize: 13,
      lineHeight: 21,
      fontLigatures: false,
      lineNumbersMinChars: 3,
      cursorBlinking: "smooth",
      cursorSmoothCaretAnimation: "on",
      smoothScrolling: true,
      overviewRulerLanes: 0,
      hideCursorInOverviewRuler: true,
      scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8, useShadows: false },
      guides: { indentation: true, bracketPairs: false },
      bracketPairColorization: { enabled: false },
      matchBrackets: "near",
      scrollBeyondLastLine: false,
      renderLineHighlight: "line",
      glyphMargin: true,
      tabSize: language === "javascript" || language === "typescript" ? 2 : 4,
      readOnly,
      ariaLabel: ariaLabel ?? "Source code",
      padding: { top: 14, bottom: 14 },
    });
    instance.onDidChangeModelContent(() => callbacks.current.onChange(instance.getValue()));
    instance.onDidChangeCursorPosition((e) => callbacks.current.onCursor?.(e.position.lineNumber, e.position.column));
    instance.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => callbacks.current.onRun?.());
    decorations.current = instance.createDecorationsCollection();
    focus.current = instance.createDecorationsCollection();
    editor.current = instance;
    return () => {
      instance.getModel()?.dispose();
      instance.dispose();
      editor.current = null;
    };
    // The editor is created once; later prop changes are applied by the effects below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const instance = editor.current;
    if (instance && instance.getValue() !== value) instance.setValue(value);
  }, [value]);

  useEffect(() => {
    monaco.editor.setTheme(theme === "dark" ? "codeslop-dark" : "codeslop-light");
  }, [theme]);

  useEffect(() => {
    const model = editor.current?.getModel();
    if (!model) return;
    monaco.editor.setModelLanguage(model, language);
    model.updateOptions({ tabSize: language === "javascript" || language === "typescript" ? 2 : 4 });
  }, [language]);

  useEffect(() => {
    decorations.current?.set(
      [...new Set(markedLines)].map((line) => ({
        range: new monaco.Range(line, 1, line, 1),
        options: { isWholeLine: true, glyphMarginClassName: "cs-finding-glyph", className: "cs-finding-line" },
      })),
    );
  }, [markedLines]);

  useEffect(() => {
    const instance = editor.current;
    if (!instance || !reveal) return;
    instance.revealLineInCenter(reveal.line);
    instance.setPosition({ lineNumber: reveal.line, column: 1 });
    focus.current?.set([
      { range: new monaco.Range(reveal.line, 1, reveal.line, 1), options: { isWholeLine: true, className: "cs-focus-line" } },
    ]);
    instance.focus();
  }, [reveal]);

  return <div ref={host} className="h-full min-h-[24rem] w-full" />;
}
