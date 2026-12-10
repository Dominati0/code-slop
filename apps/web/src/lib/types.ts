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
  overall: number;
  dimensions: DimensionScore[];
  formula: string;
  limitations: string[];
}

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
}

export interface Health {
  status: string;
  api_version: string;
  engine_version: string;
  supported_languages: string[];
}

export interface RuleInfo {
  rule_id: string;
  name: string;
  dimension: Dimension;
  description: string;
  rationale: string;
}

export interface Methodology {
  formula: string;
  weights: Record<Dimension, number>;
  severity_points: Record<Severity, number>;
  limitations: string[];
  complexity_assumptions: string[];
  rules: RuleInfo[];
}
