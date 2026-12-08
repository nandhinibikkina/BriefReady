import React from 'react'

const STATUS_STYLES = {
  // Project statuses
  brief_pending: 'bg-slate-100 text-slate-700 border-slate-200',
  scope_review: 'bg-amber-50 text-amber-700 border-amber-200',
  planning: 'bg-slate-100 text-slate-700 border-slate-200',
  active: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  on_hold: 'bg-amber-50 text-amber-700 border-amber-200',
  completed: 'bg-electric-50 text-electric-700 border-electric-200',
  archived: 'bg-slate-100 text-slate-500 border-slate-200',
  // Request statuses
  pending: 'bg-amber-50 text-amber-700 border-amber-200',
  accepted: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  // Initial scope agreement
  not_shared: 'bg-slate-100 text-slate-600 border-slate-200',
  pending_client_approval: 'bg-amber-50 text-amber-700 border-amber-200',
  revision_requested: 'bg-rose-50 text-rose-700 border-rose-200',
  // Clarifications & Deliverables
  in_progress: 'bg-electric-50 text-electric-700 border-electric-200',
  needs_freelancer_clarification: 'bg-rose-50 text-rose-700 border-rose-200',
  answered: 'bg-cyanbrand-50 text-cyanbrand-600 border-cyanbrand-100',
  applied_to_brief: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  // Proposal statuses
  draft: 'bg-slate-100 text-slate-600 border-slate-200',
  pending_approval: 'bg-amber-50 text-amber-700 border-amber-200',
  approved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  rejected: 'bg-rose-50 text-rose-700 border-rose-200',
  modification_requested: 'bg-cyanbrand-50 text-cyanbrand-600 border-cyanbrand-100',
  // Availability
  available: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  part_time: 'bg-cyanbrand-50 text-cyanbrand-600 border-cyanbrand-100',
  busy: 'bg-amber-50 text-amber-700 border-amber-200',
  unavailable: 'bg-slate-100 text-slate-500 border-slate-200',
  // Impact levels
  Low: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Medium: 'bg-amber-50 text-amber-700 border-amber-200',
  High: 'bg-rose-50 text-rose-700 border-rose-200',
  low: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  medium: 'bg-amber-50 text-amber-700 border-amber-200',
  high: 'bg-rose-50 text-rose-700 border-rose-200',
  // Requirement classifications
  Confirmed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Unclear: 'bg-amber-50 text-amber-700 border-amber-200',
  Missing: 'bg-rose-50 text-rose-700 border-rose-200',
  'Needs Client Confirmation': 'bg-cyanbrand-50 text-cyanbrand-600 border-cyanbrand-100',
  // Scope change detection
  analyzed: 'bg-electric-50 text-electric-700 border-electric-200',
  already_included: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  partially_included: 'bg-amber-50 text-amber-700 border-amber-200',
  new_out_of_scope: 'bg-rose-50 text-rose-700 border-rose-200',
}

const LABELS = {
  brief_pending: 'Brief Preparation',
  scope_review: 'Scope Review',
  planning: 'Planning',
  active: 'In Development',
  on_hold: 'On Hold',
  completed: 'Completed',
  archived: 'Archived',
  pending: 'Pending',
  accepted: 'Accepted',
  not_shared: 'Not Shared Yet',
  pending_client_approval: 'Awaiting Client Sign-Off',
  revision_requested: 'Revision Requested',
  in_progress: 'In Progress',
  needs_freelancer_clarification: 'Needs Clarification',
  answered: 'Answered',
  applied_to_brief: 'Applied to Brief',
  draft: 'Draft',
  pending_approval: 'Pending Approval',
  approved: 'Approved',
  rejected: 'Rejected',
  modification_requested: 'Modification Requested',
  available: 'Available',
  part_time: 'Part-Time',
  busy: 'Busy',
  unavailable: 'Unavailable',
  analyzed: 'Analyzed (Not Proposed)',
  already_included: 'Already Included',
  partially_included: 'Partially Included',
  new_out_of_scope: 'New (Out of Scope)',
}

export default function StatusBadge({ status, className = '' }) {
  const style = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 border-slate-200'
  const label = LABELS[status] || status
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style} ${className}`}
    >
      {label}
    </span>
  )
}
