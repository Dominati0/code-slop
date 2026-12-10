// Monaco, bundled locally (no CDN) with only the editor core and Python grammar.
import * as monaco from "monaco-editor/editor/editor.api";
import "monaco-editor/languages/definitions/python/register";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";
import { useEffect, useRef } from "react";

self.MonacoEnvironment = { getWorker: () => new EditorWorker() };

monaco.editor.defineTheme("codeslop", {
  base: "vs",
  inherit: true,
  rules: [
    { token: "comment", foreground: "8a8a8a", fontStyle: "italic" },
    { token: "keyword", foreground: "000000", fontStyle: "bold" },
    { token: "string", foreground: "525252" },
    { token: "number", foreground: "404040" },
  ],
  colors: {
    "editor.background": "#ffffff",
    "editor.foreground": "#0a0a0a",
    "editorLineNumber.foreground": "#a3a3a3",
    "editorLineNumber.activeForeground": "#0a0a0a",
    "editor.lineHighlightBackground": "#f5f5f5",
    "editor.selectionBackground": "#e5e5e5",
    "editorCursor.foreground": "#000000",
    "editorIndentGuide.background1": "#f0f0f0",
  },
});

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
  readOnly?: boolean;
  ariaLabel?: string;
}

export default function CodeEditor({ value, onChange, markedLines = [], reveal, onRun, readOnly, ariaLabel }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const editor = useRef<monaco.editor.IStandaloneCodeEditor | null>(null);
  const decorations = useRef<monaco.editor.IEditorDecorationsCollection | null>(null);
  const callbacks = useRef({ onChange, onRun });
  callbacks.current = { onChange, onRun };

  useEffect(() => {
    if (!host.current) return;
    const instance = monaco.editor.create(host.current, {
      value,
      language: "python",
      theme: "codeslop",
      automaticLayout: true,
      minimap: { enabled: false },
      fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
      fontSize: 13,
      lineHeight: 20,
      scrollBeyondLastLine: false,
      renderLineHighlight: "line",
      glyphMargin: true,
      tabSize: 4,
      readOnly,
      ariaLabel: ariaLabel ?? "Source code",
      padding: { top: 12, bottom: 12 },
    });
    instance.onDidChangeModelContent(() => callbacks.current.onChange(instance.getValue()));
    instance.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => callbacks.current.onRun?.());
    decorations.current = instance.createDecorationsCollection();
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
    instance.focus();
  }, [reveal]);

  return <div ref={host} className="h-full min-h-[24rem] w-full" />;
}
