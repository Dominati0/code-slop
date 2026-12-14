// Mirrors the engine's report JSON (AnalysisReport.to_dict()). See packages/engine/src/codeslop_engine/models.py.

export type Severity = "info" | "low" | "medium" | "high";
export type Dimension =
  | "efficiency"
  | "complexity"
  | "redundancy"
  | "readability"
  | "maintainability"
  | "simplicity"
  | "reliability";
export type ValueKind = "measured" | "estimated" | "unknown";

export interface Location {
  line: number;
  column: number;
  end_line: number | null;
  end_column: number | null;
}

export interface Finding {
  rule_id: string;
  name: string;
  severity: Severity;
  dimension: Dimension;
  message: string;
  location: Location;
  evidence: string;
  confidence: number;
  suggestion: string;
  symbol: string | null;
}

export interface ComplexityEstimate {
  kind: ValueKind;
  notation: string | null;
  reasons: string[];
}

export interface FunctionMetrics {
  name: string;
  qualified_name: string;
  location: Location;
  lines: number;
  cyclomatic_complexity: number;
  max_nesting_depth: number;
  parameters: number;
  maintainability_index: number;
  time_complexity: ComplexityEstimate;
  space_complexity: ComplexityEstimate;
}

export interface FileMetrics {
  total_lines: number;
  code_lines: number;
  comment_lines: number;
  blank_lines: number;
  function_count: number;
  class_count: number;
  max_nesting_depth: number;
  average_cyclomatic_complexity: number;
  max_cyclomatic_complexity: number;
  halstead_volume: number;
  maintainability_index: number;
  average_function_maintainability: number | null;
  functions: FunctionMetrics[];
}

export interface Deduction {
  dimension: Dimension;
  points: number;
  reason: string;
  source: string;
  line: number | null;
}

export interface DimensionScore {
  dimension: Dimension;
  score: number;
  weight: number;
  deductions: Deduction[];
}

export interface QualityScore {
  /** The lower of `dimension_average` and `100 − issue_density`. */
  overall: number;
  dimensions: DimensionScore[];
  formula: string;
  limitations: string[];
  dimension_average: number;
  /** Finding points (severity × confidence) per 100 code lines, every dimension counted. */
  issue_density: number;
}

export type Language = "python" | "javascript" | "typescript" | "c" | "cpp" | "java" | "go";

export interface SyntaxErrorInfo {
  message: string;
  line: number | null;
  column: number | null;
  text: string | null;
}

export interface AnalysisReport {
  schema_version: string;
  engine_version: string;
  language: string;
  filename: string | null;
  parsed: boolean;
  syntax_error: SyntaxErrorInfo | null;
  findings: Finding[];
  metrics: FileMetrics | null;
  score: QualityScore | null;
  /** Good practices the engine verified (C and C++ so far). Never part of the score. */
  strengths?: Strength[];
  /** Stylistic signals often seen in generated code. A heuristic: never authorship, never part of the score. */
  ai_style?: StyleAssessment | null;
}

export interface StyleSignal {
  signal_id: string;
  name: string;
  message: string;
  lines: number[];
}

export interface StyleAssessment {
  assessment: "insufficient_evidence" | "few_signals" | "some_signals" | "many_signals";
  signals: StyleSignal[];
  disclaimer: string;
}

export interface Strength {
  check_id: string;
  name: string;
  message: string;
  location: Location;
  evidence: string;
  symbol: string | null;
}

export interface AIStatus {
  enabled: boolean;
  provider: string | null;
  model: string | null;
  destination: string | null; // where code goes when an AI feature is used
}

export interface BenchmarkStatus {
  enabled: boolean;
  network_isolated: boolean | null;
  input_kinds: string[];
  max_n: number;
}

export interface Health {
  status: string;
  api_version: string;
  engine_version: string;
  supported_languages: string[];
  ai: AIStatus;
  benchmarks: BenchmarkStatus;
}

export interface RuleInfo {
  rule_id: string;
  name: string;
  dimension: Dimension;
  description: string;
  rationale: string;
  languages: string[]; // languages this server checks the rule for
}

export interface Methodology {
  formula: string;
  weights: Record<Dimension, number>;
  severity_points: Record<Severity, number>;
  limitations: string[];
  complexity_assumptions: string[];
  rules: RuleInfo[];
}

