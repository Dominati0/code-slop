// Languages for which the engine has automatic fixes (codeslop_engine.fixes.FIXABLE_RULES).
// The rules themselves come back with each fix plan; this only decides whether to offer the Fix command.
import type { Language } from "./types";

export const FIXABLE_LANGUAGES: Language[] = ["python", "c", "cpp"];
