import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function LoginForm() {
  const { login } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [errorStatus, setErrorStatus] = useState<number | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!email.trim() || !password) {
      setErrorStatus(null)
      setErrorMessage('Please enter both your email address and password.')
      return
    }

    setSubmitting(true)
    setErrorMessage(null)
    setErrorStatus(null)

    try {
      await login(email, password)
    } catch (error: unknown) {
      if (error instanceof ApiError) {
        setErrorStatus(error.status)
        setErrorMessage(
          error.status === 401
            ? `Authentication failed (401): ${error.detail}`
            : `Request failed (${error.status}): ${error.detail}`,
        )
      } else {
        setErrorMessage(error instanceof Error ? error.message : 'Unable to reach the API server.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="login-shell">
      <div className="login-card">
        <div className="brand-mark">edu-copilot</div>
        <h1>Operator Sign In</h1>
        <p className="muted">
          Authenticate with your academy account to access grounded RAG Q&amp;A, curriculum
          workflows, approval gates, and corpus ingestion.
        </p>

        {errorMessage && (
          <div className="banner banner-error" role="alert">
            <strong>{errorStatus === 401 ? 'Invalid Credentials' : 'Sign-In Error'}</strong>
            <span>{errorMessage}</span>
          </div>
        )}

        <form className="form-stack" onSubmit={handleSubmit} noValidate>
          <label className="field">
            <span>Email</span>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@institution.edu"
              autoComplete="username"
              required
              disabled={submitting}
            />
          </label>

          <label className="field">
            <span>Password</span>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              autoComplete="current-password"
              required
              disabled={submitting}
            />
          </label>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>
      </div>
    </div>
  )
}
