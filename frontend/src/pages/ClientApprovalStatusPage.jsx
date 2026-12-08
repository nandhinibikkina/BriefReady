import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, ShieldCheck } from 'lucide-react'
import { projectsAPI, proposalsAPI } from '../services/api'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import { extractErrorMessage, formatCurrency, formatDateTime } from '../utils/formatters'

export default function ClientApprovalStatusPage() {
  const [projects, setProjects] = useState([])
  const [proposals, setProposals] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([projectsAPI.list({ include_archived: false }), proposalsAPI.listAll()])
      .then(([projList, propList]) => {
        setProjects(projList)
        setProposals(propList)
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Client Approval Status</h1>
        <p className="text-sm text-slate-500">
          Track client sign-off for Initial Project Scope Agreements and ongoing Feature Proposals.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {loading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
        </div>
      ) : (
        <>
          {/* Initial Scope Agreements */}
          <div className="saas-card p-6">
            <h2 className="text-base font-bold text-slate-900 mb-4">Initial Scope Agreement Status</h2>
            {projects.length === 0 ? (
              <p className="text-xs text-slate-400">No active projects yet.</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {projects.map((p) => (
                  <div key={p.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-3 text-xs">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-bold text-slate-900">{p.name}</span>
                        <StatusBadge status={p.initial_scope_status || 'not_shared'} />
                      </div>
                      <p className="mt-0.5 text-slate-500">
                        Client: {p.client_name} · Budget: {formatCurrency(p.budget, p.currency)}
                        {p.initial_scope_comments ? ` · Note: "${p.initial_scope_comments}"` : ''}
                      </p>
                    </div>
                    <Link to={`/projects/${p.id}/brief`} className="font-semibold text-electric-600 hover:underline inline-flex items-center gap-1">
                      Open Brief Workspace <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Feature Proposal Decisions */}
          <div className="saas-card p-6">
            <h2 className="text-base font-bold text-slate-900 mb-4">Feature Proposal Client Decisions</h2>
            {proposals.length === 0 ? (
              <EmptyState
                icon={ShieldCheck}
                title="No feature proposals submitted yet"
                description="Create and submit a feature proposal to track client approvals here."
              />
            ) : (
              <div className="divide-y divide-slate-100">
                {proposals.map((pr) => (
                  <div key={pr.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-3 text-xs">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-bold text-slate-900">{pr.title}</span>
                        <StatusBadge status={pr.status} />
                      </div>
                      <p className="mt-0.5 text-slate-500">
                        Project: {pr.project_name} · +{formatCurrency(pr.estimated_cost, pr.impact_analysis?.currency)} · +{pr.estimated_days}d
                        {pr.decided_at ? ` · Decided ${formatDateTime(pr.decided_at)}` : ''}
                      </p>
                      {pr.client_comments && (
                        <p className="mt-1 text-slate-700 italic">&ldquo;{pr.client_comments}&rdquo;</p>
                      )}
                    </div>
                    <Link to={`/projects/${pr.project_id}/proposals`} className="font-semibold text-electric-600 hover:underline shrink-0">
                      View Proposal →
                    </Link>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
