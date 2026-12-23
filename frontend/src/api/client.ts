/**
 * Typed HTTP + SSE client for the edu-copilot FastAPI backend.
 * Zero `any` usage; supports configurable baseUrl, Bearer token injection,
 * correlation ID propagation on errors, SSE streaming with AbortSignal,
 * and binary DOCX/PDF/Markdown export downloads.
 */

import type {
  ApiErrorPayload,
  ApprovalDecisionRequest,
  ApprovalDecisionResponse,
  AskRequest,
  AskResponse,
  AskStreamRequest,
  CancelRunResponse,
  D3WorkflowRequest,
  D3WorkflowResponse,
  ExportDownloadResult,
  ExportPackageRequest,
  HealthResponse,
  IngestRequest,
  IngestResponse,
  JsonObject,
  LoginRequest,
  LoginResponse,
  ReadinessResponse,
  RunDetailResponse,
  SessionDetailResponse,
  SessionSummaryResponse,
  SseEvent,
  TraceResponse,
  UserResponse,
  WorkflowStreamRequest,
} from '../types/api'

export class ApiError extends Error {
  readonly status: number
  readonly detail: string
  readonly correlationId: string | null
  readonly payload: ApiErrorPayload | null

  constructor(options: {
    status: number
    detail: string
    correlationId: string | null
    payload?: ApiErrorPayload | null
  }) {
    super(options.detail)
    this.name = 'ApiError'
    this.status = options.status
    this.detail = options.detail
    this.correlationId = options.correlationId
    this.payload = options.payload ?? null
  }
}

export interface ApiClientOptions {
  baseUrl?: string
  token?: string | null
}

function parseErrorDetail(payload: ApiErrorPayload | null, fallback: string): string {
  if (!payload) {
    return fallback
  }
  if (typeof payload.detail === 'string' && payload.detail.trim().length > 0) {
    return payload.detail
  }
  if (typeof payload.message === 'string' && payload.message.trim().length > 0) {
    return payload.message
  }
  if (payload.detail !== undefined) {
    try {
      return JSON.stringify(payload.detail)
    } catch {
      return fallback
    }
  }
  return fallback
}

function parseFilenameFromContentDisposition(
  headerValue: string | null,
  fallback: string,
): string {
  if (!headerValue) {
    return fallback
  }
  const utf8Match = /filename\*=UTF-8''([^;\r\n]+)/i.exec(headerValue)
  if (utf8Match && utf8Match[1]) {
    try {
      return decodeURIComponent(utf8Match[1].trim().replace(/^"|"$/g, ''))
    } catch {
      return utf8Match[1].trim().replace(/^"|"$/g, '')
    }
  }
  const basicMatch = /filename="?([^";\r\n]+)"?/i.exec(headerValue)
  if (basicMatch && basicMatch[1]) {
    return basicMatch[1].trim()
  }
  return fallback
}

function parseSseFrame(rawFrame: string): SseEvent<JsonObject> | null {
  let eventName = 'message'
  const dataLines: string[] = []

  const lines = rawFrame.split(/\r?\n/)
  for (const line of lines) {
    if (line.startsWith(':')) {
      continue
    }
    if (line.startsWith('event:')) {
      eventName = line.slice('event:'.length).trim() || 'message'
    } else if (line.startsWith('data:')) {
      dataLines.push(line.slice('data:'.length).trimStart())
    }
  }

  if (dataLines.length === 0 && eventName === 'message') {
    return null
  }

  const rawData = dataLines.join('\n')
  if (!rawData) {
    return { event: eventName, data: {} }
  }

  try {
    const parsed: unknown = JSON.parse(rawData)
    if (parsed !== null && typeof parsed === 'object' && !Array.isArray(parsed)) {
      return { event: eventName, data: parsed as JsonObject }
    }
    return { event: eventName, data: { value: rawData } }
  } catch {
    return { event: eventName, data: { raw: rawData } }
  }
}

export class ApiClient {
  private readonly baseUrl: string
  private token: string | null

  constructor(options: ApiClientOptions = {}) {
    const envBaseUrl =
      typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_BASE_URL
        ? String(import.meta.env.VITE_API_BASE_URL)
        : ''
    const resolvedBase = options.baseUrl !== undefined ? options.baseUrl : envBaseUrl
    this.baseUrl = resolvedBase.replace(/\/+$/, '')
    this.token = options.token ?? null
  }

