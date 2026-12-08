import React, { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  Bell,
  CheckCircle2,
  Clock,
  FolderKanban,
  Inbox,
  MessageCircleQuestion,
  Send,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useAuth } from '../context/AuthContext'
import { useAutoRefreshOnFocus } from '../hooks/useAutoRefreshOnFocus'
import { dashboardAPI } from '../services/api'
import StatusBadge from '../components/common/StatusBadge'
import { extractErrorMessage, formatCurrency, formatDate, formatDateTime } from '../utils/formatters'

const PIE_COLORS = ['#2563eb', '#10b981', '#f59e0b', '#06b6d4', '#94a3b8']

export default function DashboardPage() {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadStats = useCallback((showSpinner = false) => {
    if (showSpinner) setLoading(true)
    dashboardAPI
      .getStats()
      .then((res) => {
        setData(res)
        setError('')
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    loadStats(true)
  }, [loadStats])

  useAutoRefreshOnFocus(() => loadStats(false), [loadStats])

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-9 w-9 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
      </div>
    )
  }

  const kpis = data?.kpis || {}
  const charts = data?.charts || {}
  const isFreelancer = String(user?.role || '').trim().toLowerCase() === 'freelancer'

  const statCards = isFreelancer
    ? [
        { label: 'Incoming Pending Requests', value: kpis.pending_requests ?? 0, icon: Inbox, tone: 'bg-amber-50 text-amber-600' },
        { label: 'Total Assigned Projects', value: kpis.total_projects ?? 0, icon: FolderKanban, tone: 'bg-navy-900 text-white' },
        { label: 'Active Projects', value: kpis.active_projects ?? 0, icon: Activity, tone: 'bg-electric-50 text-electric-600' },
        { label: 'Pending Clarifications', value: kpis.pending_clarifications ?? 0, icon: MessageCircleQuestion, tone: 'bg-cyanbrand-50 text-cyanbrand-600' },
        { label: 'Pending Client Approvals', value: kpis.pending_approvals ?? 0, icon: Clock, tone: 'bg-amber-50 text-amber-600' },
        { label: 'Approved Proposals', value: kpis.approved_proposals ?? 0, icon: CheckCircle2, tone: 'bg-emerald-50 text-emerald-600' },
      ]
    : [
        { label: 'Submitted Requests', value: (kpis.pending_requests ?? 0) + (kpis.accepted_requests ?? 0) + (kpis.rejected_requests ?? 0), icon: Send, tone: 'bg-navy-900 text-white' },
        { label: 'Active Projects', value: kpis.active_projects ?? 0, icon: FolderKanban, tone: 'bg-electric-50 text-electric-600' },
        { label: 'Initial Scope Reviews', value: kpis.pending_initial_scope ?? 0, icon: ShieldCheck, tone: 'bg-amber-50 text-amber-600' },
        { label: 'Clarification Questions', value: kpis.pending_clarifications ?? 0, icon: MessageCircleQuestion, tone: 'bg-cyanbrand-50 text-cyanbrand-600' },
        { label: 'Feature Approvals Pending', value: kpis.pending_approvals ?? 0, icon: Clock, tone: 'bg-amber-50 text-amber-600' },
        { label: 'Completed Projects', value: kpis.completed_projects ?? 0, icon: CheckCircle2, tone: 'bg-emerald-50 text-emerald-600' },
      ]

  return (
    <div className="space-y-6">
      {/* Header & Role-Based Quick Actions */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            {isFreelancer ? 'Freelancer Dashboard' : 'Client Dashboard'} — {user?.name?.split(' ')[0]}
          </h1>
          <p className="text-sm text-slate-500">
            {isFreelancer
              ? 'Manage incoming client requests, AI project briefs, clarifications, and feature proposals.'
              : 'Find freelancers, track your project requests, answer clarifications, and approve scope changes.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {isFreelancer ? (
            <>
              <Link to="/freelancer/requests" className="btn-primary">
                <Inbox className="h-4 w-4" />
                Incoming Requests ({kpis.pending_requests ?? 0})
              </Link>
              <Link to="/brief-generator" className="btn-secondary">
                <Sparkles className="h-4 w-4 text-electric-600" />
                AI Brief Generator
              </Link>
              <Link to="/proposals" className="btn-cyan">
                Feature Proposals
              </Link>
            </>
          ) : (
            <>
              <Link to="/find-freelancers" className="btn-primary">
                <Users className="h-4 w-4" />
                Find Freelancers
              </Link>
              <Link to="/clarifications" className="btn-secondary">
                <MessageCircleQuestion className="h-4 w-4 text-cyanbrand-600" />
                Clarifications ({kpis.pending_clarifications ?? 0})
              </Link>
              <Link to="/client-portal" className="btn-cyan">
                <ShieldCheck className="h-4 w-4" />
                Feature Approvals ({kpis.pending_approvals ?? 0})
              </Link>
            </>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        {statCards.map((card) => {
          const Icon = card.icon
          return (
            <div key={card.label} className="saas-card p-4">
              <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${card.tone}`}>
                <Icon className="h-4 w-4" />
              </div>
              <p className="mt-3 text-2xl font-extrabold text-slate-900">{card.value}</p>
              <p className="mt-0.5 text-xs font-medium text-slate-500">{card.label}</p>
            </div>
          )
        })}
      </div>

      {/* Recent Requests & Active Projects */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="saas-card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-bold text-slate-900">
              {isFreelancer ? 'Recent Incoming Requests' : 'My Recent Project Requests'}
            </h2>
            <Link
              to={isFreelancer ? '/freelancer/requests' : '/client/requests'}
              className="text-xs font-semibold text-electric-600 hover:underline inline-flex items-center gap-1"
            >
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {!data?.recent_requests?.length ? (
            <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
              {isFreelancer
                ? 'No client requests received yet.'
                : 'You have not sent any project requests yet. Browse Freelancers to start a project.'}
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {data.recent_requests.map((r) => (
                <div key={r.id} className="flex items-center justify-between gap-2 py-3 text-xs">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-bold text-slate-900">{r.project_title}</span>
                      <StatusBadge status={r.status} />
                    </div>
                    <p className="mt-0.5 text-slate-500">
                      {isFreelancer ? `From: ${r.client_name}` : `To: ${r.freelancer_name}`} ·{' '}
                      <strong className="text-slate-700">
                        {formatCurrency(
                          r.current_project_budget != null ? r.current_project_budget : r.budget,
                          r.currency
                        )}
                      </strong>
                      {r.current_project_budget != null && r.current_project_budget !== r.budget && (
                        <span> (Initial: {formatCurrency(r.budget, r.currency)})</span>
                      )}{' '}
                      · Due {formatDate(r.current_project_deadline || r.expected_deadline)}
                    </p>
                  </div>
                  {r.project_id ? (
                    <Link to={`/projects/${r.project_id}`} className="font-semibold text-electric-600 hover:underline">
                      Project →
                    </Link>
                  ) : (
                    <Link
                      to={isFreelancer ? '/freelancer/requests' : '/client/requests'}
                      className="font-semibold text-slate-600 hover:underline"
                    >
                      Inspect
                    </Link>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="saas-card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-bold text-slate-900">Assigned Active Projects</h2>
            <Link to="/projects" className="text-xs font-semibold text-electric-600 hover:underline inline-flex items-center gap-1">
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {!data?.recent_projects?.length ? (
            <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
              No assigned projects yet. Projects appear here once a request is accepted.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {data.recent_projects.map((p) => (
                <Link
                  key={p.id}
                  to={`/projects/${p.id}`}
                  className="flex items-center justify-between gap-2 py-3 hover:bg-slate-50/70 -mx-2 px-2 rounded-xl transition text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-bold text-slate-900">{p.name}</span>
                      <StatusBadge status={p.status} />
                    </div>
                    <p className="mt-0.5 text-slate-500">
                      {isFreelancer ? `Client: ${p.client_name}` : `Freelancer: ${p.freelancer_name}`} ·{' '}
                      <strong className="text-slate-800">{formatCurrency(p.budget, p.currency)}</strong>
                      {p.original_budget != null && p.budget !== p.original_budget && (
                        <span> (Initial: {formatCurrency(p.original_budget, p.currency)})</span>
                      )}
                    </p>
                  </div>
                  <span className="rounded-lg bg-slate-100 px-2 py-1 font-semibold text-slate-700">
                    {p.current_version > 0 ? `Version ${p.current_version}` : 'Draft'}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="saas-card p-5">
          <h2 className="text-base font-bold text-slate-900 mb-1">Project Lifecycle Distribution</h2>
          <p className="text-xs text-slate-500 mb-4">Live status breakdown across assigned projects</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.project_status || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#64748b' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#64748b' }} />
                <Tooltip />
                <Bar dataKey="count" name="Projects" radius={[8, 8, 0, 0]} fill="#2563eb" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="saas-card p-5">
          <h2 className="text-base font-bold text-slate-900 mb-1">Feature Proposal Outcomes</h2>
          <p className="text-xs text-slate-500 mb-4">Approval tracking across projects</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={(charts.proposal_status || []).filter((x) => x.count > 0)}
                  dataKey="count"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={48}
                  outerRadius={82}
                  paddingAngle={4}
                >
                  {(charts.proposal_status || []).map((entry, idx) => (
                    <Cell key={entry.name} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Notifications & Recent Audit Trail */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="saas-card p-5">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-electric-600" />
              <h2 className="text-base font-bold text-slate-900">Notifications</h2>
            </div>
            <span className="rounded-full bg-electric-50 px-2 py-0.5 text-xs font-bold text-electric-700">
              {kpis.unread_notifications ?? 0} unread
            </span>
          </div>
          {!data?.recent_notifications?.length ? (
            <p className="py-6 text-center text-xs text-slate-400">No notifications yet.</p>
          ) : (
            <div className="space-y-2.5">
              {data.recent_notifications.map((n) => (
                <Link
                  key={n.id}
                  to={n.link || '/notifications'}
                  className={`block rounded-xl border p-3 text-xs ${
                    n.is_read ? 'border-slate-100' : 'border-electric-200 bg-electric-50/40'
                  }`}
                >
                  <div className="font-bold text-slate-900">{n.title}</div>
                  <p className="mt-0.5 text-slate-600 line-clamp-2">{n.message}</p>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="saas-card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-bold text-slate-900">Recent Scope &amp; Approval Activity</h2>
            <Link to="/audit-trail" className="text-xs font-semibold text-electric-600 hover:underline">
              Full Audit Trail
            </Link>
          </div>
          {!data?.recent_activities?.length ? (
            <p className="py-6 text-center text-xs text-slate-400">No project activity logged yet.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {data.recent_activities.map((a) => (
                <div key={a.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-2.5 text-xs">
                  <div className="flex items-center gap-2">
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                      {a.action}
                    </span>
                    <span className="font-semibold text-slate-800">{a.project_name}:</span>
                    <span className="text-slate-600">{a.summary}</span>
                  </div>
                  <span className="text-slate-400 shrink-0">
                    {a.actor_name} · {formatDateTime(a.created_at)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
