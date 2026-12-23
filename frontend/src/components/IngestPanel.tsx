import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, apiClient } from '../api/client'
import { useAuth } from '../context/AuthContext'
import type { IngestResponse } from '../types/api'

function formatConfidence(value: number | null): string {
  if (value === null || Number.isNaN(value)) {
    return '—'
  }
  return `${(value * 100).toFixed(1)}%`
}

export function IngestPanel() {
  const { user } = useAuth()
  const isViewer = user?.role === 'viewer'

  const [path, setPath] = useState('data/corpus')
  const [force, setForce] = useState(false)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<IngestResponse | null>(null)
  const [error, setError] = useState<{ status: number | null; detail: string; correlationId: string | null } | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!path.trim()) {
      setError({ status: null, detail: 'Corpus path is required.', correlationId: null })
      return
    }

    setLoading(true)
    setError(null)

    try {
      const response = await apiClient.ingest({
        path: path.trim(),
        force,
      })
      setResult(response)
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setError({
          status: err.status,
          detail:
            err.status === 403
              ? 'Lead Instructor role is required to trigger corpus ingestion.'
              : err.detail,
          correlationId: err.correlationId,
        })
      } else {
        setError({
          status: null,
          detail: err instanceof Error ? err.message : 'Unexpected ingestion error.',
          correlationId: null,
        })
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Corpus Ingestion</h2>
          <p className="muted">
            Trigger idempotent staged ingestion for Markdown and scanned PDFs (OCR confidence
            tracking enabled).
          </p>
        </div>
        {isViewer && <span className="badge badge-warn">Read-only role (viewer)</span>}
      </div>

      {isViewer && (
        <div className="banner banner-warn">
          <strong>Restricted Action</strong>
          <span>
            Your account has the <code>viewer</code> role. Corpus ingestion requires{' '}
            <code>lead_instructor</code> privileges (the backend enforces HTTP 403).
          </span>
        </div>
      )}

      <form className="form-grid" onSubmit={handleSubmit}>
        <label className="field field-span-2">
          <span>Corpus Path</span>
          <input
            type="text"
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder="data/corpus"
            disabled={loading}
          />
        </label>

        <label className="checkbox-field">
          <input
            type="checkbox"
            checked={force}
            onChange={(e) => setForce(e.target.checked)}
            disabled={loading}
          />
          <span>Force re-index unchanged files</span>
        </label>

        <div className="form-actions">
          <button type="submit" className="btn btn-primary" disabled={loading || isViewer}>
            {loading ? 'Ingesting...' : 'Run Ingestion'}
          </button>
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

      {result && (
        <div className="results-section">
          <div className="kpi-grid">
            <div className="kpi-card">
              <span className="kpi-label">Indexed</span>
              <span className="kpi-value">{result.indexed}</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Skipped</span>
              <span className="kpi-value">{result.skipped}</span>
            </div>
            <div className="kpi-card kpi-warn">
              <span className="kpi-label">Needs Review</span>
              <span className="kpi-value">{result.needs_review}</span>
            </div>
            <div className="kpi-card kpi-error">
              <span className="kpi-label">Failed</span>
              <span className="kpi-value">{result.failed}</span>
            </div>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Source Path</th>
                  <th>Status</th>
                  <th>Chunks</th>
                  <th>OCR Avg Confidence</th>
                  <th>Error</th>
                </tr>
              </thead>
              <tbody>
                {result.results.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="muted center">
                      No documents returned for this path.
                    </td>
                  </tr>
                ) : (
                  result.results.map((item) => (
                    <tr key={`${item.source_path}-${item.document_id ?? 'none'}`}>
                      <td className="mono">{item.source_path}</td>
                      <td>
                        <span className={`status-pill status-${item.status.toLowerCase()}`}>
                          {item.status}
                        </span>
                      </td>
                      <td>{item.chunk_count}</td>
                      <td>{formatConfidence(item.ocr_avg_confidence)}</td>
                      <td className="error-cell">{item.error_message ?? '—'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  )
}
