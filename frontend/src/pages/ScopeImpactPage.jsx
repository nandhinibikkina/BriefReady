import React, { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Activity, ArrowRight, Calculator, Edit3, Save, Sparkles } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { projectsAPI, proposalsAPI } from '../services/api'
import ProjectSelectorBar from '../components/common/ProjectSelectorBar'
import ScopeImpactCard from '../components/scope/ScopeImpactCard'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import { extractErrorMessage, formatCurrency } from '../utils/formatters'

export default function ScopeImpactPage() {
  const { user, refreshUser } = useAuth()
  const navigate = useNavigate()

  const [projects, setProjects] = useState([])
  const [selectedId, setSelectedId] = useState('')
  const [proposals, setProposals] = useState([])

  // Backend AI Feature Cost Simulator inputs
  const [simTitle, setSimTitle] = useState('')
  const [simDescription, setSimDescription] = useState('')
  const [simRate, setSimRate] = useState(user?.hourly_rate ?? '')
  const [simDailyHours, setSimDailyHours] = useState(user?.daily_working_hours ?? 6)
  const [saveRate, setSaveRate] = useState(false)
  const [analyzing, setAnalyzing] = useState(false)
  const [analysisResult, setAnalysisResult] = useState(null)

  const [editingId, setEditingId] = useState(null)
  const [editDays, setEditDays] = useState(0)
  const [editCost, setEditCost] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadProposals = async (pid) => {
    if (!pid) {
      setProposals([])
      return
    }
    const list = await proposalsAPI.listByProject(pid)
    setProposals(list)
  }

  useEffect(() => {
    setLoading(true)
    projectsAPI
      .list({ include_archived: false })
      .then(async (list) => {
        setProjects(list)
        const pid = list[0]?.id || ''
        setSelectedId(pid)
        if (pid) await loadProposals(pid)
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  const activeProject = projects.find((p) => p.id === selectedId)
  const approvedTotal = proposals
    .filter((p) => p.status === 'approved')
    .reduce((acc, p) => acc + Number(p.estimated_cost || 0), 0)

  const handleAnalyze = async (e) => {
    e.preventDefault()
    if (!selectedId || !simTitle.trim() || !simDescription.trim()) return
    setAnalyzing(true)
    setError('')
    try {
      const payload = {
        title: simTitle.trim(),
        description: simDescription.trim(),
        daily_working_hours: Number(simDailyHours || 6),
        save_rate_to_profile: Boolean(saveRate),
      }
      if (simRate !== '' && Number(simRate) > 0) {
        payload.hourly_rate = Number(simRate)
      }
      const res = await proposalsAPI.analyzeFeature(selectedId, payload)
      setAnalysisResult(res)
      if (saveRate) {
        refreshUser?.().catch(() => {})
      }
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setAnalyzing(false)
    }
  }

  const handleCreateFromAnalysis = () => {
    if (!selectedId || !analysisResult) return
    navigate(`/projects/${selectedId}/proposals`, {
      state: {
        prefillProposal: {
          title: simTitle.trim(),
          description: simDescription.trim(),
          reason: 'Requested scope enhancement analyzed in Scope Impact Analyzer.',
          client_benefits: `Delivers ${simTitle.trim()} capability cleanly separated from original project scope.`,
          work_breakdown: analysisResult.work_breakdown,
          hourly_rate: analysisResult.hourly_rate ?? simRate,
          daily_working_hours: analysisResult.daily_working_hours,
          estimated_days: analysisResult.estimated_days,
          estimated_cost: analysisResult.additional_feature_cost,
          ai_estimation_explanation: analysisResult.ai_estimation_explanation,
          additional_deliverables: analysisResult.suggested_deliverables || [],
        },
      },
    })
  }

  const handleSaveEstimates = async (p) => {
    try {
      await proposalsAPI.update(p.project_id, p.id, {
        estimated_days: Number(editDays),
        estimated_cost: Number(editCost),
      })
      setEditingId(null)
      await loadProposals(selectedId)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const simulatedImpact =
    activeProject && analysisResult
      ? {
          is_estimate: true,
          estimate_label:
            'AI FEATURE ESTIMATE — Official project budget and deadline will not change until client approval.',
          currency: activeProject.currency || '₹',
          original_project_budget: analysisResult.original_project_budget,
          current_budget: analysisResult.current_project_budget,
          additional_cost: analysisResult.additional_feature_cost,
          estimated_updated_budget: analysisResult.estimated_updated_budget,
          budget_increase_percent:
            analysisResult.current_project_budget > 0
              ? Math.round((analysisResult.additional_feature_cost / analysisResult.current_project_budget) * 1000) / 10
              : 0,
          estimated_development_hours: analysisResult.estimated_development_hours,
          hourly_rate: analysisResult.hourly_rate,
          daily_working_hours: analysisResult.daily_working_hours,
          additional_working_days: analysisResult.additional_working_days,
          work_breakdown: analysisResult.work_breakdown,
          ai_estimation_explanation: analysisResult.ai_estimation_explanation,
          current_duration_days: Number(activeProject.duration_days || 0),
          additional_days: analysisResult.estimated_days,
          estimated_updated_duration_days: Number(activeProject.duration_days || 0) + analysisResult.estimated_days,
          current_deadline: activeProject.deadline,
          estimated_updated_deadline: activeProject.deadline,
          additional_deliverables_count: (analysisResult.suggested_deliverables || []).length,
          additional_deliverables: analysisResult.suggested_deliverables || [],
          overall_impact_level:
            analysisResult.estimated_days >= 5 ? 'High' : analysisResult.estimated_days >= 2 ? 'Medium' : 'Low',
        }
      : null

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Scope Impact Analyzer</h1>
        <p className="text-sm text-slate-500">
          Analyze proposed feature additions into development hours, calculate exact cost (Hours × Hourly Rate), and review official budget updates.
        </p>
      </div>

      <ProjectSelectorBar
        projects={projects}
        selectedId={selectedId}
        onChange={async (pid) => {
          setSelectedId(pid)
          setAnalysisResult(null)
          await loadProposals(pid)
        }}
        emptyActionTo="/freelancer/requests"
        emptyActionLabel="Review Incoming Requests"
      />

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {/* Project Budget Summary */}
      {activeProject && (
        <div className="grid sm:grid-cols-3 gap-4">
          <div className="saas-card p-4">
            <div className="text-xs font-semibold text-slate-500">Original Project Budget</div>
            <div className="mt-1 text-xl font-extrabold text-slate-900">
              {formatCurrency(activeProject.original_budget ?? activeProject.budget, activeProject.currency)}
            </div>
            <div className="text-[11px] text-slate-400">Locked client baseline</div>
          </div>
          <div className="saas-card p-4">
            <div className="text-xs font-semibold text-slate-500">Approved Additional Features Cost</div>
            <div className="mt-1 text-xl font-extrabold text-emerald-700">
              +{formatCurrency(approvedTotal, activeProject.currency)}
            </div>
            <div className="text-[11px] text-slate-400">
              Pending &amp; rejected proposals excluded
            </div>
          </div>
          <div className="saas-card p-4 border-l-4 border-l-electric-600">
            <div className="text-xs font-semibold text-slate-500">Current Official Project Budget</div>
            <div className="mt-1 text-xl font-extrabold text-electric-700">
              {formatCurrency(activeProject.budget, activeProject.currency)}
            </div>
            <div className="text-[11px] text-slate-400">Original + Approved additions</div>
          </div>
        </div>
      )}

      {/* AI Feature Cost & Scope Impact Analyzer Form */}
      {activeProject && (
        <form onSubmit={handleAnalyze} className="saas-card p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-electric-600" />
            <h2 className="text-base font-bold text-slate-900">AI Additional Feature Cost Analyzer</h2>
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Proposed Feature Name</label>
              <input
                type="text"
                required
                value={simTitle}
                onChange={(e) => setSimTitle(e.target.value)}
                placeholder="e.g., Wishlist or Product Reviews"
                className="input-field"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Hourly Rate ({activeProject.currency}/hr)
                </label>
                <input
                  type="number"
                  min="1"
                  step="50"
                  value={simRate}
                  onChange={(e) => setSimRate(e.target.value)}
                  placeholder="e.g., 500"
                  className="input-field"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Daily Hours
                </label>
                <input
                  type="number"
                  min="1"
                  max="16"
                  step="0.5"
                  value={simDailyHours}
                  onChange={(e) => setSimDailyHours(e.target.value)}
                  className="input-field"
                />
              </div>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Feature Description</label>
            <textarea
              rows={2}
              required
              value={simDescription}
              onChange={(e) => setSimDescription(e.target.value)}
              placeholder="Describe the proposed functionality (e.g., Allow shoppers to save favorite products to a wishlist page)..."
              className="input-field"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="inline-flex items-center gap-2 text-xs text-slate-600 cursor-pointer">
              <input
                type="checkbox"
                checked={saveRate}
                onChange={(e) => setSaveRate(e.target.checked)}
              />
              Save hourly rate &amp; daily hours to my freelancer profile
            </label>

            <button type="submit" disabled={analyzing} className="btn-primary text-xs">
              <Calculator className="h-4 w-4" />
              {analyzing ? 'Analyzing Effort & Cost...' : 'Analyze Feature Impact'}
            </button>
          </div>

          {simulatedImpact && (
            <div className="space-y-3 pt-2">
              {!analysisResult.hourly_rate_configured && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs font-medium text-amber-800">
                  No hourly rate is configured yet. Enter your hourly rate above and re-run to compute Additional Feature Cost (`{analysisResult.estimated_development_hours} hrs × Hourly Rate`).
                </div>
              )}
              <ScopeImpactCard impact={simulatedImpact} />
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={handleCreateFromAnalysis}
                  className="btn-cyan text-xs"
                >
                  Create Feature Proposal from Analysis
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}
        </form>
      )}

      {/* Existing Proposal Impact Breakdown */}
      {selectedId && !loading && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-slate-900">Proposal Impact Breakdown</h2>
            <Link to={`/projects/${selectedId}/proposals`} className="btn-secondary text-xs">
              Manage Feature Proposals
            </Link>
          </div>

          {proposals.length === 0 ? (
            <EmptyState
              icon={Activity}
              title="No feature proposals for this project yet"
              description="Analyze a feature above or create a proposal to track its effort, cost, and budget impact."
            />
          ) : (
            proposals.map((p) => (
              <div key={p.id} className="saas-card p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-bold text-slate-900">{p.title}</h3>
                    <StatusBadge status={p.status} />
                  </div>
                  {(p.status === 'draft' || p.status === 'modification_requested') &&
                    (editingId === p.id ? (
                      <div className="flex items-center gap-2 text-xs">
                        <input
                          type="number"
                          min="0"
                          value={editDays}
                          onChange={(e) => setEditDays(e.target.value)}
                          className="input-field py-1 w-20 text-xs"
                          aria-label="Days"
                        />
                        <span>d</span>
                        <input
                          type="number"
                          min="0"
                          value={editCost}
                          onChange={(e) => setEditCost(e.target.value)}
                          className="input-field py-1 w-28 text-xs"
                          aria-label="Cost"
                        />
                        <button
                          type="button"
                          onClick={() => handleSaveEstimates(p)}
                          className="btn-primary py-1.5 px-3 text-xs"
                        >
                          <Save className="h-3.5 w-3.5" /> Save
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingId(p.id)
                          setEditDays(p.estimated_days)
                          setEditCost(p.estimated_cost)
                        }}
                        className="btn-secondary py-1.5 text-xs"
                      >
                        <Edit3 className="h-3.5 w-3.5" /> Edit Estimates
                      </button>
                    ))}
                </div>
                <ScopeImpactCard impact={p.impact_analysis} />
              </div>
            ))
          )}
        </div>
      )}
    </div>
  )
}
