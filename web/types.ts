export type Observation = {
  row_id?: string;
  station_id?: string;
  time: string;
  temp_c: number | null;
  neighbor_temp_v2: number | null;
  neighbor_residual?: number | null;
  run_hours?: number;
  model_probability?: number;
  rule_evidence?: unknown;
};
export type Assessment = {
  conclusion: string;
  priority: string;
  summary: string;
  claims: { statement: string; evidence_ids: string[] }[];
  counter_evidence: string[];
  uncertainty: string;
  next_checks: string[];
  document_impacts?: { document_id: string; scope: string; effect: string; finding: string; reasoning: string; next_check: string; if_supported: string; if_not_supported: string; evidence_ids: string[] }[];
};
export type Evidence = {
  tool: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
};
export type Report = {
  result: Assessment;
  evidence: Record<string, Evidence>;
  created_at_utc: string;
  model: string;
  seconds: number;
  usage_tokens: number;
  live_model: boolean;
  validation?: {
    checked_measurements: unknown[];
    warnings: string[];
    scope: string;
  };
  assessment_version?: string;
};
export type Receipt = {
  event_id: string;
  data_sha256: string;
  decision: string;
  note: string;
  reviewer: string;
  sha256: string;
  revision: number;
  created_at_utc: string;
  ai_conclusion: string | null;
  agrees_with_ai: boolean | null;
  evidence_ids?: string[];
  followup_status?: string;
  followup_owner?: string;
  followup_due?: string;
  closure_note?: string;
  disagreement_reason?: string;
  scope_row_ids?: string[];
  scope: { start: string; end: string; rows: number; station_id: string };
};
export type Event = {
  id: string;
  station: string;
  representative?:string;
  station_id: string;
  start: string;
  end: string;
  count: number;
  title: string;
  hard: boolean;
  category: string;
  status: string;
  ai: Assessment | null;
  review: Receipt | null;
  duration_hours: number;
};
export type Detail = {
  decisions?:{time:string;conclusion:string;priority:string;documents:number;digest:string}[];
  pending_documents?: number;
  confirmed_documents?: number;
  fusion?: { summary: {selected: string; threshold: number}; rows: {time: string; model_probability: number; fusion_score: number; fusion_candidate: boolean}[] } | null;
  documents_digest?: string;
  documents_changed?: boolean;
  event: Event;
  history: Observation[];
  observations: Observation[];
  metrics: Record<string, number | string | null>;
  report: Report | null;
  report_sha256: string | null;
  reviews: Receipt[];
  diagnostics: {
    computed_metrics: Record<string, number | null>;
    limitations: string[];
    neighbor_observations: Observation[];
    sampled: boolean;
    algorithms: Record<
      string,
      { max_score: number; flagged_observations: number }
    >;
  };
};
export type Dataset = {
  events: Event[];
  rows: number;
  pending_rows: number;
  digest: string;
  label: string;
  start: string;
  end: string;
  stations: { id: string; name: string }[];
  fusion_scan?: { selected: string; candidate_rows: number; note: string };
  trend_scan?: { added_rows: number; candidate_rows: number; note: string };
};
export type Status = {
  example_vision?: boolean;
  state: string;
  error?: string;
  digest?: string;
  ai_configured: boolean;
  remembered: boolean;
  ai_model: string;
};
export type Job = {
  id: string;
  event_id: string;
  state: string;
  error?: string;
  trace: Evidence[];
  stage?: string;
  round?: number;
  cancel_requested?: boolean;
  received_chars?: number;
};
