import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, apiClient } from '../api/client'
import type { CitationResponse, JsonObject } from '../types/api'

type QueryMode = 'standard' | 'stream'

interface ErrorState {
  status: number | null
  detail: string
  correlationId: string | null
}

function asString(value: unknown): string | null {
  return typeof value === 'string' ? value : null
}

function asNumber(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

function asBoolean(value: unknown): boolean | null {
  return typeof value === 'boolean' ? value : null
}

function parseStreamCitation(data: JsonObject): CitationResponse | null {
  const chunkId = asString(data.chunk_id)
  const sourcePath = asString(data.source_path)
  if (!chunkId || !sourcePath) {
    return null
  }
  return {
    chunk_id: chunkId,
    source_path: sourcePath,
    section_title: asString(data.section_title),
    page_number: asNumber(data.page_number),
    quote_snippet: asString(data.quote_snippet) ?? '',
    ocr_confidence: asNumber(data.ocr_confidence),
  }
}

export function RagQaPanel() {
  const [question, setQuestion] = useState('')
  const [courseCode, setCourseCode] = useState('')
  const [docVersion, setDocVersion] = useState('')
  const [topK, setTopK] = useState(5)
  const [minOcrConfidence, setMinOcrConfidence] = useState('')
  const [mode, setMode] = useState<QueryMode>('stream')

  const [loading, setLoading] = useState(false)
  const [answer, setAnswer] = useState<string>('')
  const [refused, setRefused] = useState<boolean | null>(null)
  const [citations, setCitations] = useState<CitationResponse[]>([])
  const [retrievedCount, setRetrievedCount] = useState<number | null>(null)
  const [topScore, setTopScore] = useState<number | null>(null)
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [streamCancelled, setStreamCancelled] = useState(false)
  const [error, setError] = useState<ErrorState | null>(null)

  const abortRef = useRef<AbortController | null>(null)

  function handleStop() {
    if (abortRef.current) {
      abortRef.current.abort()
      abortRef.current = null
      setStreamCancelled(true)
      setLoading(false)
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!question.trim()) {
      setError({ status: null, detail: 'Please enter a question.', correlationId: null })
      return
    }

    if (abortRef.current) {
      abortRef.current.abort()
    }
    const controller = new AbortController()
    abortRef.current = controller

    setLoading(true)
    setError(null)
    setStreamCancelled(false)
    setAnswer('')
    setRefused(null)
    setCitations([])
    setRetrievedCount(null)
    setTopScore(null)
    setSessionId(null)

    const parsedConfidence = minOcrConfidence.trim() ? Number(minOcrConfidence) : undefined
    const payload = {
      question: question.trim(),
      top_k: Math.max(1, Math.min(20, Number.isFinite(topK) ? topK : 5)),
      course_code: courseCode.trim() || undefined,
      doc_version: docVersion.trim() || undefined,
      min_ocr_confidence:
        parsedConfidence !== undefined && Number.isFinite(parsedConfidence)
          ? Math.max(0, Math.min(1, parsedConfidence))
          : undefined,
    }

    try {
      if (mode === 'standard') {
        const res = await apiClient.ask(payload, controller.signal)
        setAnswer(res.answer)
        setRefused(res.refused)
        setCitations(res.citations)
        setRetrievedCount(res.retrieved_chunk_count)
        setTopScore(res.top_score)
        setSessionId(res.session_id)
      } else {
        await apiClient.askStream(
          payload,
          (ev) => {
            if (ev.event === 'chunk_retrieved') {
              const cite = parseStreamCitation(ev.data)
              if (cite) {
                setCitations((prev) =>
                  prev.some((c) => c.chunk_id === cite.chunk_id) ? prev : [...prev, cite],
                )
              }
            } else if (ev.event === 'token') {
              const piece = asString(ev.data.token)
              if (piece) {
                setAnswer((prev) => prev + piece)
              }
            } else if (ev.event === 'done') {
              const isRefused = asBoolean(ev.data.refused)
              setRefused(isRefused ?? false)
              setRetrievedCount(asNumber(ev.data.retrieved_chunk_count))
              setTopScore(asNumber(ev.data.top_score))
              setSessionId(asString(ev.data.session_id))
            }
          },
          controller.signal,
        )
      }
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        setStreamCancelled(true)
      } else if (err instanceof ApiError) {
        setError({
          status: err.status,
          detail: err.detail,
          correlationId: err.correlationId,
        })
      } else {
        setError({
          status: null,
          detail: err instanceof Error ? err.message : 'Unexpected Q&A error.',
          correlationId: null,
        })
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null
      }
      setLoading(false)
    }
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Grounded RAG Q&amp;A</h2>
          <p className="muted">
            Ask curriculum questions strictly grounded in the indexed corpus, with inline citation
            verification and explicit out-of-scope refusal.
          </p>
        </div>
        <div className="segmented" role="group" aria-label="Query mode">
          <button
            type="button"
            className={`seg-btn ${mode === 'standard' ? 'active' : ''}`}
            onClick={() => setMode('standard')}
            disabled={loading}
          >
            Standard
          </button>
          <button
            type="button"
            className={`seg-btn ${mode === 'stream' ? 'active' : ''}`}
            onClick={() => setMode('stream')}
            disabled={loading}
          >
            Live Stream
          </button>
        </div>
      </div>

      <form className="form-stack" onSubmit={handleSubmit}>
        <label className="field">
          <span>Question</span>
          <textarea
            rows={3}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="e.g., What is SE-301 about and what are its main modules?"
            disabled={loading}
          />
        </label>

        <div className="form-grid-4">
          <label className="field">
            <span>Course Code (optional)</span>
            <input
              type="text"
              value={courseCode}
              onChange={(e) => setCourseCode(e.target.value)}
              placeholder="SE-301"
              disabled={loading}
            />
          </label>
          <label className="field">
            <span>Doc Version (optional)</span>
            <input
              type="text"
              value={docVersion}
              onChange={(e) => setDocVersion(e.target.value)}
              placeholder="v2.1"
              disabled={loading}
            />
          </label>
          <label className="field">
            <span>Top K</span>
            <input
              type="number"
              min={1}
              max={20}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              disabled={loading}
            />
          </label>
          <label className="field">
            <span>Min OCR Confidence (0–1)</span>
            <input
              type="number"
              min={0}
              max={1}
              step={0.05}
              value={minOcrConfidence}
              onChange={(e) => setMinOcrConfidence(e.target.value)}
              placeholder="0.75"
              disabled={loading}
            />
          </label>
        </div>

        <div className="form-actions-row">
          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading
              ? mode === 'stream'
                ? 'Streaming...'
                : 'Searching...'
              : mode === 'stream'
                ? 'Ask (Stream)'
                : 'Ask'}
          </button>
          {loading && mode === 'stream' && (
            <button type="button" className="btn btn-secondary" onClick={handleStop}>
              Stop / Cancel
            </button>
          )}
        </div>
      </form>

      {error && (
        <div className="banner banner-error" role="alert">
          <strong>{error.status ? `Error (${error.status})` : 'Error'}</strong>
          <span>{error.detail}</span>
          {error.correlationId && (
            <span className="meta-mono">x-correlation-id: {error.correlationId}</span>
          )}
        </div>
      )}

      {streamCancelled && (
        <div className="banner banner-warn">
          <strong>Stream Cancelled</strong>
          <span>The live response was aborted before completion.</span>
        </div>
      )}

      {refused === true && (
        <div className="banner banner-warn" role="status">
          <strong>Out-of-Scope Refusal</strong>
          <span>{answer || 'Not enough information in the corpus.'}</span>
          <span className="muted">
            Zero unsupported claims were generated. Retrieved chunks: {retrievedCount ?? 0}
            {topScore !== null ? ` · Top score: ${topScore.toFixed(4)}` : ''}
          </span>
        </div>
      )}

      {(refused === false || (loading && answer.length > 0)) && (
        <div className="answer-card">
          <div className="answer-meta">
            <span className="status-pill status-indexed">
              {loading ? 'Streaming' : 'Grounded Answer'}
            </span>
            {retrievedCount !== null && <span>Chunks: {retrievedCount}</span>}
            {topScore !== null && <span>Top score: {topScore.toFixed(4)}</span>}
            {sessionId && <span className="meta-mono">session: {sessionId}</span>}
          </div>
          <div className="answer-body">{answer}</div>

          {citations.length > 0 && (
            <div className="citations-section">
              <h3>Citations ({citations.length})</h3>
              <div className="citation-list">
                {citations.map((cite) => (
                  <details key={cite.chunk_id} className="citation-item">
                    <summary>
                      <span className="mono">{cite.source_path}</span>
                      {cite.section_title && <span className="badge">{cite.section_title}</span>}
                      {cite.page_number !== null && (
                        <span className="muted">p. {cite.page_number}</span>
                      )}
                      {cite.ocr_confidence !== null && (
                        <span className="badge badge-warn">
                          OCR {(cite.ocr_confidence * 100).toFixed(0)}%
                        </span>
                      )}
                    </summary>
                    <blockquote className="citation-quote">{cite.quote_snippet}</blockquote>
                    <div className="meta-mono">chunk_id: {cite.chunk_id}</div>
                  </details>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  )
}