  setToken(token: string | null): void {
    this.token = token
  }

  getToken(): string | null {
    return this.token
  }

  private buildUrl(path: string): string {
    const normalizedPath = path.startsWith('/') ? path : `/${path}`
    return `${this.baseUrl}${normalizedPath}`
  }

  private buildHeaders(extra?: Record<string, string>): Headers {
    const headers = new Headers(extra)
    if (this.token) {
      headers.set('Authorization', `Bearer ${this.token}`)
    }
    return headers
  }

  private async toApiError(response: Response): Promise<ApiError> {
    const correlationId = response.headers.get('x-correlation-id')
    const rawText = await response.text()
    let payload: ApiErrorPayload | null = null
    if (rawText) {
      try {
        const parsed: unknown = JSON.parse(rawText)
        if (parsed !== null && typeof parsed === 'object' && !Array.isArray(parsed)) {
          payload = parsed as ApiErrorPayload
        }
      } catch {
        payload = null
      }
    }
    const fallback = rawText.trim() || response.statusText || `HTTP ${response.status}`
    return new ApiError({
      status: response.status,
      detail: parseErrorDetail(payload, fallback),
      correlationId,
      payload,
    })
  }

  private async requestJson<TResponse>(
    method: 'GET' | 'POST',
    path: string,
    body?: unknown,
    signal?: AbortSignal,
  ): Promise<TResponse> {
    const extraHeaders: Record<string, string> = { Accept: 'application/json' }
    const init: RequestInit = {
      method,
      headers: this.buildHeaders(extraHeaders),
      signal,
    }
    if (body !== undefined) {
      ;(init.headers as Headers).set('Content-Type', 'application/json')
      init.body = JSON.stringify(body)
    }

    const response = await fetch(this.buildUrl(path), init)
    if (!response.ok) {
      throw await this.toApiError(response)
    }
    return (await response.json()) as TResponse
  }

  // -------------------------------------------------------------------------
  // Probes
  // -------------------------------------------------------------------------

  health(signal?: AbortSignal): Promise<HealthResponse> {
    return this.requestJson<HealthResponse>('GET', '/health', undefined, signal)
  }

  ready(signal?: AbortSignal): Promise<ReadinessResponse> {
    return this.requestJson<ReadinessResponse>('GET', '/ready', undefined, signal)
  }

  // -------------------------------------------------------------------------
  // Auth
  // -------------------------------------------------------------------------

  async login(payload: LoginRequest, signal?: AbortSignal): Promise<LoginResponse> {
    const result = await this.requestJson<LoginResponse>(
      'POST',
      '/api/v1/auth/login',
      payload,
      signal,
    )
    this.token = result.access_token
    return result
  }

  me(signal?: AbortSignal): Promise<UserResponse> {
    return this.requestJson<UserResponse>('GET', '/api/v1/auth/me', undefined, signal)
  }

  // -------------------------------------------------------------------------
  // Ingestion & RAG Q&A
  // -------------------------------------------------------------------------

  ingest(payload: IngestRequest = {}, signal?: AbortSignal): Promise<IngestResponse> {
    return this.requestJson<IngestResponse>('POST', '/api/v1/ingest', payload, signal)
  }

  ask(payload: AskRequest, signal?: AbortSignal): Promise<AskResponse> {
    return this.requestJson<AskResponse>('POST', '/api/v1/ask', payload, signal)
  }

  // -------------------------------------------------------------------------
  // D3 Workflow, Runs, Observability & Sessions
  // -------------------------------------------------------------------------

  runD3Workflow(
    payload: D3WorkflowRequest,
    signal?: AbortSignal,
  ): Promise<D3WorkflowResponse> {
    return this.requestJson<D3WorkflowResponse>(
      'POST',
      '/api/v1/workflows/d3',
      payload,
      signal,
    )
  }

  getRun(runId: string, signal?: AbortSignal): Promise<RunDetailResponse> {
    return this.requestJson<RunDetailResponse>(
      'GET',
      `/api/v1/runs/${encodeURIComponent(runId)}`,
      undefined,
      signal,
    )
  }

  getTrace(correlationId: string, signal?: AbortSignal): Promise<TraceResponse> {
    return this.requestJson<TraceResponse>(
      'GET',
      `/api/v1/traces/${encodeURIComponent(correlationId)}`,
      undefined,
      signal,
    )
  }

