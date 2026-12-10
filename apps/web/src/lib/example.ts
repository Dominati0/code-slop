// The same example files the CLI docs use, imported verbatim from the repository.
import pythonExample from "../../../../examples/sloppy.py?raw";
import javascriptExample from "../../../../examples/sloppy.js?raw";
import typescriptExample from "../../../../examples/sloppy.ts?raw";
import cExample from "../../../../examples/sloppy.c?raw";
import cppExample from "../../../../examples/sloppy.cpp?raw";
import type { Language } from "./types";

export const EXAMPLES: Record<Language, { source: string; filename: string }> = {
  python: { source: pythonExample, filename: "sloppy.py" },
  javascript: { source: javascriptExample, filename: "sloppy.js" },
  typescript: { source: typescriptExample, filename: "sloppy.ts" },
  c: { source: cExample, filename: "sloppy.c" },
  cpp: { source: cppExample, filename: "sloppy.cpp" },
};

export const EXAMPLE_SOURCE: string = EXAMPLES.python.source;
export const EXAMPLE_FILENAME = EXAMPLES.python.filename;
