export interface Extraction {
  intent: string;
  service: string | null;
  budget_eur: number | null;
  budget_raw: string | null;
  deadline: string | null;
  deadline_raw: string | null;
  urgency: string;
  contact_name: string | null;
  company: string | null;
  email: string | null;
  phone: string | null;
  register: string;
  missing_info: string[];
  injection_detected: boolean;
  confidence: Record<string, number>;
  snippets: Record<string, string>;
}

export interface Enquiry {
  id: number;
  source_text: string;
  status: string;
  intent: string;
  register: string;
  extraction: Extraction;
  draft_text: string;
  guardrail_violations: string[];
  injection_detected: boolean;
  lead_id: number | null;
  created_at: string;
}

export interface Lead {
  id: number;
  contact_id: number;
  enquiry_id: number | null;
  title: string;
  service: string | null;
  budget_eur: number | null;
  deadline: string | null;
  status: string;
  contact_name: string | null;
  company: string | null;
  email: string | null;
}

export interface AuditEntry {
  id: number;
  entity: string;
  entity_id: number | null;
  action: string;
  actor: string;
  detail: Record<string, unknown>;
  created_at: string;
}

export interface Sample {
  id: string;
  received_at: string;
  text: string;
  synthetic: boolean;
}

export interface McpTool {
  name: string;
  description: string;
  inputSchema: Record<string, unknown>;
}
