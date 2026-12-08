import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Download, Paperclip, Send, Users } from 'lucide-react'
import { projectRequestsAPI } from '../services/api'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import { extractErrorMessage, formatCurrency, formatDate, formatDateTime } from '../utils/formatters'

export default function ClientRequestsPage() {
  const [requests, setRequests] = useState([])
  const [statusFilter, setStatusFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async () => {
    setLoading(true)
    try {
      const list = await projectRequestsAPI.list()
      setRequests(list)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleDownload = async (reqId, att) => {
    try {
      const blob = await projectRequestsAPI.downloadAttachment(reqId, att.id)
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = att.filename
      a.click()
      window.URL.revokeObjectURL(url)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const filtered = requests.filter((r) => statusFilter === 'all' || r.status === statusFilter)

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Project Requests</h1>
          <p className="text-sm text-slate-500">
            Track requests you sent to freelancers and open workspaces once accepted.
          </p>
        </div>
        <Link to="/find-freelancers" className="btn-primary">
          <Users className="h-4 w-4" />
          Find Freelancers
        </Link>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      <div className="flex flex-wrap gap-2">
        {['all', 'pending', 'accepted', 'rejected'].map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
              statusFilter === st
                ? 'bg-navy-900 text-white'
                : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'
            }`}
          >
            {st.charAt(0).toUpperCase() + st.slice(1)} (
            {st === 'all' ? requests.length : requests.filter((r) => r.status === st).length})
          </button>
        ))}
      </div>

      {loading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={Send}
          title="No project requests yet"
          description="Browse registered freelancers and send a detailed project request to kick off collaboration."
          action={
            <Link to="/find-freelancers" className="btn-primary">
              Browse Freelancers
            </Link>
          }
        />
      ) : (
        <div className="space-y-4">
          {filtered.map((r) => (
            <div key={r.id} className="saas-card p-6 space-y-4">
              <div className="flex flex-col md:flex-row md:items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <h2 className="text-lg font-bold text-slate-900">{r.project_title}</h2>
                    <StatusBadge status={r.status} />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Sent to <strong className="text-slate-800">{r.freelancer_name}</strong> ({r.freelancer_email}) ·{' '}
                    {formatDateTime(r.created_at)}
                  </p>
                </div>

                <div className="flex items-center gap-3">
                  <div className="text-right text-xs">
                    <div className="font-bold text-slate-900">
                      {formatCurrency(
                        r.current_project_budget != null ? r.current_project_budget : r.budget,
                        r.currency
                      )}
                    </div>
                    {r.current_project_budget != null && r.current_project_budget !== r.budget && (
                      <div className="text-[11px] text-slate-400">
                        Initial: {formatCurrency(r.budget, r.currency)}
                      </div>
                    )}
                    <div className="text-slate-500">
                      Due {formatDate(r.current_project_deadline || r.expected_deadline)}
                    </div>
                  </div>
                  {r.status === 'accepted' && r.project_id && (
                    <Link to={`/projects/${r.project_id}`} className="btn-primary text-xs py-2">
                      Open Project
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  )}
                </div>
              </div>

              <div className="grid md:grid-cols-2 gap-4 text-xs">
                <div className="rounded-xl bg-slate-50 p-3.5">
                  <div className="font-bold text-slate-700 mb-1">Description</div>
                  <p className="text-slate-600">{r.project_description}</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3.5">
                  <div className="font-bold text-slate-700 mb-1">Detailed Requirements</div>
                  <p className="text-slate-600 whitespace-pre-wrap">{r.detailed_requirements}</p>
                </div>
              </div>

              {(r.required_skills?.length > 0 || r.expected_deliverables?.length > 0) && (
                <div className="flex flex-wrap gap-4 text-xs">
                  {r.required_skills?.length > 0 && (
                    <div>
                      <span className="font-bold text-slate-700">Skills: </span>
                      <span className="text-slate-600">{r.required_skills.join(', ')}</span>
                    </div>
                  )}
                  {r.expected_deliverables?.length > 0 && (
                    <div>
                      <span className="font-bold text-slate-700">Expected Deliverables: </span>
                      <span className="text-slate-600">{r.expected_deliverables.join(' · ')}</span>
                    </div>
                  )}
                </div>
              )}

              {r.attachments?.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {r.attachments.map((att) => (
                    <button
                      key={att.id}
                      type="button"
                      onClick={() => handleDownload(r.id, att)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Paperclip className="h-3.5 w-3.5 text-electric-600" />
                      {att.filename}
                      <Download className="h-3 w-3 text-slate-400" />
                    </button>
                  ))}
                </div>
              )}

              {r.status === 'rejected' && r.rejection_reason && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700">
                  <strong>Freelancer Response:</strong> {r.rejection_reason}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
