"""Collect what the browser build of the engine needs into .pages-public/ (the static build's public dir).

Run before `vite build` for the static (GitHub Pages) build, from anywhere:

    python3 apps/web/scripts/prepare_browser_engine.py

It copies Pyodide (Python compiled to WebAssembly), web-tree-sitter and the grammar .wasm files from
node_modules (run `npm ci` first), and zips the engine's Python source with the browser glue module.
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

WEB = Path(__file__).resolve().parents[1]
REPO = WEB.parents[1]
MODULES = WEB / "node_modules"
PUBLIC = WEB / ".pages-public"  # public/ plus browser-engine/; only `vite --mode pages` uses it
OUT = PUBLIC / "browser-engine"

PYODIDE_FILES = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
GRAMMARS = {
    "javascript": "tree-sitter-javascript/tree-sitter-javascript.wasm",
    "typescript": "tree-sitter-typescript/tree-sitter-typescript.wasm",
    "tsx": "tree-sitter-typescript/tree-sitter-tsx.wasm",
    "c": "tree-sitter-c/tree-sitter-c.wasm",
    "cpp": "tree-sitter-cpp/tree-sitter-cpp.wasm",
    "java": "tree-sitter-java/tree-sitter-java.wasm",
    "go": "tree-sitter-go/tree-sitter-go.wasm",
}


def main() -> None:
    if PUBLIC.exists():
        shutil.rmtree(PUBLIC)
    shutil.copytree(WEB / "public", PUBLIC)
    (OUT / "pyodide").mkdir(parents=True)
    (OUT / "grammars").mkdir()
    for name in PYODIDE_FILES:
        shutil.copy2(MODULES / "pyodide" / name, OUT / "pyodide" / name)
    shutil.copy2(MODULES / "web-tree-sitter" / "tree-sitter.wasm", OUT / "tree-sitter.wasm")
    for grammar, path in GRAMMARS.items():
        shutil.copy2(MODULES / path, OUT / "grammars" / f"{grammar}.wasm")
    engine = REPO / "packages" / "engine" / "src"
    with zipfile.ZipFile(OUT / "engine.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted((engine / "codeslop_engine").rglob("*.py")):
            archive.write(file, file.relative_to(engine).as_posix())
        archive.write(WEB / "engine" / "codeslop_browser.py", "codeslop_browser.py")
    total = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
    print(f"browser engine ready in {OUT.relative_to(REPO)} ({total / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
