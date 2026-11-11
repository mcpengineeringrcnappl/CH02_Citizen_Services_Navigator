export interface Failure { category: string; message: string; retryable: boolean; correlation_id?: string }
export class ApiError extends Error {
  detail: Failure
  status: number
  constructor(detail: Failure, status: number) { super(detail.message); this.detail = detail; this.status = status }
}
export function errorDetail(error: unknown): Failure {
  return error instanceof ApiError ? error.detail : { category: 'client_error', message: error instanceof Error ? error.message : 'Unexpected client error.', retryable: false }
}
async function read<T>(url: string, options: RequestInit = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, { ...options, credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'civic', ...options.headers } })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError({ category: 'network_error', message: 'Cannot reach Civic Compass. Check the Docker Compose services and inspect history before retrying a write.', retryable: true }, 0)
  }
  const body = await response.json()
  if (!response.ok) throw new ApiError(body.error ?? { category: 'http_error', message: `HTTP ${response.status}; inspect backend logs.`, retryable: response.status >= 500 }, response.status)
  return body as T
}
export const api = <T,>(path: string, options?: RequestInit) => read<T>(`/api/v1${path}`, options)
export const specification = <T,>() => read<T>('/openapi.json')
export const post = <T,>(path: string, body: unknown, headers?: Record<string, string>) => api<T>(path, { method: 'POST', body: JSON.stringify(body), headers })
export interface User { id: string; name: string; role: 'citizen' | 'caseworker' | 'admin'; workspaces: string[] }
export interface Workspace { id: string; name: string; description: string }
export interface Service { id: string; agency: string; title: string; description: string; documents: string[]; fee: number; processing_days: number }
export interface Case { ref: string; workspace_id: string; agency: string; owner: string; status: string; next_action: string }
export interface Capability { id: string; name: string; provider: string; kind: string; description: string; enabled: boolean; side_effect: boolean; input_schema: Record<string, unknown>; uri: string | null; owner: string; protocol_version: string }
export interface Guidance {
  service: Service; eligibility: { eligible: boolean; reasons: string[]; disclaimer: string; rule_version: string };
  application: Case | null; appointments: { id: string; starts_at: string; location: string }[];
  referral: { office: string; channel: string; next_steps: string[] };
  sources: { provider: string; label: string; uri: string; updated_at: string; synthetic: boolean }[];
  summary: string; workflow_steps: string[]; limitations: string; protocol_version: string; template_version: string;
}
export interface ConsultationRecord {
  id: string; status: string; result: Guidance | null; error: Failure | null; correlation_id: string;
  invocations: { provider: string; method: string; duration_ms: number; outcome: string; protocol: string }[];
}
export interface Approval { id: string; snapshot: Record<string, unknown>; explanation: string; expires_at: string }
export interface History {
  requests: { id: string; status: string; created_at: string }[];
  drafts: { id: string; approval_id: string; created_at: string }[];
  audit: { action: string; resource: string; outcome: string; created_at: string; correlation_id: string }[];
}
