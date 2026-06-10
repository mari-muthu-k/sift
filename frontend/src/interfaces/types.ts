export interface Alert {
  id: string;
  customer_id: string;
  amount: number;
  counterparty: string;
  counterparty_country: string;
  typology: string;
  raised_at: string;
  customer_baseline_avg: number;
  status: string;
}

export interface McpQuery {
  query_type: string;
  query: string;
  result: string;
  influenced_decision: boolean;
}

export interface Decision {
  alert_id: string;
  outcome: string;
  confidence: number;
  reasoning: string[];
  mcp_queries: McpQuery[];
  decided_at: string;
}

export interface Disposition {
  alert_id: string;
  analyst_outcome: string;
  noted_at: string;
  rationale?: string;
}

export interface AlertDetail extends Alert {
  decision?: Decision;
  disposition?: Disposition;
}

export interface DriftSignal {
  typology: string;
  metric: string;
  baseline: number;
  current: number;
  detected_at: string;
}

export interface FixProposal {
  id: string;
  diagnosis: string;
  change: string;
  replay_accuracy_before: number;
  replay_accuracy_after: number;
  replay_regressions: number;
  status: string;
  proposed_at: string;
}

export interface TypologySummary {
  typology: string;
  approved_lesson_count: number;
  open_proposal: boolean;
  feedback_count: number;
  accuracy_baseline: number | null;
  accuracy_applied: number | null;
  lift: number | null;
}

export interface LessonProposal {
  proposal_id: string;
  lesson: string;
  supporting_alert_ids: string[];
  proposed_ts: string;
}

export interface LessonEntry {
  version: number;
  lesson: string;
  applied_ts: string;
  supporting_alert_ids: string[];
}
