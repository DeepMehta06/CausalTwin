export interface VarSpec {
  name: string;
  unit: string;
  mean: number;
  scale: number;
  lo: number;
  hi: number;
  actuatable: boolean;
  description: string;
  cost_weight: number;
  is_failure?: boolean;
}
export interface SchemaInfo {
  variables: VarSpec[];
  actuatable: string[];
  regimes: string[];
  train_regimes: string[];
  held_out_regime: string;
  failure_variable: string;
  failure_threshold: number;
  horizon: number;
}
export interface Health {
  status: string;
  version: string;
  twin_ready: boolean;
  failure_threshold: number;
  horizon: number;
}
export interface Status {
  twin_ready: boolean;
  dataset: { name: string; n_obs: number; n_segments: number; regimes: string[]; columns: string[]; exceedance_rate: number } | null;
  dataset_id: string | null;
  scenario: { regime: string; seed: number; curated?: boolean; note?: string } | null;
  has_recommendation: boolean;
  discovery_edges: number;
  confidence_primary: string | null;
}
export interface Edge {
  source: string;
  target: string;
  lag: number;
  strength: number;
  pvalue: number;
  stability: number | null;
}
export interface ConfStatus {
  code: string;
  severity: "info" | "warning" | "critical";
  message: string;
}
export interface Confidence {
  primary: string;
  statuses: ConfStatus[];
  flagged_pairs: { a: string; b: string; lag: number; residual_corr: number; p: number }[];
  detection_power_estimate: number;
  n_obs: number;
  n_tests: number;
  notes: string[];
}
export interface GraphData {
  variables: VarSpec[];
  edges: Edge[];
  unoriented: Edge[];
  config: Record<string, unknown>;
  warnings: string[];
  n_obs: number;
  runtime_s: number;
  confidence: Confidence;
  ground_truth?: { decoy: string; edges: { source: string; target: string; lag: number; in_truth: boolean }[]; missing: [string, string, number][] };
  graph_metrics?: GraphMetrics;
}
export interface GraphMetrics {
  precision: number;
  recall: number;
  f1: number;
  shd: number;
  true_edges: number;
  found_edges: number;
  cross_variable: { precision: number; recall: number; f1: number };
  false_positives: [string, string, number][];
  false_negatives: [string, string, number][];
  decoy_variable: string;
  decoy_linked_to_failure: boolean;
  contemporaneous_found: number;
}
export interface Scenario {
  regime: string;
  seed: number;
  curated?: boolean;
  note?: string;
  baseline_fails_matched: boolean;
  regime_seen_in_training: boolean;
  values: Record<string, number>;
}
export interface RiskInfo {
  classifier_probability: number;
  scm_probability: number;
  category: string;
  horizon_steps: number;
  failure_threshold: number;
  drivers: { feature: string; value: number; shap_logodds: number }[];
  state: Record<string, number>;
}
export interface WhatIf {
  interventions: Record<string, number>;
  p_fail_baseline: number;
  p_fail_intervened: number;
  failure_index: {
    baseline_mean: number[];
    intervened_mean: number[];
    baseline_band: number[][];
    intervened_band: number[][];
  };
  downstream_change_at_horizon: Record<string, { baseline: number; intervened: number; change: number }>;
  kind: string;
  interval?: Interval;
}
export interface Interval {
  n_bootstrap: number;
  risk_after_p05: number;
  risk_after_p50: number;
  risk_after_p95: number;
  risk_before_p05: number;
  risk_before_p95: number;
  method: string;
}
export interface Change {
  variable: string;
  from: number;
  to: number;
  delta: number;
  unit: string;
  fraction_of_range: number;
  cost: number;
}
export interface Recommendation {
  feasible: boolean;
  needed: boolean;
  target_risk: number;
  risk_before: number;
  risk_after: number;
  changes: Change[];
  cost: number;
  evaluated: number;
  runtime_s: number;
  message: string;
  explanation: string;
  alternatives: { variables: string[]; cost: number; risk_screen: number; values: Record<string, number> }[];
  interval?: Interval;
  confidence: Confidence;
  reliable: boolean;
}
export interface MethodResult {
  intervention: Record<string, number>;
  failed_matched: boolean;
  failure_avoided_matched: boolean;
  failure_rate: number;
  risk_reduction: number;
  peak_failure_index: number;
  rationale?: string;
  variable?: string;
}
export interface Comparison {
  state: { regime: string; seed: number };
  horizon: number;
  n_replicates: number;
  baseline: { failed_matched: boolean; failure_rate: number; peak_failure_index: number };
  methods: Record<string, MethodResult>;
  trace?: { failure_index: Record<string, number[]> };
  recommendation: Recommendation;
  budget: number;
  scenario: Record<string, unknown>;
}
export interface MethodAgg {
  success_rate: number | null;
  success_ci95: number[];
  mean_failure_rate_replicates: number | null;
  mean_risk_reduction: number | null;
  mean_cost: number | null;
}
export interface EvalBlock {
  n: number;
  causaltwin: MethodAgg;
  correlation: MethodAgg;
  shap: MethodAgg;
  random: MethodAgg;
  oracle: MethodAgg;
  paired_vs_causaltwin: Record<string, { ct_only_success: number; other_only_success: number; p_value: number }>;
  causaltwin_infeasible: number;
  causaltwin_no_intervention_needed: number;
}
export interface Reliability {
  bin_lo: number;
  bin_hi: number;
  n: number;
  mean_pred: number;
  observed: number;
}
export interface ScoreSet {
  n: number;
  base_rate: number;
  brier: number;
  ece: number;
  log_loss: number;
  auroc: number | null;
  reliability?: Reliability[];
}
export interface EvaluationResult {
  config: { n_episodes: number; target_risk: number; verify_replicates: number; seed: number; train_steps_per_regime: number };
  episode_sampling: { regime: string; tries: number; accepted: number; acceptance: number }[];
  graph: GraphMetrics;
  risk_model: { test_chronological: ScoreSet; train: ScoreSet; reliability_test: Reliability[]; features: string[] };
  calibration: { n_states: number; note: string; classifier: Record<string, ScoreSet>; scm: Record<string, ScoreSet> };
  confidence: Confidence;
  results: { overall: EvalBlock; by_regime: Record<string, EvalBlock>; seen_regimes: EvalBlock; held_out_regime: EvalBlock };
  runtime: { total_s: number; discovery_s: number; causaltwin_mean_s: number; oracle_mean_s: number };
  meta?: { created: number; source: string; params: Record<string, unknown>; seeded_from_file?: boolean };
}
export interface ExperimentRecord {
  id: string;
  kind: string;
  created: number;
  label: string;
  result: EvaluationResult;
}
export const METHOD_LABEL: Record<string, string> = {
  causaltwin: "CausalTwin",
  correlation: "Correlation",
  shap: "SHAP",
  random: "Random",
  oracle: "Oracle",
};
export const METHODS = ["causaltwin", "correlation", "shap", "random", "oracle"] as const;
export const pct = (v: number | null | undefined, d = 0) => (v == null ? "n/a" : `${(v * 100).toFixed(d)}%`);
