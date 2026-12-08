import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  GitCompare,
  Layers,
  Send,
  ShieldAlert,
  Sparkles,
  XCircle,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { projectsAPI, scopeChangesAPI } from '../services/api'
import AIBadge from '../components/common/AIBadge'
import EmptyState from '../components/common/EmptyState'
import Modal from '../components/common/Modal'
import ProjectSelectorBar from '../components/common/ProjectSelectorBar'
import StatusBadge from '../components/common/StatusBadge'
import { extractErrorMessage, formatCurrency, formatDateTime } from '../utils/formatters'

export default function ScopeChangeDetectorPage() {
  const { id: routeProjectId } = useParams()
  const { user } = useAuth()
  const isFreelancer = String(user?.role || '').trim().toLowerCase() === 'freelancer'

  const [projects, setProjects] = useState([])
  const [selectedId, setSelectedId] = useState(routeProjectId || '')
  const [project, setProject] = useState(null)
  const [scopeChanges, setScopeChanges] = useState([])
  const [approvals, setApprovals] = useState([])
  const [requestedChange, setRequestedChange] = useState('')
  const [requesterNotes, setRequesterNotes] = useState('')
  const [loading, setLoading] = useState(true)
  const [analyzing, setAnalyzing] = useState(false)
  const [submittingId, setSubmittingId] = useState('')
  const [proposalModal, setProposalModal] = useState(null)
  const [proposalDraft, setProposalDraft] = useState({
    title: '',
    description: '',
    reason: '',
    client_benefits: '',
    estimated_days: 0,
    estimated_cost: 0,
  })
  const [decisionModal, setDecisionModal] = useState(null) // { sc, decision }
  const [decisionComments, setDecisionComments] = useState('')
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')

  const loadData = async (pid) => {
    if (!pid) {
      setProject(null)
      setScopeChanges([])
      setApprovals([])
      return
    }
    const [proj, scList, appList] = await Promise.all([
      projectsAPI.get(pid),
      scopeChangesAPI.list(pid),
      scopeChangesAPI.approvals(pid).catch(() => []),
    ])
    setProject(proj)
    setScopeChanges(scList)
    setApprovals(appList)
  }

  useEffect(() => {
    setLoading(true)
    projectsAPI
      .list({ include_archived: false })
      .then(async (list) => {
        setProjects(list)
        const activeId = routeProjectId || selectedId || list[0]?.id || ''
        setSelectedId(activeId)
        if (activeId) await loadData(activeId)
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [routeProjectId])

  const handleAnalyze = async (e) => {
    e.preventDefault()
    if (!selectedId || requestedChange.trim().length < 5) {
      setError('Describe the requested feature or scope change (at least 5 characters).')
      return
    }
    setAnalyzing(true)
    setMsg('')
    setError('')
    try {
      await scopeChangesAPI.analyze(selectedId, {
        requested_change: requestedChange.trim(),
        requester_notes: requesterNotes.trim(),
      })
      setRequestedChange('')
      setRequesterNotes('')
      await loadData(selectedId)
      setMsg('AI Scope Change Analysis completed. Official scope remains unchanged until client approval.')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setAnalyzing(false)
    }
  }

  const openSubmitProposalModal = (sc) => {
    const draft = sc.analysis?.proposed_scope_change || {}
    setProposalDraft({
      title: draft.title || 'Scope Change Proposal',
      description: draft.description || sc.requested_change,
      reason: draft.reason || 'Requested beyond original approved scope.',
      client_benefits: draft.client_benefits || 'Adds requested feature safely.',
      estimated_days: draft.estimated_days ?? sc.analysis?.estimated_additional_days ?? 0,
      estimated_cost: draft.estimated_cost ?? sc.analysis?.estimated_additional_cost ?? 0,
    })
    setProposalModal(sc)
  }

  const handleSubmitProposal = async (e) => {
    e.preventDefault()
    if (!proposalModal) return
    setSubmittingId(proposalModal.id)
    setError('')
    setMsg('')
    try {
      await scopeChangesAPI.submitProposal(selectedId, proposalModal.id, {
        ...proposalDraft,
        estimated_days: Number(proposalDraft.estimated_days || 0),
        estimated_cost: Number(proposalDraft.estimated_cost || 0),
      })
      setProposalModal(null)
      await loadData(selectedId)
      setMsg('Scope Change Proposal submitted to the client for explicit approval.')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSubmittingId('')
    }
  }

  const handleClientDecision = async (e) => {
    e.preventDefault()
    if (!decisionModal) return
    setSubmittingId(decisionModal.sc.id)
    setError('')
    setMsg('')
    try {
      await scopeChangesAPI.decide(selectedId, decisionModal.sc.id, {
        decision: decisionModal.decision,
        comments: decisionComments,
      })
      setDecisionModal(null)
      setDecisionComments('')
      await loadData(selectedId)
      setMsg(
        decisionModal.decision === 'approved'
          ? 'Scope change approved! Official scope, budget, deadline, and version history have been updated.'
          : 'Decision recorded. Official project scope remains unchanged.'
      )
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSubmittingId('')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          {routeProjectId && (
            <Link
              to={`/projects/${routeProjectId}`}
              className="mb-1 inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-slate-900"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Back to {project?.name || 'Project'}
            </Link>
          )}
          <h1 className="text-2xl font-bold text-slate-900">AI Scope Change Detector</h1>
          <p className="text-sm text-slate-500">
            Compare new feature requests against the original approved scope, estimate time &amp; cost impact, and manage explicit client approvals.
          </p>
        </div>

        {selectedId && (
          <div className="flex flex-wrap gap-2">
            <Link to={`/projects/${selectedId}/comparison`} className="btn-secondary text-xs">
              <GitCompare className="h-4 w-4" />
              Original vs Updated Scope
            </Link>
            <Link to={`/projects/${selectedId}/versions`} className="btn-secondary text-xs">
              <Layers className="h-4 w-4" />
              Version History
            </Link>
          </div>
        )}
      </div>

      {!routeProjectId && (
        <ProjectSelectorBar
          projects={projects}
          selectedId={selectedId}
          onChange={async (pid) => {
            setSelectedId(pid)
            setLoading(true)
            try {
              await loadData(pid)
            } finally {
              setLoading(false)
            }
          }}
          emptyActionTo={isFreelancer ? '/freelancer/requests' : '/find-freelancers'}
          emptyActionLabel={isFreelancer ? 'Review Incoming Requests' : 'Find Freelancers'}
        />
      )}

      <div className="flex items-center gap-2.5 rounded-xl border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs font-medium text-amber-800">
        <ShieldAlert className="h-4 w-4 shrink-0 text-amber-600" />
        <span>
          AI never approves scope changes automatically. Official project scope, budget, and deadline only update upon explicit client approval.
        </span>
      </div>

      {msg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{msg}</span>
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {selectedId && (
        <form onSubmit={handleAnalyze} className="saas-card p-6 space-y-4">
          <h2 className="text-base font-bold text-slate-900">
            {isFreelancer ? 'Analyze New Client Feature Request Against Approved Scope' : 'Request Additional Feature / Scope Change'}
          </h2>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Additional Feature / Change Request Description
            </label>
            <textarea
              rows={3}
              required
              value={requestedChange}
              onChange={(e) => setRequestedChange(e.target.value)}
              placeholder="e.g., Please add product reviews with star ratings, a customer wishlist, and coupon codes at checkout."
              className="input-field text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Optional Context / Priority Notes
            </label>
            <input
              type="text"
              value={requesterNotes}
              onChange={(e) => setRequesterNotes(e.target.value)}
              placeholder="e.g., Needed before marketing launch..."
              className="input-field text-xs"
            />
          </div>
          <button type="submit" disabled={analyzing} className="btn-primary text-xs">
            <Sparkles className="h-4 w-4" />
            {analyzing ? 'Analyzing Against Approved Scope...' : 'Detect Scope Impact'}
          </button>
        </form>
      )}

      {loading ? (
        <div className="flex h-40 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
        </div>
      ) : scopeChanges.length === 0 ? (
        <EmptyState
          icon={AlertTriangle}
          title="No scope change analyses yet"
          description="Submit an additional feature request above to compare it with the original approved scope and estimate impact."
        />
      ) : (
        <div className="space-y-5">
          {scopeChanges.map((sc) => {
            const a = sc.analysis || {}
            const comp = a.comparison || {}
            return (
              <div key={sc.id} className="saas-card p-6 space-y-4">
                <div className="flex flex-col md:flex-row md:items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-lg font-bold text-slate-900">
                        {a.proposed_scope_change?.title || 'Scope Change Analysis'}
                      </h3>
                      <StatusBadge status={sc.status} />
                      {a.is_scope_change ? (
                        <span className="rounded-full bg-rose-50 px-2.5 py-0.5 text-[10px] font-bold text-rose-700">
                          Out-of-Scope Addition
                        </span>
                      ) : (
                        <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700">
                          Covered in Scope
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Requested by {sc.requester_name} ({sc.requester_role}) · {formatDateTime(sc.created_at)}
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {isFreelancer && (sc.status === 'analyzed' || sc.status === 'modification_requested') && (
                      <button
                        type="button"
                        onClick={() => openSubmitProposalModal(sc)}
                        className="btn-primary text-xs"
                      >
                        <Send className="h-3.5 w-3.5" />
                        Submit Scope Change Proposal
                      </button>
                    )}

                    {!isFreelancer && sc.status === 'pending_client_approval' && (
                      <>
                        <button
                          type="button"
                          onClick={() => {
                            setDecisionComments('')
                            setDecisionModal({ sc, decision: 'approved' })
                          }}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                        >
                          <CheckCircle2 className="h-4 w-4" /> Approve
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setDecisionComments('')
                            setDecisionModal({ sc, decision: 'rejected' })
                          }}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-rose-700"
                        >
                          <XCircle className="h-4 w-4" /> Reject
                        </button>
                      </>
                    )}
                  </div>
                </div>

                <AIBadge aiMode={sc.ai_mode} aiModel={sc.ai_model} notice={sc.ai_notice} />

                <div className="rounded-xl bg-slate-50 p-3.5 text-xs">
                  <div className="font-bold text-slate-700 mb-1">Requested Change</div>
                  <p className="text-slate-800">{sc.requested_change}</p>
                  <p className="mt-2 text-slate-600">{a.summary}</p>
                </div>

                {/* Comparison Grid */}
                <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                  <div className="rounded-xl border border-slate-200 p-3.5">
                    <div className="font-bold text-slate-700 mb-1.5">Original Approved Scope</div>
                    <ul className="space-y-1 text-slate-600">
                      {(comp.original_approved_scope || []).slice(0, 5).map((item, i) => (
                        <li key={i}>• {item}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-xl border border-electric-200 bg-electric-50/30 p-3.5">
                    <div className="font-bold text-electric-800 mb-1.5">Newly Requested Features</div>
                    <ul className="space-y-1 text-slate-700">
                      {(comp.newly_requested_features || []).map((item, i) => (
                        <li key={i}>• {item}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-xl border border-amber-200 bg-amber-50/30 p-3.5">
                    <div className="font-bold text-amber-800 mb-1.5">Additional Work &amp; Affected Deliverables</div>
                    <ul className="space-y-1 text-slate-700">
                      {(a.affected_deliverables || []).map((item, i) => (
                        <li key={i}>• {item}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-xl border border-cyanbrand-100 bg-cyanbrand-50/40 p-3.5 space-y-2">
                    <div className="font-bold text-slate-800">Estimated Time &amp; Cost Impact</div>
                    <p className="text-slate-700">
                      Time: <strong className="text-cyanbrand-600">+{a.estimated_additional_days} day(s)</strong>
                    </p>
                    <p className="text-slate-700">
                      Cost:{' '}
                      <strong className="text-electric-600">
                        +{formatCurrency(a.estimated_additional_cost, project?.currency)}
                      </strong>
                    </p>
                    <p className="text-[11px] text-slate-500">{a.time_impact_explanation}</p>
                  </div>
                </div>

                {/* Feature-by-feature Inclusion Assessment */}
                {a.feature_assessments?.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-xs font-bold text-slate-700">Feature Inclusion Assessment</div>
                    <div className="grid sm:grid-cols-2 gap-2 text-xs">
                      {a.feature_assessments.map((fa, fi) => (
                        <div key={fi} className="rounded-xl border border-slate-200/80 p-3 space-y-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold text-slate-900">{fa.feature_name}</span>
                            <StatusBadge status={fa.inclusion_status} />
                          </div>
                          <p className="text-slate-600">{fa.explanation}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {sc.client_comments && (
                  <div className="rounded-xl bg-slate-50 border border-slate-200 px-3.5 py-2.5 text-xs text-slate-700">
                    <strong>Client Decision ({sc.decided_by_name}):</strong> {sc.client_comments}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}

      {approvals.length > 0 && (
        <div className="saas-card p-5 space-y-3">
          <h2 className="text-base font-bold text-slate-900">Recorded Scope Approvals</h2>
          <div className="divide-y divide-slate-100 text-xs">
            {approvals.map((ap) => (
              <div key={ap.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <StatusBadge status={ap.decision} />
                  <span className="font-semibold text-slate-800">{ap.approval_type.replace(/_/g, ' ')}</span>
                  <span className="text-slate-500">by {ap.decided_by_name}</span>
                  {ap.version_number && (
                    <span className="rounded bg-navy-900 px-2 py-0.5 text-[10px] font-bold text-white">
                      Version {ap.version_number}
                    </span>
                  )}
                </div>
                <span className="text-slate-400">{formatDateTime(ap.created_at)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Freelancer Submit Proposal Modal */}
      <Modal
        open={Boolean(proposalModal)}
        onClose={() => setProposalModal(null)}
        title="Submit Scope Change Proposal to Client"
        subtitle="Adjust estimates if needed before sending to the client. Official scope updates only on client approval."
        maxWidth="max-w-xl"
      >
        <form onSubmit={handleSubmitProposal} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Proposal Title</label>
            <input
              type="text"
              required
              value={proposalDraft.title}
              onChange={(e) => setProposalDraft({ ...proposalDraft, title: e.target.value })}
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Description</label>
            <textarea
              rows={2}
              required
              value={proposalDraft.description}
              onChange={(e) => setProposalDraft({ ...proposalDraft, description: e.target.value })}
              className="input-field"
            />
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Additional Days</label>
              <input
                type="number"
                min="0"
                value={proposalDraft.estimated_days}
                onChange={(e) => setProposalDraft({ ...proposalDraft, estimated_days: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Additional Cost ({project?.currency || '₹'})
              </label>
              <input
                type="number"
                min="0"
                step="any"
                value={proposalDraft.estimated_cost}
                onChange={(e) => setProposalDraft({ ...proposalDraft, estimated_cost: e.target.value })}
                className="input-field"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setProposalModal(null)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={Boolean(submittingId)} className="btn-primary">
              <Send className="h-4 w-4" />
              {submittingId ? 'Submitting...' : 'Submit to Client'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Client Decision Modal */}
      <Modal
        open={Boolean(decisionModal)}
        onClose={() => setDecisionModal(null)}
        title={
          decisionModal?.decision === 'approved' ? 'Approve Scope Change Proposal' : 'Reject Scope Change Proposal'
        }
        subtitle={
          decisionModal?.decision === 'approved'
            ? 'Approving creates a new Scope Version and updates official budget, deadline, and deliverables.'
            : 'Rejecting keeps official project scope, budget, and deadline completely unchanged.'
        }
        maxWidth="max-w-md"
      >
        <form onSubmit={handleClientDecision} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Comments (Optional)</label>
            <textarea
              rows={3}
              value={decisionComments}
              onChange={(e) => setDecisionComments(e.target.value)}
              placeholder="Add approval notes or reason..."
              className="input-field"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setDecisionModal(null)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={Boolean(submittingId)} className="btn-primary">
              Confirm Decision
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
