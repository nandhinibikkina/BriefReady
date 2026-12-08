import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, CheckCircle2, GitCompare, PlusCircle, Sparkles, XCircle } from 'lucide-react'
import { versionsAPI } from '../services/api'
import EmptyState from '../components/common/EmptyState'
import { extractErrorMessage, formatCurrency, formatDate, formatDateTime } from '../utils/formatters'

export default function ScopeComparisonPage() {
  const { id } = useParams()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    versionsAPI
      .comparison(id)
      .then(setData)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-9 w-9 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
      </div>
    )
  }

  if (error) {
    return <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
  }

  if (!data?.has_brief) {
    return (
      <div className="space-y-4">
        <Link to={`/projects/${id}`} className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Project
        </Link>
        <EmptyState
          icon={GitCompare}
          title="No brief baseline to compare yet"
          description="Save an initial project brief (v1.0) first so BriefReady can track all approved scope changes against it."
        />
      </div>
    )
  }

  const { original, current, diff, currency, project_name } = data
  const addedReqSet = new Set(diff.added_requirements || [])

  return (
    <div className="space-y-6">
      <div>
        <Link to={`/projects/${id}`} className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to {project_name}
        </Link>
        <h1 className="mt-1 text-2xl font-bold text-slate-900">Original vs Updated Brief Comparison</h1>
        <p className="text-sm text-slate-500">
          Side-by-side comparison of the original project scope (v1.0) against current official scope, including approved and rejected proposals.
        </p>
      </div>

      {/* Budget & Deadline Delta Cards */}
      <div className="grid sm:grid-cols-3 gap-4">
        <div className="saas-card p-5">
          <div className="text-xs font-semibold text-slate-500">Budget Evolution</div>
          <div className="mt-2 flex items-center gap-2 text-sm">
            <span className="text-slate-500">{formatCurrency(original.budget, currency)}</span>
            <ArrowRight className="h-4 w-4 text-slate-400" />
            <span className="text-lg font-extrabold text-slate-900">{formatCurrency(current.budget, currency)}</span>
          </div>
          <p className="mt-1 text-xs font-semibold text-electric-600">
            {diff.budget_delta >= 0 ? `+${formatCurrency(diff.budget_delta, currency)}` : formatCurrency(diff.budget_delta, currency)} total approved change
          </p>
        </div>

        <div className="saas-card p-5">
          <div className="text-xs font-semibold text-slate-500">Timeline &amp; Deadline</div>
          <div className="mt-2 flex items-center gap-2 text-sm">
            <span className="text-slate-500">{original.duration_days} days</span>
            <ArrowRight className="h-4 w-4 text-slate-400" />
            <span className="text-lg font-extrabold text-slate-900">{current.duration_days} days</span>
          </div>
          <p className="mt-1 text-xs font-semibold text-cyanbrand-600">
            +{diff.duration_days_delta} day(s) · Due {formatDate(current.deadline)}
          </p>
        </div>

        <div className="saas-card p-5">
          <div className="text-xs font-semibold text-slate-500">Feature Proposal Outcomes</div>
          <div className="mt-2 text-2xl font-extrabold text-slate-900">
            {diff.newly_added_features?.length || 0} Approved
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {diff.rejected_proposals?.length || 0} rejected · +{diff.new_deliverables?.length || 0} new deliverable(s)
          </p>
        </div>
      </div>

      {/* Side-by-Side Requirements */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="saas-card p-6">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3 mb-4">
            <h2 className="text-base font-bold text-slate-900">Original Scope (Version 1 Baseline)</h2>
            <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600">
              {original.confirmed_requirements.length} items
            </span>
          </div>
          <ul className="space-y-2 text-xs">
            {original.confirmed_requirements.map((req, idx) => (
              <li key={idx} className="rounded-xl border border-slate-200/70 bg-slate-50 px-3.5 py-2.5 text-slate-700">
                {req}
              </li>
            ))}
          </ul>
        </div>

        <div className="saas-card p-6 border-electric-200">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3 mb-4">
            <h2 className="text-base font-bold text-slate-900">
              Updated Official Scope ({data.current_version > 0 ? `Version ${data.current_version}` : 'Draft'})
            </h2>
            <span className="rounded-md bg-electric-50 px-2 py-0.5 text-xs font-semibold text-electric-700">
              {current.confirmed_requirements.length} items
            </span>
          </div>
          <ul className="space-y-2 text-xs">
            {current.confirmed_requirements.map((req, idx) => {
              const isAdded = addedReqSet.has(req)
              return (
                <li
                  key={idx}
                  className={`flex items-start justify-between gap-2 rounded-xl border px-3.5 py-2.5 ${
                    isAdded
                      ? 'border-emerald-200 bg-emerald-50/70 text-emerald-900 font-medium'
                      : 'border-slate-200/70 bg-white text-slate-700'
                  }`}
                >
                  <span>{req}</span>
                  {isAdded && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-bold text-white shrink-0">
                      <PlusCircle className="h-3 w-3" /> ADDED
                    </span>
                  )}
                </li>
              )
            })}
          </ul>
        </div>
      </div>

      {/* Approved vs Rejected Proposals & New Deliverables */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="saas-card p-6">
          <h2 className="text-base font-bold text-slate-900 mb-3 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-emerald-600" />
            Approved Feature Proposals
          </h2>
          {!diff.newly_added_features?.length ? (
            <p className="text-xs text-slate-400">No additional features approved yet.</p>
          ) : (
            <div className="space-y-3">
              {diff.newly_added_features.map((f) => (
                <div key={f.id} className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-3.5 text-xs space-y-1">
                  <div className="flex items-center justify-between font-bold text-slate-900">
                    <span>{f.title}</span>
                    <span className="text-emerald-700">
                      +{formatCurrency(f.estimated_cost, currency)} · +{f.estimated_days}d
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500">
                    Proposed by {f.proposed_by_name} · Approved by {f.decided_by_name} ({formatDateTime(f.decided_at)})
                  </p>
                  {f.client_comments && <p className="text-slate-600 italic">&ldquo;{f.client_comments}&rdquo;</p>}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="saas-card p-6">
          <h2 className="text-base font-bold text-slate-900 mb-3 flex items-center gap-2">
            <XCircle className="h-4 w-4 text-rose-600" />
            Rejected Proposals (Excluded)
          </h2>
          {!diff.rejected_proposals?.length ? (
            <p className="text-xs text-slate-400">No rejected proposals.</p>
          ) : (
            <div className="space-y-3">
              {diff.rejected_proposals.map((f) => (
                <div key={f.id} className="rounded-xl border border-rose-200 bg-rose-50/40 p-3.5 text-xs space-y-1">
                  <div className="flex items-center justify-between font-bold text-slate-900">
                    <span>{f.title}</span>
                    <span className="text-rose-700">
                      {formatCurrency(f.estimated_cost, currency)} · {f.estimated_days}d
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500">
                    Proposed by {f.proposed_by_name} · Rejected by {f.decided_by_name} ({formatDateTime(f.decided_at)})
                  </p>
                  {f.client_comments && <p className="text-slate-600 italic">&ldquo;{f.client_comments}&rdquo;</p>}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="saas-card p-6">
          <h2 className="text-base font-bold text-slate-900 mb-3 flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-cyanbrand-600" />
            New Deliverables Added After v1.0
          </h2>
          {!diff.new_deliverables?.length ? (
            <p className="text-xs text-slate-400">No new deliverables added beyond initial brief.</p>
          ) : (
            <ul className="space-y-2 text-xs">
              {diff.new_deliverables.map((d) => (
                <li
                  key={d.id}
                  className="flex items-center justify-between rounded-xl border border-cyanbrand-100 bg-cyanbrand-50/50 px-3.5 py-2.5"
                >
                  <div>
                    <div className="font-bold text-slate-900">{d.title}</div>
                    {d.description && <div className="text-slate-600">{d.description}</div>}
                  </div>
                  <span className="rounded-md bg-white px-2 py-0.5 text-[10px] font-bold text-cyanbrand-600 border border-cyanbrand-100">
                    v1.{Math.max((d.version_added || 2) - 1, 1)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  )
}
