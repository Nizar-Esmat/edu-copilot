import { useState } from 'react'
import './App.css'
import { D3WorkflowPanel } from './components/D3WorkflowPanel'
import { IngestPanel } from './components/IngestPanel'
import { LoginForm } from './components/LoginForm'
import { RagQaPanel } from './components/RagQaPanel'
import { AuthProvider } from './context/AuthContext'
import { useAuth } from './context/useAuth'

type WorkspaceTab = 'rag' | 'd3' | 'ingest'

function OperatorShell() {
  const { user, isAuthenticated, isHydrating, logout } = useAuth()
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('rag')

  if (isHydrating) {
    return (
      <div className="login-shell">
        <div className="login-card">
          <div className="brand-mark">edu-copilot</div>
          <p className="muted">Restoring session...</p>
        </div>
      </div>
    )
  }

  if (!isAuthenticated || !user) {
    return <LoginForm />
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-left">
          <span className="brand-mark">edu-copilot</span>
          <span className="topbar-subtitle">Curriculum &amp; Assessment Operator UI</span>
        </div>
        <div className="topbar-right">
          <div className="user-info">
            <span className="user-name">{user.full_name}</span>
            <span className="user-email muted">{user.email}</span>
          </div>
          <span
            className={`role-badge ${
              user.role === 'lead_instructor' ? 'role-instructor' : 'role-viewer'
            }`}
          >
            {user.role}
          </span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={logout}>
            Logout
          </button>
        </div>
      </header>

      <nav className="tabbar" aria-label="Workspace navigation">
        <button
          type="button"
          className={`tab-btn ${activeTab === 'rag' ? 'active' : ''}`}
          onClick={() => setActiveTab('rag')}
        >
          RAG Q&amp;A
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === 'd3' ? 'active' : ''}`}
          onClick={() => setActiveTab('d3')}
        >
          D3 Curriculum &amp; Assessment
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === 'ingest' ? 'active' : ''}`}
          onClick={() => setActiveTab('ingest')}
        >
          Corpus Ingestion
        </button>
      </nav>

      <main className="workspace">
        {activeTab === 'rag' && <RagQaPanel />}
        {activeTab === 'd3' && <D3WorkflowPanel />}
        {activeTab === 'ingest' && <IngestPanel />}
      </main>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <OperatorShell />
    </AuthProvider>
  )
}
