import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, History } from 'lucide-react'
import { activityAPI } from '../services/api'
import EmptyState from '../components/common/EmptyState'
import { extractErrorMessage, formatDateTime } from '../utils/formatters'

export default function AuditTrailPage() {
  const { id } = useParams()
  const [logs, setLogs] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const req = id ? activityAPI.listByProject(id) : activityAPI.listAll()
    req
      .then(setLogs)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [id])

  return (
    <div className="space-y-6">
      <div>
        {id && (
          <Link to={`/projects/${id}`} className="mb-1 inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-slate-900">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Project
          </Link>
        )}
        <h1 className="text-2xl font-bold text-slate-900">Approval Audit Trail</h1>
        <p className="text-sm text-slate-500">
          Complete immutable record of project creation, brief edits, proposals, client decisions, and scope updates.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {loading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
        </div>
      ) : logs.length === 0 ? (
        <EmptyState
          icon={History}
          title="No audit events recorded yet"
          description="Every important action across your projects will be logged here with actor, role, and timestamp."
        />
      ) : (
        <div className="saas-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase">
                <tr>
                  <th className="px-4 py-3 font-semibold">Timestamp</th>
                  <th className="px-4 py-3 font-semibold">Action</th>
                  <th className="px-4 py-3 font-semibold">Project</th>
                  <th className="px-4 py-3 font-semibold">Actor</th>
                  <th className="px-4 py-3 font-semibold">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/60">
                    <td className="px-4 py-3 text-slate-500 whitespace-nowrap">{formatDateTime(log.created_at)}</td>
                    <td className="px-4 py-3">
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                        {log.action}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-semibold text-electric-600">
                      <Link to={`/projects/${log.project_id}`} className="hover:underline">
                        {log.project_name}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {log.actor_name}{' '}
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] uppercase text-slate-500">
                        {log.actor_role}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{log.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
