import React from 'react'
import { Link } from 'react-router-dom'
import { FolderKanban } from 'lucide-react'
import StatusBadge from './StatusBadge'

export default function ProjectSelectorBar({ projects, selectedId, onChange, emptyActionTo, emptyActionLabel }) {
  if (!projects || projects.length === 0) {
    return (
      <div className="saas-card p-6 text-center">
        <FolderKanban className="mx-auto h-8 w-8 text-slate-400" />
        <h3 className="mt-2 text-sm font-bold text-slate-900">No assigned projects available yet</h3>
        <p className="mt-1 text-xs text-slate-500">
          Projects appear here once a client request is accepted by a freelancer.
        </p>
        {emptyActionTo && (
          <Link to={emptyActionTo} className="btn-primary mt-4 text-xs">
            {emptyActionLabel}
          </Link>
        )}
      </div>
    )
  }

  const current = projects.find((p) => p.id === selectedId) || projects[0]

  return (
    <div className="saas-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <div className="flex items-center gap-3">
        <span className="text-xs font-bold uppercase tracking-wider text-slate-500">Project:</span>
        <select
          value={current?.id || ''}
          onChange={(e) => onChange(e.target.value)}
          className="input-field py-2 text-xs sm:w-80"
        >
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} ({p.client_name} ↔ {p.freelancer_name})
            </option>
          ))}
        </select>
      </div>
      {current && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <StatusBadge status={current.status} />
          <Link to={`/projects/${current.id}`} className="font-semibold text-electric-600 hover:underline">
            Open Project Overview →
          </Link>
        </div>
      )}
    </div>
  )
}
