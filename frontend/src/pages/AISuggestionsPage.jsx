import React, { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Calculator,
  CalendarClock,
  Clock,
  Coins,
  Cpu,
  History,
  Info,
  Lightbulb,
  RefreshCw,
  Scale,
  ShieldAlert,
  SlidersHorizontal,
  TrendingUp,
} from 'lucide-react'
import { briefAPI, budgetEstimateAPI, projectsAPI } from '../services/api'
import AIBadge from '../components/common/AIBadge'
import ProjectSelectorBar from '../components/common/ProjectSelectorBar'
import { extractErrorMessage, formatCurrency, formatDateTime } from '../utils/formatters'

const DEFAULT_CONFIG = {
  hourly_rate: '',
  pricing_model: 'fixed',
  daily_working_hours: 6,
  contingency_percent: 15,
  additional_revision_rounds: 2,
  maintenance_months: 0,
  include_live_llm_enhancement: true,
}

function complexityBadgeClass(level) {
  if (level === 'Complex') return 'bg-rose-50 text-rose-700 border-rose-200'
  if (level === 'Medium') return 'bg-amber-50 text-amber-700 border-amber-200'
  return 'bg-emerald-50 text-emerald-700 border-emerald-200'
}

function comparisonBannerStyle(statusText) {
  if (statusText === 'Budget is sufficient.') {
    return {
      box: 'border-emerald-200 bg-emerald-50/70 text-emerald-900',
      badge: 'bg-emerald-600 text-white',
    }
  }
  if (statusText === 'Budget may be insufficient.') {
    return {
      box: 'border-rose-200 bg-rose-50/80 text-rose-900',
      badge: 'bg-rose-600 text-white',
    }
  }
  if (statusText === 'Budget is higher than the estimated requirement.') {
    return {
      box: 'border-sky-200 bg-sky-50/80 text-sky-900',
      badge: 'bg-sky-600 text-white',
    }
  }
  return {
    box: 'border-amber-200 bg-amber-50/80 text-amber-900',
    badge: 'bg-amber-600 text-white',
  }
}

