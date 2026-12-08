import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  BrainCircuit,
  CheckCircle2,
  CheckSquare,
  ClipboardList,
  FileCheck2,
  GitCompare,
  History,
  Layers,
  Lightbulb,
  MessageCircleQuestion,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useAutoRefreshOnFocus } from '../hooks/useAutoRefreshOnFocus'
import { projectsAPI } from '../services/api'
import StatusBadge from '../components/common/StatusBadge'
import { extractErrorMessage, formatCurrency, formatDate } from '../utils/formatters'

export default function ProjectDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const [project, setProject] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    projectsAPI
      .get(id)
      .then(setProject)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [id])

  useAutoRefreshOnFocus(() => {
    projectsAPI.get(id).then(setProject).catch(() => {})
  }, [id])

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-9 w-9 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
      </div>
    )
  }

  if (error || !project) {
    return (
      <div className="saas-card p-8 text-center">
        <p className="text-sm font-semibold text-rose-600">{error || 'Project not found.'}</p>
        <Link to="/projects" className="btn-secondary mt-4">
          Back to Projects
        </Link>
      </div>
    )
  }

  const isFreelancer = String(user?.role || '').trim().toLowerCase() === 'freelancer'
  const progressPct =
    project.deliverables_total > 0
      ? Math.round((project.deliverables_completed / project.deliverables_total) * 100)
      : 0

  const lifecycleSteps = [
    { label: 'Request Accepted', done: true },
    { label: 'AI Brief Saved', done: project.has_brief },
    { label: 'Scope Shared', done: project.initial_scope_status !== 'not_shared' },
    { label: 'Initial Scope Agreed', done: project.initial_scope_status === 'approved' },
    { label: 'Development Active', done: project.status === 'active' || project.status === 'completed' },
  ]

  const modules = [
    {
      to: `/projects/${id}/requirements`,
      title: 'AI Requirement Analysis & Memory',
      desc: isFreelancer
        ? 'Classify confirmed/unclear/missing requirements, detect ambiguities & track memory.'
        : 'Inspect classified project requirements, ambiguities & conversation memory.',
      icon: BrainCircuit,
      accent: 'bg-electric-50 text-electric-600',
    },
    ...(isFreelancer
      ? [
          {
            to: `/projects/${id}/brief-generator`,
            title: 'AI Brief Generator',
            desc: 'Analyze the client request into confirmed, unclear & missing requirements.',
            icon: Sparkles,
            accent: 'bg-electric-50 text-electric-600',
          },
        ]
      : []),
    {
      to: `/projects/${id}/brief`,
      title: isFreelancer ? 'Project Workspace & Brief' : 'Project Brief & Initial Scope',
      desc: isFreelancer
        ? 'Edit brief sections, share initial scope for client sign-off, and export PDF.'
        : 'Review finalized project brief, approve initial scope, or export PDF.',
      icon: FileCheck2,
      accent: 'bg-navy-900 text-white',
    },
    {
      to: `/projects/${id}/clarifications`,
      title: 'Clarification Questions',
      desc: isFreelancer
        ? `Send questions to client & apply answers to brief (${project.pending_clarifications_count} pending).`
        : `Answer freelancer questions to clarify requirements (${project.pending_clarifications_count} pending).`,
      icon: MessageCircleQuestion,
      accent: 'bg-cyanbrand-50 text-cyanbrand-600',
    },
    ...(isFreelancer
      ? [
          {
            to: `/projects/${id}/deliverables`,
            title: 'Deliverables Checklist',
            desc: `Track deliverables completion (${project.deliverables_completed}/${project.deliverables_total}).`,
            icon: CheckSquare,
            accent: 'bg-emerald-50 text-emerald-600',
          },
          {
            to: `/projects/${id}/suggestions`,
            title: 'AI Suggestions & Budget Estimator',
            desc: 'Independent 16-parameter effort, cost & timeline estimation plus optional ideas.',
            icon: Lightbulb,
            accent: 'bg-amber-50 text-amber-600',
          },
          {
            to: `/projects/${id}/proposals`,
            title: 'Feature Proposals & Impact',
            desc: 'Propose additional features with editable cost/deadline estimates.',
            icon: ClipboardList,
            accent: 'bg-electric-50 text-electric-600',
          },
        ]
      : [
          {
            to: `/projects/${id}/portal`,
            title: 'Feature Approvals',
            desc: `Approve, reject, or request modifications (${project.pending_proposals_count} pending).`,
            icon: ShieldCheck,
            accent: 'bg-cyanbrand-50 text-cyanbrand-600',
          },
        ]),
    {
      to: `/projects/${id}/scope-changes`,
      title: isFreelancer ? 'AI Scope Change Detector' : 'Request Additional Feature',
      desc: isFreelancer
        ? 'Compare new client requests against approved v1.0 scope & create proposals.'
        : 'Request new features and preview AI time/cost impact before approval.',
      icon: GitCompare,
      accent: 'bg-amber-50 text-amber-600',
    },
    {
      to: `/projects/${id}/comparison`,
      title: 'Original vs Updated Brief',
      desc: 'Compare client-agreed v1.0 baseline against current scope & rejected proposals.',
      icon: GitCompare,
      accent: 'bg-emerald-50 text-emerald-600',
    },
    {
      to: `/projects/${id}/versions`,
      title: 'Scope Version History',
      desc: 'Inspect and compare every scope version over time.',
      icon: Layers,
      accent: 'bg-slate-100 text-slate-700',
    },
    {
      to: `/projects/${id}/audit`,
      title: 'Approval Audit Trail',
      desc: 'Complete chronological log of requests, clarifications & approvals.',
      icon: History,
      accent: 'bg-slate-100 text-slate-700',
    },
  ]

  return (
    <div className="space-y-6">
      <Link to="/projects" className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Projects
      </Link>

      {/* Project Header Card */}
      <div className="saas-card p-6 space-y-5">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-2xl font-bold text-slate-900">{project.name}</h1>
              <StatusBadge status={project.status} />
              <StatusBadge status={project.initial_scope_status || 'not_shared'} />
              <span className="rounded-lg bg-navy-900 px-2.5 py-0.5 text-xs font-bold text-white">
                {project.current_version > 0 ? `Version ${project.current_version}` : 'Draft (Unapproved)'}
              </span>
            </div>
            <p className="mt-2 text-sm text-slate-600 max-w-2xl">{project.description}</p>
            <p className="mt-2 text-xs text-slate-500">
              Client: <strong className="text-slate-800">{project.client_name}</strong> ({project.client_email}) · Freelancer:{' '}
              <strong className="text-slate-800">{project.freelancer_name}</strong>
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 shrink-0">
            <div className="rounded-xl bg-slate-50 border border-slate-200/80 px-4 py-3">
              <div className="text-[11px] font-medium text-slate-500">Official Budget</div>
              <div className="mt-1 text-lg font-extrabold text-slate-900">
                {formatCurrency(project.budget, project.currency)}
              </div>
              {project.budget !== project.original_budget && (
                <div className="text-[10px] text-slate-400">
                  Original: {formatCurrency(project.original_budget, project.currency)}
                </div>
              )}
            </div>

            <div className="rounded-xl bg-slate-50 border border-slate-200/80 px-4 py-3">
              <div className="text-[11px] font-medium text-slate-500">Official Deadline</div>
              <div className="mt-1 text-sm font-bold text-slate-900">{formatDate(project.deadline)}</div>
              <div className="text-[11px] text-slate-500">
                {project.duration_days} days total
              </div>
            </div>

            <div className="rounded-xl bg-slate-50 border border-slate-200/80 px-4 py-3 col-span-2 sm:col-span-1">
              <div className="text-[11px] font-medium text-slate-500">Deliverables</div>
              <div className="mt-1 text-lg font-extrabold text-slate-900">
                {project.deliverables_completed}/{project.deliverables_total}
              </div>
              <div className="mt-1.5 h-1.5 w-full rounded-full bg-slate-200 overflow-hidden">
                <div className="h-full bg-electric-600 rounded-full" style={{ width: `${progressPct}%` }} />
              </div>
            </div>
          </div>
        </div>

        {/* Lifecycle Stepper */}
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 pt-3 border-t border-slate-100">
          {lifecycleSteps.map((step, i) => (
            <div
              key={step.label}
              className={`flex items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold ${
                step.done ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-50 text-slate-400'
              }`}
            >
              <CheckCircle2 className={`h-4 w-4 shrink-0 ${step.done ? 'text-emerald-600' : 'text-slate-300'}`} />
              <span>
                {i + 1}. {step.label}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Workflow Modules Grid */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {modules.map((m) => {
          const Icon = m.icon
          return (
            <Link
              key={m.to}
              to={m.to}
              className="saas-card p-5 flex items-start gap-4 hover:border-electric-400 hover:shadow-elevated transition group"
            >
              <div className={`flex h-11 w-11 items-center justify-center rounded-xl shrink-0 ${m.accent}`}>
                <Icon className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-slate-900 group-hover:text-electric-600 transition">
                  {m.title}
                </h3>
                <p className="mt-1 text-xs text-slate-500 leading-relaxed">{m.desc}</p>
              </div>
            </Link>
          )
        })}
      </div>
    </div>
  )
}
