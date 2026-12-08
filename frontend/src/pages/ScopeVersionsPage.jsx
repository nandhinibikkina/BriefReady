import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, GitBranch, Layers } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useAutoRefreshOnFocus } from '../hooks/useAutoRefreshOnFocus'
import { projectsAPI, versionsAPI } from '../services/api'
import EmptyState from '../components/common/EmptyState'
import ProjectSelectorBar from '../components/common/ProjectSelectorBar'
import { extractErrorMessage, formatCurrency, formatDate, formatDateTime } from '../utils/formatters'

export default function ScopeVersionsPage() {
  const { id: routeProjectId } = useParams()
  const { user } = useAuth()
  const isFreelancer = user?.role === 'freelancer'

  const [projects, setProjects] = useState([])
  const [selectedId, setSelectedId] = useState(routeProjectId || '')
  const [project, setProject] = useState(null)
  const [versions, setVersions] = useState([])
  const [fromV, setFromV] = useState(1)
  const [toV, setToV] = useState(1)
  const [diffResult, setDiffResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadVersions = async (pid) => {
    if (!pid) {
      setVersions([])
      setProject(null)
      return
    }
    const [proj, list] = await Promise.all([projectsAPI.get(pid), versionsAPI.list(pid)])
    setProject(proj)
    setVersions(list)
    if (list.length >= 2) {
      setFromV(list[0].version_number)
      setToV(list[list.length - 1].version_number)
    } else if (list.length === 1) {
      setFromV(list[0].version_number)
      setToV(list[0].version_number)
    }
  }

  useEffect(() => {
    setLoading(true)
    projectsAPI
      .list({ include_archived: false })
      .then(async (list) => {
        setProjects(list)
        const activeId = routeProjectId || selectedId || list[0]?.id || ''
        setSelectedId(activeId)
        if (activeId) await loadVersions(activeId)
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [routeProjectId])

  useEffect(() => {
    if (selectedId && versions.length > 0 && fromV && toV) {
      versionsAPI
        .compareTwo(selectedId, fromV, toV)
        .then(setDiffResult)
        .catch(() => setDiffResult(null))
    } else {
      setDiffResult(null)
    }
  }, [selectedId, versions.length, fromV, toV])

  useAutoRefreshOnFocus(() => {
    if (selectedId) loadVersions(selectedId).catch(() => {})
  }, [selectedId])

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-9 w-9 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          {routeProjectId && (
            <Link to={`/projects/${routeProjectId}`} className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to {project?.name || 'Project'}
            </Link>
          )}
          <h1 className="mt-1 text-2xl font-bold text-slate-900">Scope History &amp; Version Control</h1>
          <p className="text-sm text-slate-500">
            Immutable audit history of agreed project scope versions, budget/deadline updates, and decision records.
          </p>
        </div>
        {selectedId && (
          <Link to={`/projects/${selectedId}/comparison`} className="btn-secondary text-xs">
            Original vs Updated Comparison
          </Link>
        )}
      </div>

      {!routeProjectId && (
        <ProjectSelectorBar
          projects={projects}
          selectedId={selectedId}
          onChange={async (pid) => {
            setSelectedId(pid)
            setLoading(true)
            try {
              await loadVersions(pid)
            } finally {
              setLoading(false)
            }
          }}
          emptyActionTo={isFreelancer ? '/freelancer/requests' : '/find-freelancers'}
          emptyActionLabel={isFreelancer ? 'Review Incoming Requests' : 'Find Freelancers'}
        />
      )}

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {selectedId && versions.length === 0 ? (
        <EmptyState
          icon={Layers}
          title="No scope versions recorded yet"
          description="Save an initial project brief to create v1.0, then approve feature proposals to track subsequent versions."
        />
      ) : selectedId && versions.length > 0 ? (
        <>
          <div className="saas-card p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <GitBranch className="h-4 w-4 text-electric-600" />
                <h2 className="text-base font-bold text-slate-900">Compare Versions</h2>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <select
                  value={fromV}
                  onChange={(e) => setFromV(Number(e.target.value))}
                  className="input-field py-1.5 w-44"
                >
                  {versions.map((v) => (
                    <option key={v.id} value={v.version_number}>
                      {v.version_label} ({v.feature_name})
                    </option>
                  ))}
                </select>
                <ArrowRight className="h-4 w-4 text-slate-400 shrink-0" />
                <select
                  value={toV}
                  onChange={(e) => setToV(Number(e.target.value))}
                  className="input-field py-1.5 w-44"
                >
                  {versions.map((v) => (
                    <option key={v.id} value={v.version_number}>
                      {v.version_label} ({v.feature_name})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {diffResult && (
              <div className="grid md:grid-cols-3 gap-4 rounded-xl bg-slate-50 p-4 text-xs">
                <div>
                  <div className="font-bold text-slate-700 mb-1">Budget &amp; Time Delta</div>
                  <p className="text-slate-600">
                    Budget Change:{' '}
                    <strong className="text-electric-600">
                      {diffResult.diff.budget_delta >= 0 ? '+' : ''}
                      {formatCurrency(diffResult.diff.budget_delta, diffResult.currency)}
                    </strong>
                  </p>
                  <p className="text-slate-600">
                    Duration Change:{' '}
                    <strong className="text-cyanbrand-600">
                      {diffResult.diff.duration_days_delta >= 0 ? '+' : ''}
                      {diffResult.diff.duration_days_delta} day(s)
                    </strong>
                  </p>
                </div>
                <div>
                  <div className="font-bold text-slate-700 mb-1">Added Requirements</div>
                  {diffResult.diff.added_requirements.length === 0 ? (
                    <p className="text-slate-400">None between these versions.</p>
                  ) : (
                    <ul className="space-y-1 text-emerald-700">
                      {diffResult.diff.added_requirements.map((r, i) => (
                        <li key={i}>+ {r}</li>
                      ))}
                    </ul>
                  )}
                </div>
                <div>
                  <div className="font-bold text-slate-700 mb-1">Added Deliverables</div>
                  {diffResult.diff.added_deliverables.length === 0 ? (
                    <p className="text-slate-400">None between these versions.</p>
                  ) : (
                    <ul className="space-y-1 text-electric-700">
                      {diffResult.diff.added_deliverables.map((d, i) => (
                        <li key={i}>+ {d}</li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            )}
          </div>

          <div className="space-y-4">
            {versions.map((v) => (
              <div key={v.id} className="saas-card p-5">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3 mb-3">
                  <div className="flex items-center gap-2.5">
                    <span className="rounded-lg bg-navy-900 px-2.5 py-1 text-xs font-bold text-white">
                      {v.version_label}
                    </span>
                    <h3 className="text-base font-bold text-slate-900">{v.feature_name}</h3>
                  </div>
                  <span className="text-xs text-slate-400">{formatDateTime(v.decision_date)}</span>
                </div>

                <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                  <div>
                    <span className="text-slate-400">Proposed By:</span>
                    <div className="font-semibold text-slate-800">{v.freelancer_name}</div>
                  </div>
                  <div>
                    <span className="text-slate-400">Approved / Signed Off By:</span>
                    <div className="font-semibold text-slate-800">{v.client_name}</div>
                  </div>
                  <div>
                    <span className="text-slate-400">Budget Change:</span>
                    <div className="font-semibold text-slate-800">
                      {formatCurrency(v.budget_before, project?.currency)} →{' '}
                      {formatCurrency(v.budget_after, project?.currency)}
                    </div>
                  </div>
                  <div>
                    <span className="text-slate-400">Deadline Change:</span>
                    <div className="font-semibold text-slate-800">
                      {formatDate(v.deadline_before)} → {formatDate(v.deadline_after)} ({v.duration_days_after}d)
                    </div>
                  </div>
                </div>

                {v.comments && (
                  <p className="mt-3 rounded-xl bg-slate-50 px-3.5 py-2 text-xs text-slate-600">
                    <strong>Notes / Comments:</strong> {v.comments}
                  </p>
                )}
              </div>
            ))}
          </div>
        </>
      ) : null}
    </div>
  )
}