// Mirrors codeslop_engine.compare.Comparison.to_dict().
export type ValidationStatus = "invalid_syntax" | "interface_changed" | "static_checks_passed";

export interface Validation {
  status: ValidationStatus;
  parses: boolean;
  interface_preserved: boolean;
  interface_changes: string[];
  behavior_verified: false;
  notes: string[];
}

export interface DiffLine {
  kind: "equal" | "removed" | "added";
  text: string;
  original_line: number | null;
  proposed_line: number | null;
}

export interface FunctionDelta {
  qualified_name: string;
  cyclomatic_before: number | null;
  cyclomatic_after: number | null;
  time_before: string | null;
  time_after: string | null;
  space_before: string | null;
  space_after: string | null;
}

export interface Comparison {
  original: AnalysisReport;
  proposed: AnalysisReport;
  validation: Validation;
  diff: DiffLine[];
  lines_added: number;
  lines_removed: number;
  score_delta: number | null;
  dimension_deltas: Partial<Record<Dimension, number>>;
  findings_resolved: Record<string, number>;
  findings_introduced: Record<string, number>;
  functions: FunctionDelta[];
}

// Mirrors codeslop_ai.service.explain() / optimize().
export interface AIExplanation {
  provider: string;
  model: string;
  generated_by_ai: true;
  summary: string;
  summary_unverified_claims: string[];
  findings: {
    finding_id: number;
    rule_id: string;
    line: number;
    explanation: string;
    improved_snippet: string | null;
    snippet_parses: boolean | null;
    unverified_claims: string[];
  }[];
  overengineering: { line: number; observation: string; simpler_alternative: string; unverified_claims: string[] }[];
  tradeoffs: { function: string; discussion: string; unverified_claims: string[] }[];
  ai_style: {
    assessment: "insufficient_evidence" | "few_signals" | "some_signals" | "many_signals";
    signals: { line: number; signal: string }[];
    reasoning: string;
    disclaimer: string;
  };
  dropped_items: number;
}

export interface AIOptimization {
  provider: string;
  model: string;
  generated_by_ai: true;
  proposed_code: string;
  summary: string;
  changes: { description: string; finding_ids: number[] }[];
  expected_effects: string;
  unverified_claims: string[];
  comparison: Comparison;
}

// Mirrors codeslop_bench.runner.BenchmarkComparison.to_dict().
export interface BenchSizeResult {
  n: number;
  median_ns: number;
  min_ns: number;
  max_ns: number;
  samples: number;
  loops: number;
  peak_memory_bytes: number;
  output_digest: string;
  output: { type: string; length: number | null };
}

export interface BenchRun {
  ok: boolean;
  results: BenchSizeResult[];
  growth: { exponent: number | null; sizes_used: number[]; note: string } | null;
  error: { stage: string; error: string; message: string; line: number | null; n: number | null } | null;
}

export interface BenchmarkComparison {
  spec: { function: string; input_kind: string; sizes: number[]; seed: number; budget_seconds_per_size: number };
  original: BenchRun;
  proposed: BenchRun;
  sizes: { n: number; outputs_match: boolean; speedup: number | null; memory_ratio: number | null }[];
  all_outputs_match: boolean | null;
  network_isolated: boolean;
  limits: { memory_bytes: number; cpu_seconds: number; wall_seconds: number; output_bytes: number };
  notes: string[];
}

// Mirrors codeslop_engine.fixes.fix_payload().
export interface FixEditInfo {
  start: { line: number; column: number };
  end: { line: number; column: number };
  text: string;
}

export interface AppliedFix {
  rule_id: string;
  line: number;
  title: string;
  note: string | null;
  /** After re-analysis: true when the finding is gone. Never assumed. */
  resolved: boolean | null;
  support: boolean;
  edits: FixEditInfo[];
}

export interface FixPlan {
  language: string;
  fixable_rules: string[];
  applied: AppliedFix[];
  rejected: string | null;
  score_before: number | null;
  score_after: number | null;
  fixed: string;
  changed: boolean;
  skipped: number;
  comparison: Comparison | null;
}

// Mirrors codeslop_engine.lessons.lessons_payload().
export type LessonLanguage = "en" | "id";

export interface Lesson {
  rule_id: string;
  language: LessonLanguage;
  concept: string;
  task: string;
  exercise_language: string;
  exercise: string;
  answer: string;
}
