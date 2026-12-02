export interface Summary {
  oee: number;
  availability: number;
  performance: number;
  quality: number;
  good: number;
  scrap: number;
  planned_s: number;
  run_s: number;
  ideal_s: number;
  breakdowns: number;
  repair_s: number;
  mtbf_s: number | null;
  mttr_s: number | null;
}
export interface Line {
  id: string;
  name: string;
  target_oee: number;
  day: string | null;
  summary: Summary;
  state: string;
  last_seen: string | null;
}
export interface Shift extends Summary {
  day: string;
  shift: string;
  line: string;
}
export interface OeeResult {
  line: string;
  summary: Summary;
  trend: Shift[];
}
export interface Loss {
  reason: string;
  value: number;
}
export interface Die {
  die_id: string;
  part_no: string;
  line: string;
  stroke_limit: number;
  total_strokes: number;
  since_maintenance: number;
  remaining_pct: number;
  forecast_at: string | null;
  wear_alert: number;
  last_seen: string;
}
export interface Order {
  id: number;
  die_id: string;
  reason: string;
  status: string;
  created_at: string;
  updated_at: string;
}
export interface DQ {
  line: string;
  day: string;
  accepted: number;
  rejected: number;
  rules: Record<string, number>;
}
export interface DieHistory {
  samples: {
    timestamp: string;
    tonnage_kN: number;
    vibration_mm_s: number;
    stroke_counter: number;
  }[];
  alerts: { timestamp: string; score: number }[];
}
export interface AssistantAnswer {
  answer: string;
  tools: { name: string; result: unknown }[];
  provider: string;
}