  cancelRun(runId: string, signal?: AbortSignal): Promise<CancelRunResponse> {
    return this.requestJson<CancelRunResponse>(
      'POST',
      `/api/v1/runs/${encodeURIComponent(runId)}/cancel`,
      undefined,
      signal,
    )
  }

  listSessions(signal?: AbortSignal): Promise<SessionSummaryResponse[]> {
    return this.requestJson<SessionSummaryResponse[]>(
      'GET',
      '/api/v1/sessions',
      undefined,
      signal,
    )
  }

  getSession(sessionId: string, signal?: AbortSignal): Promise<SessionDetailResponse> {
    return this.requestJson<SessionDetailResponse>(
      'GET',
      `/api/v1/sessions/${encodeURIComponent(sessionId)}`,
      undefined,
      signal,
    )
  }

  // -------------------------------------------------------------------------
  // Approvals & Binary Exports
  // -------------------------------------------------------------------------

  decideApproval(
    approvalId: string,
    payload: ApprovalDecisionRequest,
    signal?: AbortSignal,
  ): Promise<ApprovalDecisionResponse> {
    return this.requestJson<ApprovalDecisionResponse>(
      'POST',
      `/api/v1/approvals/${encodeURIComponent(approvalId)}/decide`,
      payload,
      signal,
    )
  }

  async exportPackage(
    approvalId: string,
    payload: ExportPackageRequest,
    signal?: AbortSignal,
  ): Promise<ExportDownloadResult> {
    const headers = this.buildHeaders({
      'Content-Type': 'application/json',
      Accept: '*/*',
    })
    const response = await fetch(
      this.buildUrl(`/api/v1/approvals/${encodeURIComponent(approvalId)}/export`),
      {
        method: 'POST',
        headers,
        body: JSON.stringify(payload),
        signal,
      },
    )
    if (!response.ok) {
      throw await this.toApiError(response)
    }

    const blob = await response.blob()
    const contentType = response.headers.get('content-type') ?? blob.type ?? 'application/octet-stream'
    const fallbackName = `curriculum-${approvalId}.${payload.format}`
    const filename = parseFilenameFromContentDisposition(
      response.headers.get('content-disposition'),
      fallbackName,
    )
    return { blob, filename, contentType }
  }

  // -------------------------------------------------------------------------
  // SSE Streaming
  // -------------------------------------------------------------------------

  async streamSse<TRequest>(
    path: string,
    payload: TRequest,
    onEvent: (event: SseEvent<JsonObject>) => void,
    signal?: AbortSignal,
  ): Promise<void> {
    const headers = this.buildHeaders({
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    })
    const response = await fetch(this.buildUrl(path), {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
      signal,
    })
    if (!response.ok) {
      throw await this.toApiError(response)
    }
    if (!response.body) {
      throw new ApiError({
        status: response.status,
        detail: 'SSE response body is empty.',
        correlationId: response.headers.get('x-correlation-id'),
      })
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''

    try {
      while (true) {
        const { done, value } = await reader.read()
        if (done) {
          break
        }
        buffer += decoder.decode(value, { stream: true })
        const frames = buffer.split(/\r?\n\r?\n/)
        buffer = frames.pop() ?? ''

        for (const frame of frames) {
          const trimmed = frame.trim()
          if (!trimmed) {
            continue
          }
          const parsed = parseSseFrame(trimmed)
          if (parsed) {
            onEvent(parsed)
          }
        }
      }

      const tail = (buffer + decoder.decode()).trim()
      if (tail) {
        const parsed = parseSseFrame(tail)
        if (parsed) {
          onEvent(parsed)
        }
      }
    } finally {
      reader.releaseLock()
    }
  }

  askStream(
    payload: AskStreamRequest,
    onEvent: (event: SseEvent<JsonObject>) => void,
    signal?: AbortSignal,
  ): Promise<void> {
    return this.streamSse('/api/v1/ask/stream', payload, onEvent, signal)
  }

  workflowD3Stream(
    payload: WorkflowStreamRequest,
    onEvent: (event: SseEvent<JsonObject>) => void,
    signal?: AbortSignal,
  ): Promise<void> {
    return this.streamSse('/api/v1/workflows/d3/stream', payload, onEvent, signal)
  }
}

export const apiClient = new ApiClient()
