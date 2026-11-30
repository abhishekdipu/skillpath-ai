// UI-facing aliases over the GENERATED API types (src/lib/api-types.ts, from the backend's OpenAPI schema).
// Never hand-edit shapes here - change the backend contract (backend/src/skillpath/domain/models.py) and run
// `make types` at the repo root.
import type { components } from "./api-types";

type S = components["schemas"];

export type Plan = S["Plan"];
export type PlanItem = S["PlanItem"];
export type Evaluation = S["Evaluation"];
export type CalendarWindow = S["CalendarWindow"];
export type Diff = S["Diff"];
export type DiffRow = S["DiffRow"];
export type Employee = S["EmployeeSummary"];
export type Issue = S["Issue"];
export type Quality = S["QualityReport"];
export type Manifest = S["Manifest"];
export type Stage = S["StageResult"];
export type Insights = S["Insights"];
export type Extraction = S["Extraction"];
export type Meta = S["Meta"];
export type SearchHit = S["SearchHit"];
export type ScheduleEvent = S["ScheduleEvent"];
export type ApprovalRequest = S["ApprovalRequest"];
export type ApprovalResult = S["ApprovalResult"];
export type EvaluationResult = S["EvaluationResult"];
export type EvaluationRequest = S["EvaluationRequest"];
export type SkillLift = S["SkillLift"];
export type Track = Plan["track"];
