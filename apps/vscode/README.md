# Code Slop for VS Code

Shows Code Slop's report inside the editor, the way `codeslop analyze --show-code` prints it:

- **▶** in the gutter on every line where a finding starts (red high, amber medium, blue low), with the message and
  the fix as a squiggle and in the Problems panel;
- **✓** on good practices (GPxxx, e.g. a `scanf` width that fits its buffer) and on functions with no findings;
- **Quick fixes** (the light bulb, or Ctrl+. / Cmd+.) for everything `codeslop analyze --fix` can repair safely,
  and *Code Slop: Apply every safe fix* for the whole file;
- the score, the number of findings and of fixable ones in the status bar;
- optional learning mode: each finding's hover explains the idea behind the rule, in English or Bahasa Indonesia.

The extension runs the `codeslop` command-line tool, so install that first (see the repository README). Files
are analysed when opened and saved; nothing leaves your machine.

## Install

```bash
cd apps/vscode
npm install
npm run package          # builds codeslop-0.1.0.vsix
code --install-extension codeslop-0.1.0.vsix
```

## Settings

| Setting | Default | |
|---|---|---|
| `codeslop.command` | `codeslop` | The executable. With a checkout and uv: `uv`, plus `codeslop.commandArgs`. |
| `codeslop.commandArgs` | `[]` | Put before `analyze`, e.g. `["run", "--project", "/path/to/code-slop", "codeslop"]`. |
| `codeslop.runOnSave` | `true` | Analyse on open and save. *Code Slop: Analyze this file* runs it by hand. |
| `codeslop.showGood` | `true` | Show ✓ marks. |
| `codeslop.learn` | `off` | `en` or `id`: add the rule's concept to each finding. |

Quick fixes apply to the saved file: save first if you have edited since the last analysis.

## Development

`npm test` compiles and runs the unit tests of the report-to-marks translation (`src/model.ts`). Press F5 in VS
Code with this folder open to try the extension in a development window.