export default function AISuggestionsPage() {
  const { id: routeProjectId } = useParams()
  const navigate = useNavigate()
  const [projects, setProjects] = useState([])
  const [selectedId, setSelectedId] = useState(routeProjectId || '')
  const [project, setProject] = useState(null)
  const [activeTab, setActiveTab] = useState('estimator')

  // Estimation state
  const [estimate, setEstimate] = useState(null)
  const [history, setHistory] = useState([])
  const [config, setConfig] = useState(DEFAULT_CONFIG)
  const [estimating, setEstimating] = useState(false)

  // Feature suggestions state
  const [suggestionsResult, setSuggestionsResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const syncConfigFromEstimate = (est) => {
    if (!est) return
    const cfg = est.estimation_config || {}
    setConfig({
      hourly_rate: cfg.hourly_rate ? String(cfg.hourly_rate) : '',
      pricing_model: cfg.pricing_model || 'fixed',
      daily_working_hours: cfg.daily_working_hours ?? 6,
      contingency_percent: cfg.contingency_percent ?? 15,
      additional_revision_rounds: cfg.additional_revision_rounds ?? 2,
      maintenance_months: cfg.maintenance_months ?? 0,
      include_live_llm_enhancement: cfg.include_live_llm_enhancement ?? true,
    })
  }

  const buildPayloadFromConfig = (cfg) => {
    const payload = {
      pricing_model: cfg.pricing_model || 'fixed',
      daily_working_hours: Number(cfg.daily_working_hours) || 6,
      contingency_percent: Number(cfg.contingency_percent) >= 0 ? Number(cfg.contingency_percent) : 15,
      additional_revision_rounds: Number(cfg.additional_revision_rounds) >= 0 ? Number(cfg.additional_revision_rounds) : 2,
      maintenance_months: Number(cfg.maintenance_months) >= 0 ? Number(cfg.maintenance_months) : 0,
      include_live_llm_enhancement: Boolean(cfg.include_live_llm_enhancement),
    }
    const rateNum = Number(cfg.hourly_rate)
    if (cfg.hourly_rate !== '' && !Number.isNaN(rateNum) && rateNum > 0) {
      payload.hourly_rate = rateNum
    }
    return payload
  }

  const loadAll = async (pid) => {
    if (!pid) return
    setLoading(true)
    setError('')
    try {
      const [proj, sug] = await Promise.all([projectsAPI.get(pid), briefAPI.suggestions(pid)])
      setProject(proj)
      setSuggestionsResult(sug)

      let latestEst = null
      try {
        latestEst = await budgetEstimateAPI.getLatest(pid)
      } catch (err) {
        if (err?.response?.status === 404) {
          latestEst = await budgetEstimateAPI.calculate(pid, buildPayloadFromConfig(DEFAULT_CONFIG))
        } else {
          throw err
        }
      }
      setEstimate(latestEst)
      syncConfigFromEstimate(latestEst)

      const hist = await budgetEstimateAPI.history(pid).catch(() => [])
      setHistory(hist)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  const handleRecalculate = async (e) => {
    if (e) e.preventDefault()
    if (!selectedId) return
    setEstimating(true)
    setError('')
    try {
      const nextEst = await budgetEstimateAPI.calculate(selectedId, buildPayloadFromConfig(config))
      setEstimate(nextEst)
      syncConfigFromEstimate(nextEst)
      const [hist, sug] = await Promise.all([
        budgetEstimateAPI.history(selectedId).catch(() => []),
        briefAPI.suggestions(selectedId).catch(() => suggestionsResult),
      ])
      setHistory(hist)
      if (sug) setSuggestionsResult(sug)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setEstimating(false)
    }
  }

  const handleRefreshSuggestions = async () => {
    if (!selectedId) return
    setLoading(true)
    setError('')
    try {
      const sug = await briefAPI.suggestions(selectedId)
      setSuggestionsResult(sug)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    projectsAPI
      .list({ include_archived: false })
      .then((list) => {
        setProjects(list)
        const activeId = routeProjectId || selectedId || list[0]?.id || ''
        setSelectedId(activeId)
        if (activeId) {
          loadAll(activeId)
        } else {
          setLoading(false)
        }
      })
      .catch((err) => {
        setError(extractErrorMessage(err))
        setLoading(false)
      })
  }, [routeProjectId])

  const handleConvertToProposal = (suggestion) => {
    navigate(`/projects/${selectedId}/proposals`, {
      state: {
        prefillProposal: {
          title: suggestion.title,
          description: suggestion.purpose,
          reason: 'Identified by BriefReady AI Suggestion Assistant as a high-value enhancement outside the initial scope.',
          client_benefits: suggestion.expected_benefit,
          estimated_days: suggestion.estimated_days,
          estimated_cost: suggestion.estimated_cost,
          additional_deliverables: (suggestion.suggested_deliverables || []).map((d) => ({
            title: d.title,
            description: d.description || '',
          })),
          supporting_notes: `Category: ${suggestion.category}. Converted from AI Suggestion Assistant.`,
          ai_suggestion_origin: true,
        },
      },
    })
  }

  const cur = estimate?.currency || project?.currency || '₹'
  const cost = estimate?.cost_breakdown
  const params = estimate?.parameter_analysis
  const rateInfo = estimate?.hourly_rate_assumption
  const cmp = estimate?.client_budget_comparison
  const timeline = estimate?.timeline_estimate
  const diffPrev = estimate?.change_from_previous
  const cmpStyle = comparisonBannerStyle(cmp?.status)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          {routeProjectId && (
            <Link to={`/projects/${routeProjectId}`} className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to {project?.name || 'Project'}
            </Link>
          )}
          <h1 className="mt-1 text-2xl font-bold text-slate-900">AI Suggestions &amp; Budget Estimator</h1>
          <p className="text-sm text-slate-500">
            Independent 16-parameter effort, cost &amp; timeline estimation from confirmed scope, plus optional feature suggestions.
          </p>
        </div>

        {selectedId && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleRecalculate}
              disabled={loading || estimating}
              className="btn-primary text-xs"
            >
              <RefreshCw className={`h-4 w-4 ${estimating ? 'animate-spin' : ''}`} />
              {estimating ? 'Recalculating...' : 'Recalculate Estimate'}
            </button>
            <button
              type="button"
              onClick={handleRefreshSuggestions}
              disabled={loading || estimating}
              className="btn-secondary text-xs"
            >
              <Lightbulb className="h-4 w-4" />
              Refresh Ideas
            </button>
          </div>
        )}
      </div>

      {!routeProjectId && (
        <ProjectSelectorBar
          projects={projects}
          selectedId={selectedId}
          onChange={(pid) => {
            setSelectedId(pid)
            loadAll(pid)
          }}
          emptyActionTo="/freelancer/requests"
          emptyActionLabel="Review Incoming Requests"
        />
      )}

      {/* Governance guard banner */}
      <div className="flex items-center gap-2.5 rounded-xl border border-amber-200 bg-amber-50/70 px-4 py-3 text-xs font-medium text-amber-800">
        <ShieldAlert className="h-4 w-4 shrink-0 text-amber-600" />
        <span>
          Estimates are calculated independently from confirmed requirements &amp; deliverables (unapproved proposals and client budgets are never copied or mutated).
        </span>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {/* Module Tabs */}
      {selectedId && !loading && (
        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
          <button
            type="button"
            onClick={() => setActiveTab('estimator')}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold transition ${
              activeTab === 'estimator'
                ? 'bg-navy-900 text-white shadow-sm'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
            }`}
          >
            <Calculator className="h-4 w-4" />
            AI Budget &amp; Timeline Estimation
            {cost && (
              <span className="rounded-md bg-white/15 px-2 py-0.5 text-[11px]">
                {formatCurrency(cost.recommended_budget, cur)}
              </span>
            )}
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('suggestions')}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold transition ${
              activeTab === 'suggestions'
                ? 'bg-navy-900 text-white shadow-sm'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
            }`}
          >
            <Lightbulb className="h-4 w-4" />
            Optional Feature Suggestions
            {suggestionsResult?.suggestions && (
              <span className="rounded-md bg-white/15 px-2 py-0.5 text-[11px]">
                {suggestionsResult.suggestions.length}
              </span>
            )}
          </button>
        </div>
      )}

      {loading ? (
        <div className="flex h-56 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
        </div>
      ) : selectedId && activeTab === 'estimator' && estimate ? (
        <div className="space-y-6">
          <AIBadge aiMode={estimate.ai_mode} aiModel={estimate.ai_model} notice={estimate.ai_notice} />

          {/* Top Budget Summary KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="saas-card p-5 border-l-4 border-l-electric-600">
              <div className="text-xs font-semibold text-slate-500">Recommended Budget</div>
              <div className="mt-1.5 text-2xl font-extrabold text-slate-900">
                {formatCurrency(cost.recommended_budget, cur)}
              </div>
              <div className="mt-1 text-[11px] text-slate-500">
                Base {formatCurrency(cost.base_development_cost, cur)} + Add-ons + {cost.contingency_percent}% contingency
              </div>
            </div>

            <div className="saas-card p-5">
              <div className="text-xs font-semibold text-slate-500">Estimated Budget Range</div>
              <div className="mt-1.5 text-lg font-extrabold text-slate-900">
                {formatCurrency(cost.estimated_min_budget, cur)} – {formatCurrency(cost.estimated_max_budget, cur)}
              </div>
              <div className="mt-1 text-[11px] text-slate-500">
                Reflects complexity &amp; {estimate.missing_or_unclear_items.length} unclear/missing item(s)
              </div>
            </div>

            <div className="saas-card p-5">
              <div className="text-xs font-semibold text-slate-500">Estimated Development Effort</div>
              <div className="mt-1.5 flex items-baseline gap-2">
                <span className="text-2xl font-extrabold text-slate-900">{params.estimated_development_hours} hrs</span>
                <span className="text-xs font-semibold text-cyanbrand-600">
                  ({timeline.estimated_working_days} working days)
                </span>
              </div>
              <div className="mt-1 text-[11px] text-slate-500">
                Across {params.confirmed_features_count} deduplicated scope modules
              </div>
            </div>

            <div className="saas-card p-5">
              <div className="text-xs font-semibold text-slate-500">Project Complexity &amp; Domain</div>
              <div className="mt-1.5 flex items-center gap-2">
                <span
                  className={`inline-flex items-center rounded-lg border px-2.5 py-0.5 text-xs font-bold ${complexityBadgeClass(
                    params.project_complexity
                  )}`}
                >
                  {params.project_complexity} ({params.complexity_score}/100)
                </span>
              </div>
              <div className="mt-1.5 text-[11px] font-medium text-slate-600 truncate" title={params.project_type_and_domain}>
                {params.project_type_and_domain}
              </div>
            </div>
          </div>

          {/* Client Budget Comparison Banner */}
          <div className={`rounded-2xl border p-5 ${cmpStyle.box}`}>
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <Scale className="h-4 w-4" />
                  <span className="text-xs font-bold uppercase tracking-wide">Client Budget Comparison</span>
                  <span className={`rounded-full px-3 py-0.5 text-xs font-bold ${cmpStyle.badge}`}>
                    {cmp.status}
                  </span>
                </div>
                <p className="text-xs leading-relaxed">{cmp.explanation}</p>
              </div>

              <div className="flex flex-wrap gap-3 shrink-0">
                <div className="rounded-xl bg-white/80 border border-slate-200/80 px-4 py-2.5 text-right">
                  <div className="text-[10px] font-bold uppercase text-slate-500">Client DB Budget</div>
                  <div className="text-base font-extrabold text-slate-900">
                    {cmp.client_budget != null ? formatCurrency(cmp.client_budget, cur) : 'Not Specified'}
                  </div>
                </div>
                {cmp.difference_amount != null && (
                  <div className="rounded-xl bg-white/80 border border-slate-200/80 px-4 py-2.5 text-right">
                    <div className="text-[10px] font-bold uppercase text-slate-500">Difference vs Recommended</div>
                    <div
                      className={`text-base font-extrabold ${
                        cmp.difference_amount >= 0 ? 'text-emerald-700' : 'text-rose-700'
                      }`}
                    >
                      {cmp.difference_amount >= 0 ? '+' : ''}
                      {formatCurrency(cmp.difference_amount, cur)} ({cmp.difference_percent >= 0 ? '+' : ''}
                      {cmp.difference_percent}%)
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Hourly Rate Assumption + Configurable Parameters Form */}
          <form onSubmit={handleRecalculate} className="saas-card p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <SlidersHorizontal className="h-4 w-4 text-electric-600" />
                <h2 className="text-base font-bold text-slate-900">Configurable Estimation Assumptions</h2>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                    rateInfo.is_editable_assumption
                      ? 'bg-amber-100 text-amber-800'
                      : 'bg-emerald-100 text-emerald-800'
                  }`}
                >
                  <Info className="h-3 w-3" />
                  {rateInfo.rate_source_label}
                </span>
                <span className="text-xs font-semibold text-slate-600">
                  Active Rate: <strong>{formatCurrency(rateInfo.rate, cur)}/hr</strong>
                </span>
              </div>
            </div>

            <p className="text-xs text-slate-500">{rateInfo.disclaimer}</p>

            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Hourly Rate ({cur}/hr)
                </label>
                <input
                  type="number"
                  min="1"
                  step="50"
                  placeholder={`Auto (${rateInfo.rate})`}
                  value={config.hourly_rate}
                  onChange={(e) => setConfig({ ...config, hourly_rate: e.target.value })}
                  className="input-field text-xs py-2"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">Pricing Model</label>
                <select
                  value={config.pricing_model}
                  onChange={(e) => setConfig({ ...config, pricing_model: e.target.value })}
                  className="input-field text-xs py-2"
                >
                  <option value="fixed">Fixed Scope</option>
                  <option value="hourly">Hourly / T&amp;M</option>
                  <option value="milestone">Milestone-Based</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">Hours / Day</label>
                <input
                  type="number"
                  min="1"
                  max="12"
                  step="0.5"
                  value={config.daily_working_hours}
                  onChange={(e) => setConfig({ ...config, daily_working_hours: e.target.value })}
                  className="input-field text-xs py-2"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">Contingency (%)</label>
                <input
                  type="number"
                  min="0"
                  max="50"
                  step="1"
                  value={config.contingency_percent}
                  onChange={(e) => setConfig({ ...config, contingency_percent: e.target.value })}
                  className="input-field text-xs py-2"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">Extra Revisions</label>
                <input
                  type="number"
                  min="0"
                  max="20"
                  value={config.additional_revision_rounds}
                  onChange={(e) => setConfig({ ...config, additional_revision_rounds: e.target.value })}
                  className="input-field text-xs py-2"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">Maintenance (mo)</label>
                <input
                  type="number"
                  min="0"
                  max="36"
                  value={config.maintenance_months}
                  onChange={(e) => setConfig({ ...config, maintenance_months: e.target.value })}
                  className="input-field text-xs py-2"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <span className="text-[11px] text-slate-500">
                Freelancer Experience Tier: <strong>{rateInfo.experience_tier}</strong> · Pricing Model:{' '}
                <strong className="capitalize">{rateInfo.pricing_model}</strong>
              </span>
              <button type="submit" disabled={estimating} className="btn-primary text-xs">
                <Calculator className="h-3.5 w-3.5" />
                {estimating ? 'Recalculating...' : 'Apply & Recalculate Estimate'}
              </button>
            </div>
          </form>

          {/* Previous vs Current Diff Banner (when history >= 2) */}
          {diffPrev && (
            <div className="saas-card p-5 border-l-4 border-l-cyanbrand-600 bg-slate-50/70">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <TrendingUp className="h-4 w-4 text-cyanbrand-600" />
                  Dynamic Recalculation Comparison vs Previous Estimate
                </div>
                <div className="flex flex-wrap gap-2 text-xs font-bold">
                  <span className="rounded-lg bg-white border border-slate-200 px-2.5 py-1 text-slate-700">
                    Hours Delta: {diffPrev.hours_delta >= 0 ? '+' : ''}
                    {diffPrev.hours_delta} hrs
                  </span>
                  <span className="rounded-lg bg-white border border-slate-200 px-2.5 py-1 text-slate-700">
                    Budget Delta: {diffPrev.recommended_budget_delta >= 0 ? '+' : ''}
                    {formatCurrency(diffPrev.recommended_budget_delta, cur)}
                  </span>
                  <span className="rounded-lg bg-white border border-slate-200 px-2.5 py-1 text-slate-700">
                    Days Delta: {diffPrev.working_days_delta >= 0 ? '+' : ''}
                    {diffPrev.working_days_delta}d
                  </span>
                </div>
              </div>
              <ul className="mt-2.5 space-y-1 text-xs text-slate-600">
                {diffPrev.changes.map((c, idx) => (
                  <li key={idx}>• {c}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Transparent Budget Breakdown + Timeline Estimation Side-by-Side */}
          <div className="grid lg:grid-cols-2 gap-6">
            {/* Transparent Budget Breakdown */}
            <div className="saas-card p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Coins className="h-4 w-4 text-electric-600" />
                  <h2 className="text-base font-bold text-slate-900">Transparent Cost Breakdown</h2>
                </div>
                <span className="text-[11px] font-semibold text-slate-500">
                  {params.estimated_development_hours} hrs × {formatCurrency(rateInfo.rate, cur)}/hr
                </span>
              </div>

              <div className="divide-y divide-slate-100 text-xs">
                <div className="flex justify-between py-2">
                  <span className="text-slate-600">Frontend Development ({params.frontend_effort_hours} hrs)</span>
                  <span className="font-semibold text-slate-900">{formatCurrency(cost.frontend_development_cost, cur)}</span>
                </div>
                <div className="flex justify-between py-2">
                  <span className="text-slate-600">Backend Development ({params.backend_effort_hours} hrs)</span>
                  <span className="font-semibold text-slate-900">{formatCurrency(cost.backend_development_cost, cur)}</span>
                </div>
                <div className="flex justify-between py-2">
                  <span className="text-slate-600">Database &amp; Integrations ({params.database_integration_hours} hrs)</span>
                  <span className="font-semibold text-slate-900">{formatCurrency(cost.database_and_integration_cost, cur)}</span>
                </div>
                <div className="flex justify-between py-2">
                  <span className="text-slate-600">UI/UX Design ({params.ui_ux_effort_hours} hrs · {params.ui_ux_complexity})</span>
                  <span className="font-semibold text-slate-900">{formatCurrency(cost.ui_ux_design_cost, cur)}</span>
                </div>
                <div className="flex justify-between py-2">
                  <span className="text-slate-600">
                    Testing, QA &amp; Deployment ({(params.testing_qa_debugging_hours + params.deployment_and_hosting_hours).toFixed(1)} hrs)
                  </span>
                  <span className="font-semibold text-slate-900">{formatCurrency(cost.testing_and_deployment_cost, cur)}</span>
                </div>

                <div className="flex justify-between py-2.5 bg-slate-50 px-2 rounded-lg font-bold text-slate-900">
                  <span>Base Development Cost</span>
                  <span>{formatCurrency(cost.base_development_cost, cur)}</span>
                </div>

                <div className="py-2 space-y-1">
                  <div className="flex justify-between font-semibold text-slate-700">
                    <span>Additional Costs</span>
                    <span>{formatCurrency(cost.additional_costs, cur)}</span>
                  </div>
                  {(cost.additional_costs_items || []).map((item, i) => (
                    <div key={i} className="flex justify-between pl-3 text-[11px] text-slate-500">
                      <span>• {item.label}</span>
                      <span>{formatCurrency(item.cost, cur)}</span>
                    </div>
                  ))}
                </div>

                <div className="flex justify-between py-2">
                  <span className="text-slate-600">Contingency Reserve ({cost.contingency_percent}%)</span>
                  <span className="font-semibold text-slate-900">{formatCurrency(cost.contingency_cost, cur)}</span>
                </div>

                <div className="flex justify-between pt-3 text-sm font-extrabold text-electric-700">
                  <span>Recommended Estimated Budget</span>
                  <span>{formatCurrency(cost.recommended_budget, cur)}</span>
                </div>
              </div>

              <div className="rounded-xl bg-slate-50 p-3 text-[11px] text-slate-600 leading-relaxed">
                <strong>Calculation Formula &amp; Explanation:</strong> {estimate.calculation_explanation}
              </div>
            </div>

            {/* Timeline Estimation & Milestones */}
            <div className="saas-card p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <CalendarClock className="h-4 w-4 text-cyanbrand-600" />
                  <h2 className="text-base font-bold text-slate-900">Timeline Estimation &amp; Milestones</h2>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                    timeline.is_deadline_realistic
                      ? 'bg-emerald-100 text-emerald-700'
                      : 'bg-rose-100 text-rose-700'
                  }`}
                >
                  {timeline.is_deadline_realistic
                    ? 'Client Deadline Realistic'
                    : `Needs +${timeline.additional_days_needed} Extra Day(s)`}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded-xl bg-slate-50 p-3">
                  <div className="text-[10px] font-bold uppercase text-slate-500">Estimated Days</div>
                  <div className="mt-1 text-lg font-extrabold text-slate-900">{timeline.estimated_working_days}d</div>
                  <div className="text-[10px] text-slate-500">at {timeline.daily_working_hours}h/day</div>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <div className="text-[10px] font-bold uppercase text-slate-500">Client Target</div>
                  <div className="mt-1 text-lg font-extrabold text-slate-900">
                    {timeline.client_duration_days ? `${timeline.client_duration_days}d` : 'N/A'}
                  </div>
                  <div className="text-[10px] text-slate-500 truncate">{timeline.client_deadline}</div>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <div className="text-[10px] font-bold uppercase text-slate-500">Urgency Level</div>
                  <div className="mt-1 text-lg font-extrabold text-slate-900">{params.urgency_level}</div>
                  <div className="text-[10px] text-slate-500">
                    {timeline.development_days}d dev + {timeline.testing_and_qa_days}d QA
                  </div>
                </div>
              </div>

              <p className="text-xs text-slate-600 leading-relaxed">{timeline.explanation}</p>

              <div className="space-y-2.5">
                <div className="text-[11px] font-bold uppercase text-slate-500">Suggested Delivery Milestones</div>
                {(timeline.milestones || []).map((ms, idx) => (
                  <div key={idx} className="rounded-xl border border-slate-200/80 p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-slate-900">
                        {ms.phase}: {ms.title}
                      </span>
                      <span className="rounded-md bg-cyanbrand-50 px-2 py-0.5 text-[11px] font-bold text-cyanbrand-700">
                        {ms.working_days} day(s)
                      </span>
                    </div>
                    {ms.deliverables?.length > 0 && (
                      <div className="mt-1 text-[11px] text-slate-500">
                        Deliverables: {ms.deliverables.join(' · ')}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Development Effort Breakdown Table (Per Confirmed Feature) */}
          <div className="saas-card p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Confirmed Feature Development Effort Breakdown (Deduplicated)
                </h2>
                <p className="text-xs text-slate-500">
                  Overlapping requirements and deliverables are merged automatically so work is never double-counted.
                </p>
              </div>
              {estimate.excluded_unapproved_proposals_count > 0 && (
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-[11px] font-bold text-amber-800">
                  Excluded {estimate.excluded_unapproved_proposals_count} unapproved proposal(s)
                </span>
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] font-bold uppercase text-slate-500">
                    <th className="py-2.5 pr-3">Confirmed Feature / Module</th>
                    <th className="py-2.5 px-2">Complexity</th>
                    <th className="py-2.5 px-2">Technologies</th>
                    <th className="py-2.5 px-2 text-right">UI/UX</th>
                    <th className="py-2.5 px-2 text-right">FE</th>
                    <th className="py-2.5 px-2 text-right">BE</th>
                    <th className="py-2.5 px-2 text-right">DB+Int</th>
                    <th className="py-2.5 px-2 text-right">QA+Dep</th>
                    <th className="py-2.5 pl-2 text-right">Total Hrs</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(estimate.effort_breakdown || []).map((f) => (
                    <tr key={f.id} className="hover:bg-slate-50/70">
                      <td className="py-3 pr-3 align-top">
                        <div className="font-bold text-slate-900">{f.feature_name}</div>
                        <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[10px] text-slate-500">
                          <span className="rounded bg-slate-100 px-1.5 py-0.5 font-semibold">{f.module}</span>
                          <span className="capitalize">({f.source.replace(/_/g, ' ')})</span>
                        </div>
                        {f.deduplication_note && (
                          <div className="mt-1 text-[10px] text-emerald-700">{f.deduplication_note}</div>
                        )}
                      </td>
                      <td className="py-3 px-2 align-top">
                        <span className={`inline-block rounded-md border px-2 py-0.5 text-[10px] font-bold ${complexityBadgeClass(f.complexity)}`}>
                          {f.complexity}
                        </span>
                      </td>
                      <td className="py-3 px-2 align-top">
                        <div className="flex flex-wrap gap-1 max-w-[180px]">
                          {(f.technologies || []).map((t, ti) => (
                            <span key={ti} className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
                              {t}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="py-3 px-2 text-right align-top tabular-nums">{f.ui_ux_hours}</td>
                      <td className="py-3 px-2 text-right align-top tabular-nums">{f.frontend_hours}</td>
                      <td className="py-3 px-2 text-right align-top tabular-nums">{f.backend_hours}</td>
                      <td className="py-3 px-2 text-right align-top tabular-nums">
                        {(f.database_hours + f.integration_hours).toFixed(1)}
                      </td>
                      <td className="py-3 px-2 text-right align-top tabular-nums">
                        {(f.testing_hours + f.deployment_hours).toFixed(1)}
                      </td>
                      <td className="py-3 pl-2 text-right align-top font-extrabold text-slate-900 tabular-nums">
                        {f.total_hours}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {estimate.deduplicated_overlaps?.length > 0 && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3 text-[11px] text-emerald-800">
                <strong>Deduplication Applied ({estimate.deduplicated_overlaps.length}):</strong>{' '}
                {estimate.deduplicated_overlaps.slice(0, 3).join(' ')}
              </div>
            )}
          </div>

          {/* Missing/Unclear Info & Potential Additional Costs */}
          {(estimate.missing_or_unclear_items?.length > 0 || estimate.unconfirmed_assumptions?.length > 0) && (
            <div className="saas-card p-5 space-y-4 border border-amber-200/80">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-600" />
                <h2 className="text-base font-bold text-slate-900">
                  Unclear &amp; Missing Requirements (Tracked Separately from Confirmed Cost)
                </h2>
              </div>
              <p className="text-xs text-slate-600">
                These unresolved items widen the estimated cost range and are excluded from the confirmed base cost until clarified by the client.
              </p>

              <div className="grid md:grid-cols-2 gap-4">
                <div className="rounded-xl bg-amber-50/60 p-4 space-y-2">
                  <div className="text-xs font-bold text-amber-900">Unresolved Questions / Missing Details</div>
                  <ul className="space-y-1.5 text-xs text-amber-800">
                    {estimate.missing_or_unclear_items.map((m, i) => (
                      <li key={i}>• {m}</li>
                    ))}
                  </ul>
                  {estimate.unconfirmed_assumptions?.length > 0 && (
                    <div className="pt-2 border-t border-amber-200/70">
                      <div className="text-[11px] font-bold text-amber-900 mb-1">Unconfirmed Assumptions</div>
                      <ul className="space-y-1 text-[11px] text-amber-800">
                        {estimate.unconfirmed_assumptions.map((a, i) => (
                          <li key={i}>• {a}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>

                <div className="rounded-xl bg-slate-50 p-4 space-y-2">
                  <div className="text-xs font-bold text-slate-900">Potential Additional Cost Exposure (If Confirmed)</div>
                  <div className="space-y-2">
                    {(estimate.potential_additional_costs || []).map((p, i) => (
                      <div key={i} className="rounded-lg bg-white border border-slate-200/80 p-2.5 text-xs">
                        <div className="flex items-center justify-between font-bold text-slate-800">
                          <span>{p.area}</span>
                          <span className="text-amber-700">
                            +{formatCurrency(p.min_cost, cur)} – {formatCurrency(p.max_cost, cur)}
                          </span>
                        </div>
                        <div className="mt-0.5 text-[11px] text-slate-500">
                          {p.min_hours}–{p.max_hours} hrs · {p.reason}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* 16-Parameter Evaluation Summary */}
          <div className="saas-card p-5 space-y-3">
            <div className="flex items-center gap-2">
              <Cpu className="h-4 w-4 text-electric-600" />
              <h2 className="text-base font-bold text-slate-900">16-Parameter Estimation Audit</h2>
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-[10px] font-bold uppercase text-slate-400">1-2. Domain &amp; Complexity</div>
                <div className="mt-1 font-bold text-slate-900">{params.project_type_and_domain}</div>
                <div className="text-[11px] text-slate-500">{params.project_complexity} ({params.complexity_score}/100)</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-[10px] font-bold uppercase text-slate-400">3-4. Confirmed Scope &amp; Deliverables</div>
                <div className="mt-1 font-bold text-slate-900">{params.confirmed_features_count} modules · {params.deliverables_count} deliverables</div>
                <div className="text-[11px] text-slate-500">{params.deliverables_complexity_summary}</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-[10px] font-bold uppercase text-slate-400">5-8. Layer Effort &amp; UI/UX</div>
                <div className="mt-1 font-bold text-slate-900">
                  FE {params.frontend_effort_hours}h · BE {params.backend_effort_hours}h · DB {params.database_integration_hours}h
                </div>
                <div className="text-[11px] text-slate-500">UI/UX: {params.ui_ux_complexity} ({params.ui_ux_effort_hours}h)</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-[10px] font-bold uppercase text-slate-400">9-10. Integrations &amp; Security</div>
                <div className="mt-1 font-bold text-slate-900 truncate" title={params.third_party_and_payment_integrations.join(', ')}>
                  {params.third_party_and_payment_integrations.join(', ')}
                </div>
                <div className="text-[11px] text-slate-500 truncate" title={params.authentication_and_security_requirements.join(', ')}>
                  {params.authentication_and_security_requirements.join(', ')}
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-[10px] font-bold uppercase text-slate-400">11-12. QA &amp; Deployment</div>
                <div className="mt-1 font-bold text-slate-900">
                  QA {params.testing_qa_debugging_hours}h · Deploy {params.deployment_and_hosting_hours}h
                </div>
                <div className="text-[11px] text-slate-500 line-clamp-2">{params.deployment_notes}</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-[10px] font-bold uppercase text-slate-400">13-14. Hours &amp; Experience</div>
                <div className="mt-1 font-bold text-slate-900">{params.estimated_development_hours} total dev hrs</div>
                <div className="text-[11px] text-slate-500">{params.freelancer_experience_level}</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-[10px] font-bold uppercase text-slate-400">15. Deadline &amp; Urgency</div>
                <div className="mt-1 font-bold text-slate-900">Urgency: {params.urgency_level}</div>
                <div className="text-[11px] text-slate-500">Deadline: {params.expected_deadline}</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-[10px] font-bold uppercase text-slate-400">16. Revisions &amp; Maintenance</div>
                <div className="mt-1 font-bold text-slate-900">{params.revisions_and_maintenance_summary}</div>
              </div>
            </div>
          </div>

          {/* Estimation History */}
          {history.length > 0 && (
            <div className="saas-card p-5 space-y-3">
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-slate-600" />
                <h2 className="text-base font-bold text-slate-900">Estimation History ({history.length})</h2>
              </div>
              <div className="divide-y divide-slate-100 text-xs">
                {history.slice(0, 6).map((h, i) => (
                  <div key={h.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-2.5">
                    <div className="flex items-center gap-2">
                      <span
                        className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                          i === 0 ? 'bg-electric-50 text-electric-700' : 'bg-slate-100 text-slate-600'
                        }`}
                      >
                        {i === 0 ? 'Latest' : `Run #${history.length - i}`}
                      </span>
                      <span className="font-bold text-slate-900">
                        {formatCurrency(h.cost_breakdown?.recommended_budget, h.currency || cur)}
                      </span>
                      <span className="text-slate-500">
                        ({h.parameter_analysis?.estimated_development_hours} hrs · {h.timeline_estimate?.estimated_working_days}d ·{' '}
                        {formatCurrency(h.hourly_rate_assumption?.rate, h.currency || cur)}/hr)
                      </span>
                    </div>
                    <div className="flex items-center gap-3 text-[11px] text-slate-500">
                      <span className="font-semibold text-slate-700">{h.client_budget_comparison?.status}</span>
                      <span>{formatDateTime(h.created_at)}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      ) : selectedId && activeTab === 'suggestions' && suggestionsResult ? (
        <>
          <AIBadge aiMode={suggestionsResult.ai_mode} aiModel={suggestionsResult.ai_model} notice={suggestionsResult.ai_notice} />

          <div className="grid md:grid-cols-2 gap-5">
            {(suggestionsResult.suggestions || []).map((s, idx) => (
              <div key={idx} className="saas-card p-5 flex flex-col justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-600">
                      <Lightbulb className="h-4 w-4" />
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-slate-900">{s.title}</h3>
                      <span className="text-[11px] font-semibold text-electric-600">{s.category}</span>
                    </div>
                  </div>

                  <div className="mt-4 space-y-2.5 text-xs text-slate-600">
                    <div>
                      <span className="font-bold text-slate-800">Purpose: </span>
                      {s.purpose}
                    </div>
                    <div>
                      <span className="font-bold text-slate-800">Expected Benefit: </span>
                      {s.expected_benefit}
                    </div>
                  </div>

                  <div className="mt-4 flex flex-wrap gap-3 text-xs">
                    <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1 font-semibold text-slate-700">
                      <Clock className="h-3.5 w-3.5 text-cyanbrand-600" />
                      Est. +{s.estimated_days} day(s)
                    </span>
                    <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1 font-semibold text-slate-700">
                      <Coins className="h-3.5 w-3.5 text-electric-600" />
                      Est. +{formatCurrency(s.estimated_cost, cur)}
                    </span>
                  </div>

                  {s.suggested_deliverables?.length > 0 && (
                    <div className="mt-3 rounded-xl bg-slate-50 p-3">
                      <div className="text-[11px] font-bold uppercase text-slate-500 mb-1">
                        Suggested Deliverables
                      </div>
                      <ul className="space-y-1 text-xs text-slate-600">
                        {s.suggested_deliverables.map((d, di) => (
                          <li key={di}>• {d.title}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>

                <div className="mt-5 pt-3 border-t border-slate-100">
                  <button
                    type="button"
                    onClick={() => handleConvertToProposal(s)}
                    className="btn-primary w-full text-xs"
                  >
                    Convert to Feature Proposal
                    <ArrowRight className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </>
      ) : null}
    </div>
  )
}
