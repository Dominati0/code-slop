# Code Slop for VS Code

Code Slop finds the lines in your code that need fixing and shows you what you did right. This extension puts
its report inside the editor, the way `codeslop analyze --show-code` prints it in the terminal:

- **▶** in the gutter on every line where a finding starts (red high, amber medium, blue low), with the message and
  the fix as a squiggle and in the Problems panel;
- **✓** on good practices (GPxxx, e.g. a `scanf` width that fits its buffer) and on functions with no findings;
- **Quick fixes** (the light bulb, or Ctrl+. / Cmd+.) for everything `codeslop analyze --fix` can repair safely,
  and *Code Slop: Apply every safe fix* for the whole file;
- the score, the number of findings and of fixable ones in the status bar;
- optional learning mode: each finding's hover explains the idea behind the rule, in English or Bahasa Indonesia.

It works on Python, C, C++, Java, Go, JavaScript and TypeScript files. Files are analysed when opened and saved, on your
own computer: nothing leaves your machine.

## Install the codeslop tool

The extension runs the `codeslop` command-line tool, version 0.3.0 or newer, so install that first. You need
[Python](https://www.python.org/downloads/) 3.11 or newer. Then, in a terminal:

```bash
pip install --find-links https://github.com/Dominati0/code-slop/releases/expanded_assets/v0.3.0 codeslop
codeslop --version
```

On Windows, use `py -m pip` in place of `pip`. To get a newer version later, replace `v0.3.0` with the newest
tag on the [releases page](https://github.com/Dominati0/code-slop/releases) and add `--upgrade`.

If VS Code says it cannot find `codeslop`, the terminal where you installed it may know a folder VS Code does
not. Run `where codeslop` (Windows) or `which codeslop` (macOS, Linux) and put the full path it prints in the
`codeslop.command` setting.

## Install the extension

Search for **Code Slop** in the Extensions view (Ctrl+Shift+X / Cmd+Shift+X), or run:

```bash
code --install-extension dominati0.codeslop
```

It is also on [Open VSX](https://open-vsx.org/extension/dominati0/codeslop) for VSCodium and other editors that
use it.

## Settings

| Setting | Default | |
|---|---|---|
| `codeslop.command` | `codeslop` | The executable. With a checkout and uv: `uv`, plus `codeslop.commandArgs`. |
| `codeslop.commandArgs` | `[]` | Put before `analyze`, e.g. `["run", "--project", "/path/to/code-slop", "codeslop"]`. |
| `codeslop.runOnSave` | `true` | Analyse on open and save. *Code Slop: Analyze this file* runs it by hand. |
| `codeslop.showGood` | `true` | Show ✓ marks. |
| `codeslop.learn` | `off` | `en` or `id`: add the rule's concept to each finding. |

Quick fixes apply to the saved file: save first if you have edited since the last analysis.

The rules are described in [docs/rules.md](https://github.com/Dominati0/code-slop/blob/main/docs/rules.md).
Problems and ideas go to the [issue tracker](https://github.com/Dominati0/code-slop/issues).

## Development

`npm test` compiles and runs the unit tests of the report-to-marks translation (`src/model.ts`). Press F5 in VS
Code with this folder open to try the extension in a development window. `npm run package` builds
`codeslop-<version>.vsix`, which `code --install-extension codeslop-<version>.vsix` installs. Each
[release](https://github.com/Dominati0/code-slop/releases) also has the `.vsix` attached.

Releases are published by the *Publish VS Code extension* workflow; see
[docs/vscode-publish.md](https://github.com/Dominati0/code-slop/blob/main/docs/vscode-publish.md).
