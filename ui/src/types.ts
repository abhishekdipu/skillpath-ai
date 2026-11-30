export type Track = "onboarding" | "promotion" | "poc_shift";

export interface Reviewer { role: string; id: string | null; mode?: string }
export interface Criterion { name: string; weight: number }
export interface Evaluation {
  evaluation_type: string; task: string; rubric_id: string; rubric_version: string;
  criteria: Criterion[]; pass_threshold: number; reviewers: Reviewer[];
  sign_off_required: boolean; checkpoint_date: string; on_fail: string; status: string;
}
export interface PlanItem {
  seq: number; module_id: string; title: string; hours: number; skills: Record<string, number>;
  prerequisites: string[]; priority: "core" | "supplementary"; reason: string;
  start_date: string; end_date: string; evaluation: Evaluation;
}
export interface CalendarWindow { type: string; start: string; end: string; hours_per_week: number | null; source?: string; event_id?: string }
export interface Plan {
  plan_id: string; version: number; parent_version: number | null; employee_key: string; record_id: string;
  track: Track; track_label: string; target: string; created_at: string; trigger: string; status: string;
  approval_required_from: string; plan_start: string; deadline?: string; is_active?: boolean;
  approval?: { by_role: string; by: string; decision: string; comment: string };
  capacity: { baseline_hours_per_week: number; calendar: CalendarWindow[]; fallback_used: boolean };
  gap_summary: { jd_match_score: number; skill_gaps: Record<string, number>; unsaid_skills: string[];
                 requirement_source: Record<string, string>; uncovered_skills: string[] };
  items: PlanItem[];
  references: { doc_id: string; score: number; metadata: Record<string, string> }[];
  versions: { rules: string; features: string; catalogue: string; rubrics: Record<string, string> };
  summary: { modules: number; total_hours: number; first_start: string; final_checkpoint: string };
  timeline_status: { status: "ON_TRACK" | "AT_RISK"; deadline?: string;
    options_for_human?: { weekly_hours_needed_to_meet_deadline: number | null; deferrable_supplementary_modules: string[]; note: string } };
}
export interface Employee {
  employee_id: string; employee_key: string; track: Track; target: string;
  active_version: number | null; status: string | null; timeline_status: string | null; final_checkpoint: string | null;
}
export interface Issue { check: string; severity: "CRITICAL" | "WARN" | "FIXED"; detail: string; fallback?: string }
export interface Quality {
  passed: { record_id: string; employee_key: string; track: Track; status: string; issues: Issue[]; lineage: { ingest_id: string; source_sha256: string } }[];
  quarantined: { record_id: string; status: string; routed_to: string; issues: Issue[]; record_masked: Record<string, unknown>; lineage: { ingest_id: string; source_sha256: string } }[];
}
export interface Stage { stage: string; status: string; duration_ms: number; result?: unknown; error?: string }
export interface Manifest {
  run_id: string; status: string; started_at: string; finished_at: string; git_commit: string | null;
  versions: Record<string, string>; inputs_sha256: Record<string, string>; stages: Stage[];
  drift?: { snapshot: Record<string, unknown>; triggers: { type: string; detail: unknown; action: string }[] };
}
export interface DiffRow { module_id: string; title: string; start: [string, string]; end: [string, string]; checkpoint: [string, string]; shift_days: number; changed: boolean }
export interface Diff {
  plan_id: string; from_version: number; to_version: number; trigger: string; module_order_unchanged: boolean;
  final_checkpoint: [string, string]; plan_slip_days: number; timeline_status: [string, string];
  modules: DiffRow[]; latency_ms?: number; event?: Record<string, unknown>;
}
export interface Extraction { skill: string; level: number; formal_level?: number; provenance: { source: string; record_id: string; line: number }[]; evidence: string[] }
export interface Insights {
  employee_key: string; track: Track; feature_version: string; skew_mismatches: string[];
  unstructured: { confirmed: Extraction[]; unsaid: Extraction[] };
  quality_flags: Issue[]; features: Record<string, unknown>;
  guard_report: { as_of: string; dropped_future_evidence: number; dropped_future_appraisals: number; blocked_fields: string[] };
}
