/**
 * Strict TypeScript API contracts mirroring the FastAPI backend schemas.
 * Source of truth: src/infrastructure/api/routes/*.py and src/infrastructure/api/main.py.
 */

export type JsonPrimitive = string | number | boolean | null
export type JsonValue = JsonPrimitive | JsonObject | JsonArray
export interface JsonObject {
  [key: string]: JsonValue | undefined
}
export type JsonArray = JsonValue[]

// ---------------------------------------------------------------------------
// Probes
// ---------------------------------------------------------------------------

export interface HealthResponse {
  status: string
}

export interface ReadinessResponse {
  status: string
  checks: {
    database: string
    [key: string]: string
  }
}

// ---------------------------------------------------------------------------
// Authentication & RBAC (FR-8)
// ---------------------------------------------------------------------------

export type UserRole = 'lead_instructor' | 'viewer'

export interface LoginRequest {
  email: string
  password: string
}

export interface UserResponse {
  id: string
  email: string
  full_name: string
  role: UserRole
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: UserResponse
}

// ---------------------------------------------------------------------------
// Ingestion
// ---------------------------------------------------------------------------

export interface IngestRequest {
  path?: string
  force?: boolean
}

export interface IngestDocumentResponse {
  source_path: string
  status: string
  document_id: string | null
  chunk_count: number
  ocr_avg_confidence: number | null
  content_hash: string | null
  error_message: string | null
}

export interface IngestResponse {
  indexed: number
  skipped: number
  needs_review: number
  failed: number
  results: IngestDocumentResponse[]
}

// ---------------------------------------------------------------------------
// RAG Grounded Q&A
// ---------------------------------------------------------------------------

export interface AskRequest {
  question: string
  top_k?: number
  course_code?: string | null
  doc_version?: string | null
  min_ocr_confidence?: number | null
  session_id?: string | null
}

export interface CitationResponse {
  chunk_id: string
  source_path: string
  section_title: string | null
  page_number: number | null
  quote_snippet: string
  ocr_confidence: number | null
}

export interface AskResponse {
  answer: string
  refused: boolean
  citations: CitationResponse[]
  retrieved_chunk_count: number
  top_score: number | null
  session_id: string | null
}

export interface AskStreamRequest {
  question: string
  top_k?: number
  course_code?: string | null
  doc_version?: string | null
  min_ocr_confidence?: number | null
  session_id?: string | null
}

// ---------------------------------------------------------------------------
// D3 Workflow, Runs, and Observability Traces
// ---------------------------------------------------------------------------

export type DifficultyLevel = 'foundational' | 'intermediate' | 'advanced'

export type AgentRunStatus =
  | 'pending'
  | 'running'
  | 'awaiting_approval'
  | 'completed'
  | 'failed'
  | 'cancelled'

export interface D3WorkflowRequest {
  target_role: string
  course_code: string
  level?: DifficultyLevel
  num_items?: number
  track?: string | null
  focus_topics?: string[]
  session_id?: string | null
}

export interface WorkflowStreamRequest {
  target_role: string
  course_code: string
  level?: DifficultyLevel
  num_items?: number
  track?: string | null
  focus_topics?: string[]
  session_id?: string | null
}

export interface D3WorkflowResponse {
  run_id: string
  status: AgentRunStatus | string
  session_id: string | null
  degraded: boolean
  approval_id: string | null
  response: string | null
  error_message: string | null
  gap_report: JsonObject | null
  module_outline: JsonObject | null
  assessment_draft: JsonObject | null
  validation_report: JsonObject | null
  step_traces: JsonObject[]
}

export interface UsageSummary {
  total_calls?: number
  total_prompt_tokens?: number
  total_completion_tokens?: number
  total_tokens?: number
  estimated_cost_usd?: number
  [key: string]: JsonValue | undefined
}

export interface RunDetailResponse {
  run_id?: string
  status?: AgentRunStatus | string
  correlation_id: string | null
  degraded?: boolean
  run: JsonObject
  request?: JsonObject | null
  gap_report?: JsonObject | null
  module_outline?: JsonObject | null
  assessment_draft?: JsonObject | null
  validation_report?: JsonObject | null
  step_traces?: JsonObject[]
  approval_request?: JsonObject | null
  token_cost_summary: UsageSummary
  llm_usage_logs: JsonObject[]
}

export interface TraceResponse {
  correlation_id: string
  summary: UsageSummary
  llm_usage_logs: JsonObject[]
}

export interface CancelRunResponse {
  run_id: string
  status: AgentRunStatus | string
  task_cancelled: boolean
}

// ---------------------------------------------------------------------------
// Approvals & Exports (Human-in-the-Loop Gate & T6)
// ---------------------------------------------------------------------------

export type ApprovalDecisionAction = 'approve' | 'reject' | 'edit_and_approve'

export interface ApprovalDecisionRequest {
  decision: ApprovalDecisionAction
  reviewer: string
  comment?: string | null
  edited_payload?: JsonObject | null
}

export interface ApprovalDecisionResponse {
  approval_id: string
  run_id: string
  status: string
  run_status: string
  export_unlocked: boolean
  reviewer: string | null
  decision_note: string | null
  diff_summary: string | null
  resolved_at: string | null
}

export type ExportFormat = 'docx' | 'pdf' | 'markdown'

export interface ExportPackageRequest {
  format: ExportFormat
}

export interface ExportDownloadResult {
  blob: Blob
  filename: string
  contentType: string
}

// ---------------------------------------------------------------------------
// Persistent Sessions (FR-7)
// ---------------------------------------------------------------------------

export interface SessionSummaryResponse {
  session_id: string
  user_id: string
  title: string
  created_at: string
  updated_at: string
}

export interface SessionMessageResponse {
  message_id: string
  role: string
  content: string
  run_id: string | null
  metadata: JsonObject
  created_at: string
}

export interface SessionDetailResponse extends SessionSummaryResponse {
  messages: SessionMessageResponse[]
}

// ---------------------------------------------------------------------------
// Streaming & Error Contracts
// ---------------------------------------------------------------------------

export interface SseEvent<TData = JsonObject> {
  event: string
  data: TData
}

export interface ApiErrorPayload {
  detail?: string | JsonArray | JsonObject
  message?: string
  [key: string]: JsonValue | undefined
}
