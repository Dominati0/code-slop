// Languages the analyzer offers. Which ones a server can actually analyse comes from /health.
import type { Language } from "./types";

export interface LanguageInfo {
  id: Language;
  label: string;
  extension: string; // used for the placeholder filename
  extensions: string[]; // accepted on upload
}

export const LANGUAGES: LanguageInfo[] = [
  { id: "python", label: "Python", extension: ".py", extensions: [".py", ".pyi"] },
  { id: "javascript", label: "JavaScript", extension: ".js", extensions: [".js", ".mjs", ".cjs", ".jsx"] },
  { id: "typescript", label: "TypeScript", extension: ".ts", extensions: [".ts", ".tsx", ".mts", ".cts"] },
  { id: "c", label: "C", extension: ".c", extensions: [".c", ".h"] },
  {
    id: "cpp",
    label: "C++",
    extension: ".cpp",
    extensions: [".cpp", ".cc", ".cxx", ".c++", ".hpp", ".hh", ".hxx", ".h++", ".ipp"],
  },
  { id: "java", label: "Java", extension: ".java", extensions: [".java"] },
  { id: "go", label: "Go", extension: ".go", extensions: [".go"] },
];

export const UPLOAD_EXTENSIONS = LANGUAGES.flatMap((l) => l.extensions);

export function languageInfo(id: Language): LanguageInfo {
  return LANGUAGES.find((l) => l.id === id) ?? LANGUAGES[0];
}

/** The language a filename's extension names, or null when it is not one the analyzer offers. */
export function languageFromFilename(filename: string): Language | null {
  const lower = filename.toLowerCase();
  const match = LANGUAGES.find((l) => l.extensions.some((ext) => lower.endsWith(ext)));
  return match ? match.id : null;
}
