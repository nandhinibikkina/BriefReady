import React, { useEffect, useMemo, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  Calculator,
  Edit3,
  MessageSquareWarning,
  Plus,
  Send,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { projectsAPI, proposalsAPI } from '../services/api'
import { useAutoRefreshOnFocus } from '../hooks/useAutoRefreshOnFocus'
import Modal from '../components/common/Modal'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import ScopeImpactCard from '../components/scope/ScopeImpactCard'
import { extractErrorMessage, formatCurrency, formatDateTime } from '../utils/formatters'

const DEFAULT_BREAKDOWN = {
  frontend_hours: 0,
  backend_hours: 0,
  database_hours: 0,
  integration_hours: 0,
  testing_hours: 0,
}

export default function ProposalsPage() {
  const { id: routeProjectId } = useParams()
  const location = useLocation()
  const { user, refreshUser } = useAuth()

  const buildEmptyForm = () => ({
    title: '',
    description: '',
    reason: '',
    client_benefits: '',
    work_breakdown: { ...DEFAULT_BREAKDOWN },
    hourly_rate: user?.hourly_rate ?? '',
    daily_working_hours: user?.daily_working_hours ?? 6,
    save_rate_to_profile: false,
    auto_calculate_from_hours: true,
    estimated_days: 1,
    estimated_cost: 0,
    ai_estimation_explanation: '',
    additional_deliverables: [{ title: '', description: '' }],
    supporting_notes: '',
    ai_suggestion_origin: false,
  })

  const [projects, setProjects] = useState([])
  const [selectedProjectId, setSelectedProjectId] = useState(routeProjectId || '')
  const [proposals, setProposals] = useState([])
  const [statusFilter, setStatusFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [modalOpen, setModalOpen] = useState(false)
  const [editingProposal, setEditingProposal] = useState(null)
  const [form, setForm] = useState(buildEmptyForm)
  const [analyzing, setAnalyzing] = useState(false)
  const [saving, setSaving] = useState(false)

  const loadData = async () => {
    setLoading(true)
    setError('')
    try {
      const projList = await projectsAPI.list({ include_archived: false })
      setProjects(projList)
      if (routeProjectId) {
        setSelectedProjectId(routeProjectId)
        const list = await proposalsAPI.listByProject(routeProjectId)
        setProposals(list)
      } else {
        if (!selectedProjectId && projList.length > 0) {
          setSelectedProjectId(projList[0].id)
        }
        const list = await proposalsAPI.listAll()
        setProposals(list)
      }
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [routeProjectId])

  useAutoRefreshOnFocus(() => {
    loadData()
  }, [routeProjectId])

  useEffect(() => {
    const prefill = location.state?.prefillProposal
    if (prefill) {
      setEditingProposal(null)
      setForm({
        ...buildEmptyForm(),
        ...prefill,
        auto_calculate_from_hours: Boolean(prefill.work_breakdown),
        work_breakdown: prefill.work_breakdown || { ...DEFAULT_BREAKDOWN },
        additional_deliverables: prefill.additional_deliverables?.length
          ? prefill.additional_deliverables
          : [{ title: '', description: '' }],
      })
      setModalOpen(true)
      window.history.replaceState({}, document.title)
    }
  }, [location.state])

  const activeProject = useMemo(
    () => projects.find((p) => p.id === (routeProjectId || selectedProjectId)) || projects[0],
    [projects, routeProjectId, selectedProjectId]
  )

  const totalHoursFromForm = useMemo(() => {
    const wb = form.work_breakdown || DEFAULT_BREAKDOWN
    return (
      Math.round(
        (Number(wb.frontend_hours || 0) +
          Number(wb.backend_hours || 0) +
          Number(wb.database_hours || 0) +
          Number(wb.integration_hours || 0) +
          Number(wb.testing_hours || 0)) *
          100
      ) / 100
    )
  }, [form.work_breakdown])

  const effectiveHourlyRate = form.hourly_rate !== '' && Number(form.hourly_rate) > 0 ? Number(form.hourly_rate) : null
  const effectiveDailyHours = Math.max(1, Number(form.daily_working_hours || 6))
  const computedWorkingDays = totalHoursFromForm > 0 ? Math.round((totalHoursFromForm / effectiveDailyHours) * 100) / 100 : 0
  const computedCostFromHours =
    effectiveHourlyRate && totalHoursFromForm > 0 ? Math.round(totalHoursFromForm * effectiveHourlyRate * 100) / 100 : 0

  const displayCost = form.auto_calculate_from_hours && totalHoursFromForm > 0 ? computedCostFromHours : Number(form.estimated_cost || 0)
  const displayDays =
    form.auto_calculate_from_hours && totalHoursFromForm > 0 ? Math.max(1, Math.ceil(computedWorkingDays)) : Number(form.estimated_days || 0)

  const liveImpactPreview = useMemo(() => {
    if (!activeProject) return null
    const baseBudget = Number(activeProject.budget || 0)
    const addCost = displayCost
    const baseDays = Number(activeProject.duration_days || 0)
    const addDays = displayDays
    const budgetPct = baseBudget > 0 ? Math.round((addCost / baseBudget) * 1000) / 10 : 0
    const timePct = baseDays > 0 ? (addDays / baseDays) * 100 : 0
    const maxPct = Math.max(budgetPct, timePct)
    const level = maxPct >= 30 ? 'High' : maxPct >= 12 || addDays >= 3 ? 'Medium' : 'Low'

    let updatedDeadline = activeProject.deadline || ''
    if (updatedDeadline) {
      const d = new Date(updatedDeadline)
      if (!Number.isNaN(d.getTime())) {
        d.setDate(d.getDate() + addDays)
        updatedDeadline = d.toISOString().slice(0, 10)
      }
    }

    const validDelivs = (form.additional_deliverables || []).filter((x) => x.title?.trim())
    return {
      is_estimate: true,
      estimate_label: 'ESTIMATE — Official budget and deadline will not change until client approval.',
      currency: activeProject.currency || '₹',
      original_project_budget: Number(activeProject.original_budget || baseBudget),
      current_budget: baseBudget,
      additional_cost: addCost,
      estimated_updated_budget: baseBudget + addCost,
      budget_increase_percent: budgetPct,
      estimated_development_hours: totalHoursFromForm,
      hourly_rate: effectiveHourlyRate,
      daily_working_hours: effectiveDailyHours,
      additional_working_days: computedWorkingDays || addDays,
      work_breakdown: totalHoursFromForm > 0 ? form.work_breakdown : null,
      ai_estimation_explanation: form.ai_estimation_explanation,
      current_duration_days: baseDays,
      additional_days: addDays,
      estimated_updated_duration_days: baseDays + addDays,
      current_deadline: activeProject.deadline,
      estimated_updated_deadline: updatedDeadline,
      additional_deliverables_count: validDelivs.length,
      additional_deliverables: validDelivs,
      overall_impact_level: level,
    }
  }, [activeProject, form, displayCost, displayDays, totalHoursFromForm, effectiveHourlyRate, effectiveDailyHours, computedWorkingDays])

  const openCreate = () => {
    setEditingProposal(null)
    setForm(buildEmptyForm())
    setModalOpen(true)
  }

  const openEdit = (p) => {
    setEditingProposal(p)
    setSelectedProjectId(p.project_id)
    const hasWb = Boolean(p.work_breakdown && Number(p.estimated_development_hours || 0) > 0)
    setForm({
      title: p.title,
      description: p.description,
      reason: p.reason,
      client_benefits: p.client_benefits,
      work_breakdown: p.work_breakdown || { ...DEFAULT_BREAKDOWN },
      hourly_rate: p.hourly_rate ?? user?.hourly_rate ?? '',
      daily_working_hours: p.daily_working_hours ?? user?.daily_working_hours ?? 6,
      save_rate_to_profile: false,
      auto_calculate_from_hours: hasWb,
      estimated_days: p.estimated_days,
      estimated_cost: p.estimated_cost,
      ai_estimation_explanation: p.ai_estimation_explanation || '',
      additional_deliverables: p.additional_deliverables?.length
        ? p.additional_deliverables
        : [{ title: '', description: '' }],
      supporting_notes: p.supporting_notes || '',
      ai_suggestion_origin: Boolean(p.ai_suggestion_origin),
    })
    setModalOpen(true)
  }

  const handleAnalyzeFeature = async () => {
    const pid = routeProjectId || selectedProjectId
    if (!pid) {
      setError('Please select a project first.')
      return
    }
    if (!form.title.trim() || !form.description.trim()) {
      setError('Enter a feature title and description before running AI estimation.')
      return
    }
    setAnalyzing(true)
    setError('')
    try {
      const reqPayload = {
        title: form.title.trim(),
        description: form.description.trim(),
        reason: form.reason.trim(),
        daily_working_hours: effectiveDailyHours,
        save_rate_to_profile: Boolean(form.save_rate_to_profile),
      }
      if (effectiveHourlyRate) {
        reqPayload.hourly_rate = effectiveHourlyRate
      }
      const res = await proposalsAPI.analyzeFeature(pid, reqPayload)
      if (form.save_rate_to_profile) {
        refreshUser?.().catch(() => {})
      }
      setForm((prev) => ({
        ...prev,
        work_breakdown: res.work_breakdown,
        hourly_rate: res.hourly_rate ?? prev.hourly_rate,
        daily_working_hours: res.daily_working_hours,
        auto_calculate_from_hours: true,
        estimated_cost: res.additional_feature_cost,
        estimated_days: res.estimated_days,
        ai_estimation_explanation: res.ai_estimation_explanation,
        additional_deliverables:
          res.suggested_deliverables?.length &&
          (!prev.additional_deliverables?.length || !prev.additional_deliverables[0]?.title?.trim())
            ? res.suggested_deliverables
            : prev.additional_deliverables,
      }))
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setAnalyzing(false)
    }
  }

  const handleSave = async (submitImmediately) => {
    const pid = routeProjectId || selectedProjectId
    if (!pid) {
      setError('Please select a project first.')
      return
    }
    if (form.auto_calculate_from_hours && totalHoursFromForm > 0 && !effectiveHourlyRate) {
      setError('Please enter your hourly rate to calculate the additional feature cost.')
      return
    }
    setSaving(true)
    setError('')
    try {
      const hasHours = totalHoursFromForm > 0
      const payload = {
        title: form.title,
        description: form.description,
        reason: form.reason,
        client_benefits: form.client_benefits,
        estimated_days: Number(displayDays || 0),
        estimated_cost: Number(displayCost || 0),
        work_breakdown: hasHours ? form.work_breakdown : null,
        estimated_development_hours: totalHoursFromForm,
        hourly_rate: effectiveHourlyRate,
        daily_working_hours: effectiveDailyHours,
        ai_estimation_explanation: form.ai_estimation_explanation,
        auto_calculate_from_hours: Boolean(form.auto_calculate_from_hours && hasHours && effectiveHourlyRate),
        additional_deliverables: form.additional_deliverables.filter((d) => d.title.trim()),
        supporting_notes: form.supporting_notes,
        ai_suggestion_origin: form.ai_suggestion_origin,
      }
      if (editingProposal) {
        await proposalsAPI.update(pid, editingProposal.id, payload)
        if (submitImmediately) {
          await proposalsAPI.submit(pid, editingProposal.id)
        }
      } else {
        await proposalsAPI.create(pid, { ...payload, submit_immediately: submitImmediately })
      }
      setModalOpen(false)
      await loadData()
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const handleSubmitDraft = async (p) => {
    try {
      await proposalsAPI.submit(p.project_id, p.id)
      await loadData()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const filteredProposals = proposals.filter(
    (p) => statusFilter === 'all' || p.status === statusFilter
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          {routeProjectId && (
            <Link
              to={`/projects/${routeProjectId}`}
              className="mb-1 inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-slate-900"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Project
            </Link>
          )}
          <h1 className="text-2xl font-bold text-slate-900">Smart Feature Proposals</h1>
          <p className="text-sm text-slate-500">
            Analyze proposed features into task hours, calculate cost using your hourly rate, and submit for client approval.
          </p>
        </div>

        <button
          type="button"
          disabled={projects.length === 0}
          onClick={openCreate}
          className="btn-primary"
        >
          <Plus className="h-4 w-4" />
          New Feature Proposal
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-2">
        {['all', 'draft', 'pending_approval', 'approved', 'modification_requested', 'rejected'].map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
              statusFilter === st
                ? 'bg-navy-900 text-white'
                : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'
            }`}
          >
            {st === 'all' ? 'All' : st.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
        </div>
      ) : filteredProposals.length === 0 ? (
        <EmptyState
          icon={Send}
          title="No feature proposals found"
          description="Create a Smart Feature Proposal with AI effort estimation when clients request additions or enhancements."
          action={
            projects.length > 0 && (
              <button type="button" onClick={openCreate} className="btn-primary">
                <Plus className="h-4 w-4" />
                Create Feature Proposal
              </button>
            )
          }
        />
      ) : (
        <div className="space-y-5">
          {filteredProposals.map((p) => (
            <div key={p.id} className="saas-card p-6 space-y-4">
              <div className="flex flex-col md:flex-row md:items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-lg font-bold text-slate-900">{p.title}</h2>
                    <StatusBadge status={p.status} />
                    {p.ai_suggestion_origin && (
                      <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[10px] font-bold text-amber-700">
                        From AI Suggestion
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Project: <Link to={`/projects/${p.project_id}`} className="font-semibold text-electric-600 hover:underline">{p.project_name}</Link> · Created {formatDateTime(p.created_at)}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {(p.status === 'draft' || p.status === 'modification_requested') && (
                    <>
                      <button type="button" onClick={() => openEdit(p)} className="btn-secondary text-xs py-2">
                        <Edit3 className="h-3.5 w-3.5" />
                        Edit Estimates &amp; Details
                      </button>
                      <button type="button" onClick={() => handleSubmitDraft(p)} className="btn-primary text-xs py-2">
                        <Send className="h-3.5 w-3.5" />
                        {p.status === 'modification_requested' ? 'Resubmit to Client' : 'Submit for Approval'}
                      </button>
                    </>
                  )}
                </div>
              </div>

              <div className="grid md:grid-cols-3 gap-4 text-xs">
                <div className="rounded-xl bg-slate-50 p-3.5">
                  <div className="font-bold text-slate-700 mb-1">Feature Description</div>
                  <p className="text-slate-600 leading-relaxed">{p.description}</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3.5">
                  <div className="font-bold text-slate-700 mb-1">Why Feature is Needed</div>
                  <p className="text-slate-600 leading-relaxed">{p.reason}</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3.5">
                  <div className="font-bold text-slate-700 mb-1">Benefits to Client</div>
                  <p className="text-slate-600 leading-relaxed">{p.client_benefits}</p>
                </div>
              </div>

              {p.client_comments && (
                <div className="flex items-start gap-2 rounded-xl border border-cyanbrand-100 bg-cyanbrand-50/60 px-4 py-3 text-xs text-slate-700">
                  <MessageSquareWarning className="h-4 w-4 text-cyanbrand-600 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-bold">Client Decision Comments ({p.decided_by_name}): </span>
                    {p.client_comments}
                  </div>
                </div>
              )}

              <ScopeImpactCard impact={p.impact_analysis} />
            </div>
          ))}
        </div>
      )}

      {/* Create / Edit Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingProposal ? 'Edit Feature Proposal' : 'Create Smart Feature Proposal'}
        subtitle="Use AI to break down development hours and compute exact cost (Hours × Hourly Rate)."
        maxWidth="max-w-3xl"
      >
        <div className="space-y-4">
          {!routeProjectId && !editingProposal && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Project</label>
              <select
                value={selectedProjectId}
                onChange={(e) => setSelectedProjectId(e.target.value)}
                className="input-field"
              >
                {projects.map((proj) => (
                  <option key={proj.id} value={proj.id}>
                    {proj.name} ({formatCurrency(proj.budget, proj.currency)} · {proj.duration_days}d)
                  </option>
                ))}
              </select>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Feature Title</label>
            <input
              type="text"
              required
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="e.g., Wishlist or Product Reviews"
              className="input-field"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Feature Description</label>
            <textarea
              rows={2}
              required
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Describe what the feature does for users..."
              className="input-field"
            />
          </div>

          {/* Simple AI Feature Effort & Cost Estimator Box */}
          <div className="rounded-2xl border border-electric-200 bg-electric-50/40 p-4 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                <Sparkles className="h-4 w-4 text-electric-600" />
                Simple AI Feature Cost &amp; Effort Estimator
              </div>
              <button
                type="button"
                disabled={analyzing}
                onClick={handleAnalyzeFeature}
                className="btn-primary py-1.5 px-3 text-xs"
              >
                <Calculator className="h-3.5 w-3.5" />
                {analyzing ? 'Analyzing Feature...' : 'AI Analyze Feature'}
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
              {[
                ['frontend_hours', 'Frontend (h)'],
                ['backend_hours', 'Backend (h)'],
                ['database_hours', 'Database (h)'],
                ['integration_hours', 'API / 3rd Party (h)'],
                ['testing_hours', 'Testing (h)'],
              ].map(([key, label]) => (
                <div key={key}>
                  <label className="block text-[10px] font-semibold text-slate-600 mb-1">{label}</label>
                  <input
                    type="number"
                    min="0"
                    step="0.5"
                    value={form.work_breakdown?.[key] ?? 0}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        auto_calculate_from_hours: true,
                        work_breakdown: { ...form.work_breakdown, [key]: e.target.value },
                      })
                    }
                    className="input-field py-1.5 text-xs"
                  />
                </div>
              ))}
            </div>

            <div className="grid sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                  Freelancer Hourly Rate ({activeProject?.currency || '₹'} / hr)
                </label>
                <input
                  type="number"
                  min="1"
                  step="50"
                  placeholder="Enter your hourly rate (e.g., 500)"
                  value={form.hourly_rate}
                  onChange={(e) => setForm({ ...form, hourly_rate: e.target.value })}
                  className="input-field py-1.5 text-xs"
                />
                {!user?.hourly_rate && (
                  <label className="mt-1 inline-flex items-center gap-1.5 text-[11px] text-slate-600 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={form.save_rate_to_profile}
                      onChange={(e) => setForm({ ...form, save_rate_to_profile: e.target.checked })}
                    />
                    Save this hourly rate to my profile
                  </label>
                )}
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                  Daily Working Hours (hrs / day)
                </label>
                <input
                  type="number"
                  min="1"
                  max="16"
                  step="0.5"
                  value={form.daily_working_hours}
                  onChange={(e) => setForm({ ...form, daily_working_hours: e.target.value })}
                  className="input-field py-1.5 text-xs"
                />
              </div>
            </div>

            {totalHoursFromForm > 0 && (
              <div className="rounded-xl bg-white border border-slate-200 px-3 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-bold text-slate-900">{totalHoursFromForm} total hrs</span>
                  {effectiveHourlyRate ? (
                    <span className="text-slate-600">
                      {' '}
                      × {formatCurrency(effectiveHourlyRate, activeProject?.currency)}/hr ={' '}
                      <strong className="text-electric-700">
                        {formatCurrency(computedCostFromHours, activeProject?.currency)}
                      </strong>
                    </span>
                  ) : (
                    <span className="text-amber-700 font-semibold"> — Enter hourly rate above to calculate cost</span>
                  )}
                </div>
                <div className="text-slate-600 font-semibold">
                  {totalHoursFromForm}h ÷ {effectiveDailyHours}h/day = <strong>{computedWorkingDays} working days</strong> (+{displayDays}d deadline)
                </div>
              </div>
            )}

            {form.ai_estimation_explanation && (
              <p className="text-[11px] text-slate-600 bg-white/80 rounded-lg px-3 py-2 border border-slate-200/80">
                <strong>AI Explanation:</strong> {form.ai_estimation_explanation}
              </p>
            )}
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Reason for Adding</label>
              <textarea
                rows={2}
                required
                value={form.reason}
                onChange={(e) => setForm({ ...form, reason: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Benefits to Client</label>
              <textarea
                rows={2}
                required
                value={form.client_benefits}
                onChange={(e) => setForm({ ...form, client_benefits: e.target.value })}
                className="input-field"
              />
            </div>
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Additional Time Extension (Days)
              </label>
              <input
                type="number"
                min="0"
                value={displayDays}
                onChange={(e) =>
                  setForm({ ...form, auto_calculate_from_hours: false, estimated_days: e.target.value })
                }
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Additional Feature Cost ({activeProject?.currency || '₹'})
              </label>
              <input
                type="number"
                min="0"
                step="any"
                value={displayCost}
                onChange={(e) =>
                  setForm({ ...form, auto_calculate_from_hours: false, estimated_cost: e.target.value })
                }
                className="input-field"
              />
            </div>
          </div>

          {/* Additional Deliverables */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="text-xs font-semibold text-slate-700">Additional Deliverables</label>
              <button
                type="button"
                onClick={() =>
                  setForm({
                    ...form,
                    additional_deliverables: [...form.additional_deliverables, { title: '', description: '' }],
                  })
                }
                className="text-xs font-semibold text-electric-600 hover:underline inline-flex items-center gap-1"
              >
                <Plus className="h-3.5 w-3.5" /> Add Deliverable
              </button>
            </div>
            <div className="space-y-2">
              {form.additional_deliverables.map((d, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <input
                    type="text"
                    placeholder="Deliverable title (e.g. Wishlist UI)"
                    value={d.title}
                    onChange={(e) => {
                      const next = [...form.additional_deliverables]
                      next[idx] = { ...next[idx], title: e.target.value }
                      setForm({ ...form, additional_deliverables: next })
                    }}
                    className="input-field py-2 text-xs"
                  />
                  <input
                    type="text"
                    placeholder="Short description"
                    value={d.description}
                    onChange={(e) => {
                      const next = [...form.additional_deliverables]
                      next[idx] = { ...next[idx], description: e.target.value }
                      setForm({ ...form, additional_deliverables: next })
                    }}
                    className="input-field py-2 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      setForm({
                        ...form,
                        additional_deliverables: form.additional_deliverables.filter((_, i) => i !== idx),
                      })
                    }
                    className="p-1.5 text-slate-400 hover:text-rose-600"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Supporting Notes</label>
            <input
              type="text"
              value={form.supporting_notes}
              onChange={(e) => setForm({ ...form, supporting_notes: e.target.value })}
              placeholder="Optional implementation or dependency notes..."
              className="input-field"
            />
          </div>

          {/* Live Scope Impact Preview */}
          {liveImpactPreview && <ScopeImpactCard impact={liveImpactPreview} compact />}

          <div className="flex flex-wrap justify-end gap-2.5 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">
              Cancel
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => handleSave(false)}
              className="btn-secondary"
            >
              Save as Draft
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => handleSave(true)}
              className="btn-primary"
            >
              <Send className="h-4 w-4" />
              {saving ? 'Submitting...' : 'Submit for Client Approval'}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
