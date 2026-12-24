import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, apiClient } from '../api/client'
import { useAuth } from '../context/useAuth'
import type {
  ApprovalDecisionAction,
  ApprovalDecisionResponse,
  D3WorkflowResponse,
  DifficultyLevel,
  ExportFormat,
  JsonObject,
} from '../types/api'

interface ErrorState {
  status: number | null
  detail: string
  correlationId: string | null
}

function prettyJson(value: unknown): string {
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

export function D3WorkflowPanel() {
  const { user } = useAuth()
  const isLeadInstructor = user?.role === 'lead_instructor'

  const [targetRole, setTargetRole] = useState('Backend Python Developer')
  const [courseCode, setCourseCode] = useState('SE-301')
  const [level, setLevel] = useState<DifficultyLevel>('intermediate')
  const [numItems, setNumItems] = useState(5)
  const [track, setTrack] = useState('')
  const [focusTopics, setFocusTopics] = useState('')

  const [running, setRunning] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [workflow, setWorkflow] = useState<D3WorkflowResponse | null>(null)
  const [error, setError] = useState<ErrorState | null>(null)

  const [decision, setDecision] = useState<ApprovalDecisionAction>('approve')
  const [reviewer, setReviewer] = useState(user?.full_name || user?.email || 'Lead Instructor')
  const [comment, setComment] = useState('')
  const [editedPayloadText, setEditedPayloadText] = useState('')
  const [deciding, setDeciding] = useState(false)
  const [decisionResult, setDecisionResult] = useState<ApprovalDecisionResponse | null>(null)
  const [exporting, setExporting] = useState<ExportFormat | null>(null)
  const [exportNotice, setExportNotice] = useState<string | null>(null)

  async function handleRunWorkflow(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!targetRole.trim() || !courseCode.trim()) {
      setError({
        status: null,
        detail: 'Target role and course code are required.',
        correlationId: null,
      })
      return
    }

    setRunning(true)
    setError(null)
    setDecisionResult(null)
    setExportNotice(null)

    const topics = focusTopics
      .split(',')
      .map((item) => item.trim())
      .filter((item) => item.length > 0)

    try {
      const response = await apiClient.runD3Workflow({
        target_role: targetRole.trim(),
        course_code: courseCode.trim(),
        level,
        num_items: Math.max(1, Math.min(50, Number.isFinite(numItems) ? numItems : 5)),
        track: track.trim() || undefined,
        focus_topics: topics,
      })
      setWorkflow(response)
      if (response.assessment_draft) {
        setEditedPayloadText(prettyJson({ assessment_draft: response.assessment_draft }))
      }
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setError({
          status: err.status,
          detail:
            err.status === 403
              ? 'Lead Instructor role is required to start D3 workflows.'
              : err.detail,
          correlationId: err.correlationId,
        })
      } else {
        setError({
          status: null,
          detail: err instanceof Error ? err.message : 'Unexpected workflow error.',
          correlationId: null,
        })
      }
    } finally {
      setRunning(false)
    }
  }

  async function handleRefreshRun() {
    if (!workflow?.run_id) {
      return
    }
    setRefreshing(true)
    setError(null)
    try {
      const detail = await apiClient.getRun(workflow.run_id)
      const approvalObj = detail.approval_request
      const approvalId =
        approvalObj && typeof approvalObj.id === 'string' ? approvalObj.id : workflow.approval_id
      setWorkflow({
        ...workflow,
        status: typeof detail.status === 'string' ? detail.status : workflow.status,
        degraded: typeof detail.degraded === 'boolean' ? detail.degraded : workflow.degraded,
        approval_id: approvalId,
        gap_report: detail.gap_report ?? workflow.gap_report,
        module_outline: detail.module_outline ?? workflow.module_outline,
        assessment_draft: detail.assessment_draft ?? workflow.assessment_draft,
        validation_report: detail.validation_report ?? workflow.validation_report,
        step_traces: detail.step_traces ?? workflow.step_traces,
      })
      if (approvalObj && typeof approvalObj.status === 'string' && approvalObj.status !== 'pending') {
        const approvalStatus = approvalObj.status
        setDecisionResult({
          approval_id: approvalId ?? workflow.approval_id ?? '',
          run_id: workflow.run_id,
          status: approvalStatus,
          run_status: typeof detail.status === 'string' ? detail.status : workflow.status,
          export_unlocked:
            approvalStatus === 'approved' || approvalStatus === 'edited_and_approved',
          reviewer: typeof approvalObj.reviewer === 'string' ? approvalObj.reviewer : null,
          decision_note:
            typeof approvalObj.decision_note === 'string' ? approvalObj.decision_note : null,
          diff_summary: null,
          resolved_at:
            typeof approvalObj.resolved_at === 'string' ? approvalObj.resolved_at : null,
        })
      }
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setError({ status: err.status, detail: err.detail, correlationId: err.correlationId })
      } else {
        setError({
          status: null,
          detail: err instanceof Error ? err.message : 'Unable to refresh run state.',
          correlationId: null,
        })
      }
    } finally {
      setRefreshing(false)
    }
  }

  async function handleDecide(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!workflow?.approval_id) {
      return
    }
    if (decision === 'reject' && !comment.trim()) {
      setError({
        status: null,
        detail: 'A rejection reason (comment) is required when rejecting an approval request.',
        correlationId: null,
      })
      return
    }

    setDeciding(true)
    setError(null)
    setExportNotice(null)

    let editedPayload: JsonObject | null = null
    if (decision === 'edit_and_approve') {
      try {
        const parsed: unknown = JSON.parse(editedPayloadText)
        if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
          throw new Error('Edited payload must be a JSON object.')
        }
        editedPayload = parsed as JsonObject
      } catch (err: unknown) {
        setError({
          status: null,
          detail: err instanceof Error ? `Invalid JSON payload: ${err.message}` : 'Invalid JSON payload.',
          correlationId: null,
        })
        setDeciding(false)
        return
      }
    }

    try {
      const result = await apiClient.decideApproval(workflow.approval_id, {
        decision,
        reviewer: reviewer.trim() || user?.email || 'Lead Instructor',
        comment: comment.trim() || undefined,
        edited_payload: editedPayload ?? undefined,
      })
      setDecisionResult(result)
      setWorkflow({
        ...workflow,
        status: result.run_status,
      })
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setError({ status: err.status, detail: err.detail, correlationId: err.correlationId })
      } else {
        setError({
          status: null,
          detail: err instanceof Error ? err.message : 'Failed to submit approval decision.',
          correlationId: null,
        })
      }
    } finally {
      setDeciding(false)
    }
  }

  async function handleExport(format: ExportFormat) {
    if (!workflow?.approval_id || !decisionResult?.export_unlocked) {
      return
    }
    setExporting(format)
    setError(null)
    setExportNotice(null)
    try {
      const result = await apiClient.exportPackage(workflow.approval_id, { format })
      const url = window.URL.createObjectURL(result.blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = result.filename
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      window.URL.revokeObjectURL(url)
      setExportNotice(`Downloaded ${result.filename} (${result.blob.size.toLocaleString()} bytes).`)
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setError({ status: err.status, detail: err.detail, correlationId: err.correlationId })
      } else {
        setError({
          status: null,
          detail: err instanceof Error ? err.message : `Failed to export ${format.toUpperCase()}.`,
          correlationId: null,
        })
      }
    } finally {
      setExporting(null)
    }
  }

  const exportUnlocked = decisionResult?.export_unlocked === true
  const gateResolved = decisionResult !== null
  const gateRejected = decisionResult?.status === 'rejected'

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>D3 Curriculum &amp; Assessment Workflow</h2>
          <p className="muted">
            Runs Standards Mapper → Curriculum Designer → Item Generator (+ validation) and pauses
            at the Lead Instructor approval gate before DOCX/PDF export.
          </p>
        </div>
        {!isLeadInstructor && <span className="badge badge-warn">Read-only role (viewer)</span>}
      </div>

      {!isLeadInstructor && (
        <div className="banner banner-warn">
          <strong>Lead Instructor Required</strong>
          <span>
            Viewing run results is permitted for <code>viewer</code>, but starting workflows,
            deciding approvals, and exporting packages require <code>lead_instructor</code>.
          </span>
        </div>
      )}

      <form className="form-stack" onSubmit={handleRunWorkflow}>
        <div className="form-grid-3">
          <label className="field">
            <span>Target Role *</span>
            <input
              type="text"
              value={targetRole}
              onChange={(e) => setTargetRole(e.target.value)}
              disabled={running}
              required
            />
          </label>
          <label className="field">
            <span>Course Code *</span>
            <input
              type="text"
              value={courseCode}
              onChange={(e) => setCourseCode(e.target.value)}
              disabled={running}
              required
            />
          </label>
          <label className="field">
            <span>Level</span>
            <select
              value={level}
              onChange={(e) => setLevel(e.target.value as DifficultyLevel)}
              disabled={running}
            >
              <option value="foundational">Foundational</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </label>
          <label className="field">
            <span>Num Items</span>
            <input
              type="number"
              min={1}
              max={50}
              value={numItems}
              onChange={(e) => setNumItems(Number(e.target.value))}
              disabled={running}
            />
          </label>
          <label className="field">
            <span>Track (optional)</span>
            <input
              type="text"
              value={track}
              onChange={(e) => setTrack(e.target.value)}
              placeholder="Software Engineering"
              disabled={running}
            />
          </label>
          <label className="field">
            <span>Focus Topics (comma-separated)</span>
            <input
              type="text"
              value={focusTopics}
              onChange={(e) => setFocusTopics(e.target.value)}
              placeholder="REST, Clean Architecture, Testing"
              disabled={running}
            />
          </label>
        </div>

        <div className="form-actions-row">
          <button type="submit" className="btn btn-primary" disabled={running || !isLeadInstructor}>
            {running ? 'Running multi-agent workflow (~30–90s)...' : 'Start D3 Workflow'}
          </button>
          {workflow?.run_id && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleRefreshRun}
              disabled={refreshing || running}
            >
              {refreshing ? 'Refreshing...' : 'Refresh Run State'}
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

      {workflow && (
        <div className="results-section">
          <div className="kpi-grid">
            <div className="kpi-card">
              <span className="kpi-label">Run Status</span>
              <span className="kpi-value status-text">{workflow.status}</span>
            </div>
            <div className={`kpi-card ${workflow.degraded ? 'kpi-warn' : ''}`}>
              <span className="kpi-label">Degraded</span>
              <span className="kpi-value status-text">{workflow.degraded ? 'Yes' : 'No'}</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Approval Gate</span>
              <span className="kpi-value status-text">
                {workflow.approval_id
                  ? exportUnlocked
                    ? 'Unlocked'
                    : gateRejected
                      ? 'Rejected'
                      : 'Pending'
                  : 'None'}
              </span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Step Traces</span>
              <span className="kpi-value">{workflow.step_traces.length}</span>
            </div>
          </div>

          <div className="meta-bar">
            <span className="meta-mono">run_id: {workflow.run_id}</span>
            {workflow.approval_id && (
              <span className="meta-mono">approval_id: {workflow.approval_id}</span>
            )}
          </div>

          {workflow.error_message && (
            <div className="banner banner-warn">
              <strong>Workflow Notice</strong>
              <span>{workflow.error_message}</span>
            </div>
          )}

          <div className="artifact-accordions">
            {workflow.gap_report && (
              <details className="artifact-item" open>
                <summary>Competency Gap Report (gap_report)</summary>
                <pre className="json-view">{prettyJson(workflow.gap_report)}</pre>
              </details>
            )}
            {workflow.module_outline && (
              <details className="artifact-item">
                <summary>Module Outline (module_outline)</summary>
                <pre className="json-view">{prettyJson(workflow.module_outline)}</pre>
              </details>
            )}
            {workflow.assessment_draft && (
              <details className="artifact-item">
                <summary>Assessment Draft &amp; Answer Key (assessment_draft)</summary>
                <pre className="json-view">{prettyJson(workflow.assessment_draft)}</pre>
              </details>
            )}
            {workflow.validation_report && (
              <details className="artifact-item">
                <summary>Automated Validation Report (validation_report)</summary>
                <pre className="json-view">{prettyJson(workflow.validation_report)}</pre>
              </details>
            )}
            <details className="artifact-item">
              <summary>Agent Step Traces ({workflow.step_traces.length})</summary>
              <pre className="json-view">{prettyJson(workflow.step_traces)}</pre>
            </details>
          </div>

          {workflow.approval_id && (
            <div className="gate-card">
              <div className="gate-header">
                <h3>Lead Instructor Approval Gate</h3>
                <span
                  className={`status-pill ${
                    exportUnlocked
                      ? 'status-indexed'
                      : gateRejected
                        ? 'status-failed'
                        : 'status-needs_review'
                  }`}
                >
                  {decisionResult ? decisionResult.status : 'pending'}
                </span>
              </div>

              {!isLeadInstructor && (
                <p className="muted">Lead Instructor role required to decide approvals.</p>
              )}

              <form className="form-stack" onSubmit={handleDecide}>
                <div className="form-grid-3">
                  <label className="field">
                    <span>Decision</span>
                    <select
                      value={decision}
                      onChange={(e) => setDecision(e.target.value as ApprovalDecisionAction)}
                      disabled={!isLeadInstructor || deciding || gateResolved}
                    >
                      <option value="approve">Approve</option>
                      <option value="reject">Reject</option>
                      <option value="edit_and_approve">Edit and Approve</option>
                    </select>
                  </label>
                  <label className="field">
                    <span>Reviewer</span>
                    <input
                      type="text"
                      value={reviewer}
                      onChange={(e) => setReviewer(e.target.value)}
                      disabled={!isLeadInstructor || deciding || gateResolved}
                    />
                  </label>
                  <label className="field">
                    <span>
                      {decision === 'reject' ? 'Comment * (required for rejection)' : 'Comment (optional)'}
                    </span>
                    <input
                      type="text"
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                      placeholder={
                        decision === 'reject'
                          ? 'Explain why this draft is rejected'
                          : 'Reviewed against syllabus rubric'
                      }
                      required={decision === 'reject'}
                      disabled={!isLeadInstructor || deciding || gateResolved}
                    />
                  </label>
                </div>

                {decision === 'edit_and_approve' && (
                  <label className="field">
                    <span>Edited Payload (JSON)</span>
                    <textarea
                      rows={8}
                      className="mono"
                      value={editedPayloadText}
                      onChange={(e) => setEditedPayloadText(e.target.value)}
                      disabled={!isLeadInstructor || deciding || gateResolved}
                    />
                  </label>
                )}

                <div className="form-actions-row">
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={!isLeadInstructor || deciding || gateResolved}
                  >
                    {deciding
                      ? 'Submitting decision...'
                      : gateResolved
                        ? 'Decision Recorded'
                        : 'Submit Approval Decision'}
                  </button>
                </div>
              </form>

              <div className="export-row">
                <div>
                  <strong>T6 Export Package</strong>
                  <p className="muted">
                    {exportUnlocked
                      ? 'Approved — DOCX and PDF exports are unlocked.'
                      : 'Exports stay locked until Lead Instructor approval returns export_unlocked = true.'}
                  </p>
                </div>
                <div className="form-actions-row">
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={!isLeadInstructor || !exportUnlocked || exporting !== null}
                    onClick={() => handleExport('docx')}
                  >
                    {exporting === 'docx' ? 'Exporting DOCX...' : 'Export DOCX'}
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={!isLeadInstructor || !exportUnlocked || exporting !== null}
                    onClick={() => handleExport('pdf')}
                  >
                    {exporting === 'pdf' ? 'Exporting PDF...' : 'Export PDF'}
                  </button>
                </div>
              </div>

              {exportNotice && (
                <div className="banner banner-success" role="status">
                  <strong>Export Complete</strong>
                  <span>{exportNotice}</span>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
