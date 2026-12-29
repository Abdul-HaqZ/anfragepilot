import type { AuditEntry, Enquiry, Lead, McpTool, Sample } from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  listEnquiries: () =>
    request<{ enquiries: Enquiry[] }>("/api/enquiries").then((r) => r.enquiries),
  createEnquiry: (text: string, pseudonymise: boolean) =>
    request<Enquiry>("/api/enquiries", {
      method: "POST",
      body: JSON.stringify({ text, pseudonymise }),
    }),
  updateEnquiry: (id: number, changes: Record<string, unknown>) =>
    request<Enquiry>(`/api/enquiries/${id}`, {
      method: "PATCH",
      body: JSON.stringify(changes),
    }),
  approveEnquiry: (id: number) =>
    request<Enquiry>(`/api/enquiries/${id}/approve`, { method: "POST" }),
  rejectEnquiry: (id: number) =>
    request<Enquiry>(`/api/enquiries/${id}/reject`, { method: "POST" }),
  listLeads: () => request<{ leads: Lead[] }>("/api/leads").then((r) => r.leads),
  updateLeadStatus: (id: number, status: string) =>
    request<Lead>(`/api/leads/${id}/status`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),
  audit: () =>
    request<{ audit: AuditEntry[] }>("/api/audit?limit=50").then((r) => r.audit),
  samples: () =>
    request<{ samples: Sample[]; note: string }>("/api/samples"),
  mcpTools: () => request<{ tools: McpTool[] }>("/api/mcp/tools").then((r) => r.tools),
};
