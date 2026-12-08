import React, { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  AlertCircle,
  ArrowLeft,
  BrainCircuit,
  CheckCircle2,
  Clock,
  FileCheck2,
  HelpCircle,
  History,
  MessageSquareQuote,
  RefreshCw,
  Send,
  Sparkles,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { analysisAPI, clarificationsAPI, projectsAPI } from '../services/api'
import AIBadge from '../components/common/AIBadge'
import EmptyState from '../components/common/EmptyState'
import ProjectSelectorBar from '../components/common/ProjectSelectorBar'
import StatusBadge from '../components/common/StatusBadge'
import { extractErrorMessage, formatDateTime } from '../utils/formatters'

export default function RequirementAnalysisPage() {
  const { id: routeProjectId } = useParams()
  const { user } = useAuth()
  const isFreelancer = String(user?.role || '').trim().toLowerCase() === 'freelancer'

  const [projects, setProjects] = useState([])
  const [selectedId, setSelectedId] = useState(routeProjectId || '')
  const [project, setProject] = useState(null)
  const [analysis, setAnalysis] = useState(null)
  const [memoryData, setMemoryData] = useState(null)
  const [historyItems, setHistoryItems] = useState([])
  const [rawInput, setRawInput] = useState('')
  const [activeTab, setActiveTab] = useState('requirements') // requirements | ambiguities | questions | memory
  const [statusFilter, setStatusFilter] = useState('all')
  const [selectedQuestions, setSelectedQuestions] = useState({})
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [sendingQuestions, setSendingQuestions] = useState(false)
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')

  const loadProjectData = async (pid) => {
    if (!pid) {
      setProject(null)
      setAnalysis(null)
      setMemoryData(null)
      setHistoryItems([])
      return
    }
    const [proj, srcReq, mem, hist] = await Promise.all([
      projectsAPI.get(pid),
      projectsAPI.sourceRequest(pid).catch(() => null),
      analysisAPI.memory(pid).catch(() => null),
      analysisAPI.history(pid).catch(() => []),
    ])
    setProject(proj)
    setMemoryData(mem)
    setHistoryItems(hist || [])
    if (srcReq?.formatted_text) {
      setRawInput(srcReq.formatted_text)
    } else if (proj?.description) {
      setRawInput(proj.description)
    }
    try {
      const a = await analysisAPI.get(pid)
      setAnalysis(a)
      if (a?.raw_client_request) setRawInput(a.raw_client_request)
      const qSel = {}
      ;(a?.generated_questions || []).forEach((_, idx) => {
        qSel[idx] = true
      })
      setSelectedQuestions(qSel)
    } catch (err) {
      if (err?.response?.status === 404) {
        setAnalysis(null)
      } else {
        throw err
      }
    }
  }

  useEffect(() => {
    setLoading(true)
    setError('')
    projectsAPI
      .list({ include_archived: false })
      .then(async (list) => {
        setProjects(list)
        const activeId = routeProjectId || selectedId || list[0]?.id || ''
        setSelectedId(activeId)
        if (activeId) await loadProjectData(activeId)
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [routeProjectId])

  const handleProjectChange = async (pid) => {
    setSelectedId(pid)
    setLoading(true)
    setMsg('')
    setError('')
    try {
      await loadProjectData(pid)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  const handleRunAnalysis = async (reanalyzeAnswers = false) => {
    if (!selectedId) return
    setRunning(true)
    setMsg('')
    setError('')
    try {
      const res = reanalyzeAnswers
        ? await analysisAPI.reanalyzeWithAnswers(selectedId, true)
        : await analysisAPI.analyze(selectedId, rawInput || null, true)
      setAnalysis(res)
      const qSel = {}
      ;(res?.generated_questions || []).forEach((_, idx) => {
        qSel[idx] = true
      })
      setSelectedQuestions(qSel)
      const [mem, hist] = await Promise.all([
        analysisAPI.memory(selectedId).catch(() => null),
        analysisAPI.history(selectedId).catch(() => []),
      ])
      setMemoryData(mem)
      setHistoryItems(hist || [])
      setMsg(
        reanalyzeAnswers
          ? 'Requirement analysis & draft brief updated with latest client clarification answers.'
          : 'AI Requirement Analysis completed.'
      )
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setRunning(false)
    }
  }

  const handleSendSelectedQuestions = async () => {
    if (!selectedId || !analysis?.generated_questions?.length) return
    const toSend = analysis.generated_questions
      .filter((_, idx) => selectedQuestions[idx])
      .map((q) => ({ question: q.question, context: q.context || q.target_area }))
    if (toSend.length === 0) {
      setError('Select at least one clarification question to send.')
      return
    }
    setSendingQuestions(true)
    setMsg('')
    setError('')
    try {
      await clarificationsAPI.create(selectedId, toSend)
      setMsg(`Sent ${toSend.length} clarification question(s) to the client.`)
      const mem = await analysisAPI.memory(selectedId).catch(() => null)
      setMemoryData(mem)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSendingQuestions(false)
    }
  }

  const classified = analysis?.extraction?.classified_requirements || []
  const filteredClassified = useMemo(() => {
    if (statusFilter === 'all') return classified
    return classified.filter((c) => c.status === statusFilter)
  }, [classified, statusFilter])

  const counts = useMemo(() => {
    return {
      Confirmed: classified.filter((c) => c.status === 'Confirmed').length,
      Unclear: classified.filter((c) => c.status === 'Unclear').length,
      Missing: classified.filter((c) => c.status === 'Missing').length,
      'Needs Client Confirmation': classified.filter((c) => c.status === 'Needs Client Confirmation').length,
    }
  }, [classified])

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
          <h1 className="text-2xl font-bold text-slate-900">AI Requirement Analysis &amp; Memory</h1>
          <p className="text-sm text-slate-500">
            Extract structured requirements with verbatim evidence, detect ambiguities and missing details, and track project-isolated conversation memory.
          </p>
        </div>

        {selectedId && isFreelancer && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={running}
              onClick={() => handleRunAnalysis(false)}
              className="btn-primary text-xs"
            >
              {running ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {analysis ? 'Re-Run Analysis' : 'Analyze Project Requirements'}
            </button>
            <button
              type="button"
              disabled={running}
              onClick={() => handleRunAnalysis(true)}
              className="btn-cyan text-xs"
            >
              <RefreshCw className={`h-4 w-4 ${running ? 'animate-spin' : ''}`} />
              Update with Client Answers
            </button>
            <Link to={`/projects/${selectedId}/brief-generator`} className="btn-secondary text-xs">
              <FileCheck2 className="h-4 w-4" />
              Brief Generator
            </Link>
          </div>
        )}
      </div>

      {!routeProjectId && (
        <ProjectSelectorBar
          projects={projects}
          selectedId={selectedId}
          onChange={handleProjectChange}
          emptyActionTo={isFreelancer ? '/freelancer/requests' : '/find-freelancers'}
          emptyActionLabel={isFreelancer ? 'Review Incoming Requests' : 'Find Freelancers'}
        />
      )}

      {msg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{msg}</span>
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {isFreelancer && selectedId && (
        <div className="saas-card p-5 space-y-3">
          <label className="block text-xs font-semibold text-slate-700">
            Client Project Description Input (Preserved &amp; Grounded)
          </label>
          <textarea
            rows={3}
            value={rawInput}
            onChange={(e) => setRawInput(e.target.value)}
            placeholder="Client project description and requirements..."
            className="input-field text-xs"
          />
        </div>
      )}

      {loading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
        </div>
      ) : !analysis ? (
        <EmptyState
          icon={BrainCircuit}
          title="No requirement analysis generated yet"
          description={
            isFreelancer
              ? 'Click "Analyze Project Requirements" above to classify requirements, detect ambiguities, and generate clarification questions.'
              : 'Your freelancer has not run the AI Requirement Analysis on this project yet.'
          }
          action={
            isFreelancer &&
            selectedId && (
              <button type="button" onClick={() => handleRunAnalysis(false)} className="btn-primary">
                <Sparkles className="h-4 w-4" />
                Analyze Project Requirements
              </button>
            )
          }
        />
      ) : (
        <div className="space-y-5">
          <AIBadge aiMode={analysis.ai_mode} aiModel={analysis.ai_model} notice={analysis.ai_notice} />

          {/* Summary KPI Row */}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <div className="saas-card p-4">
              <div className="text-[11px] font-semibold uppercase text-emerald-600">Confirmed</div>
              <div className="mt-1 text-2xl font-extrabold text-slate-900">{counts.Confirmed}</div>
            </div>
            <div className="saas-card p-4">
              <div className="text-[11px] font-semibold uppercase text-amber-600">Unclear</div>
              <div className="mt-1 text-2xl font-extrabold text-slate-900">{counts.Unclear}</div>
            </div>
            <div className="saas-card p-4">
              <div className="text-[11px] font-semibold uppercase text-rose-600">Missing</div>
              <div className="mt-1 text-2xl font-extrabold text-slate-900">{counts.Missing}</div>
            </div>
            <div className="saas-card p-4">
              <div className="text-[11px] font-semibold uppercase text-cyanbrand-600">Needs Confirmation</div>
              <div className="mt-1 text-2xl font-extrabold text-slate-900">
                {counts['Needs Client Confirmation']}
              </div>
            </div>
            <div className="saas-card p-4">
              <div className="text-[11px] font-semibold uppercase text-electric-600">Client Answers Used</div>
              <div className="mt-1 text-2xl font-extrabold text-slate-900">
                {analysis.answers_incorporated_count || 0}
              </div>
            </div>
          </div>

          {/* Sub-navigation tabs */}
          <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
            {[
              { id: 'requirements', label: `Classified Requirements (${classified.length})` },
              {
                id: 'ambiguities',
                label: `Ambiguities & Missing Info (${
                  (analysis.ambiguity_detection?.ambiguities?.length || 0) +
                  (analysis.missing_info_detection?.missing_items?.length || 0)
                })`,
              },
              {
                id: 'questions',
                label: `Clarification Questions (${analysis.generated_questions?.length || 0})`,
              },
              {
                id: 'memory',
                label: `Project Memory & History (${memoryData?.timeline?.length || 0})`,
              },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setActiveTab(t.id)}
                className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                  activeTab === t.id
                    ? 'bg-navy-900 text-white'
                    : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {activeTab === 'requirements' && (
            <div className="space-y-5">
              {/* Extracted Project Overview Grid */}
              <div className="grid md:grid-cols-3 gap-4 text-xs">
                <div className="saas-card p-4">
                  <div className="font-bold text-slate-700 mb-1">Budget &amp; Deadline</div>
                  <p className="text-slate-600">
                    Budget: <strong className="text-slate-900">{analysis.extraction.budget}</strong>
                  </p>
                  <p className="text-slate-600 mt-1">
                    Deadline: <strong className="text-slate-900">{analysis.extraction.deadline}</strong>
                  </p>
                </div>
                <div className="saas-card p-4">
                  <div className="font-bold text-slate-700 mb-1">Technologies &amp; Integrations</div>
                  <p className="text-slate-600">
                    Tech:{' '}
                    {analysis.extraction.required_technologies?.length
                      ? analysis.extraction.required_technologies.join(', ')
                      : 'Not specified'}
                  </p>
                  <p className="text-slate-600 mt-1">
                    Integrations:{' '}
                    {analysis.extraction.third_party_integrations?.length
                      ? analysis.extraction.third_party_integrations.join(', ')
                      : 'None confirmed'}
                  </p>
                </div>
                <div className="saas-card p-4">
                  <div className="font-bold text-slate-700 mb-1">Objectives &amp; Constraints</div>
                  <p className="text-slate-600">
                    Objectives: {analysis.extraction.project_objectives?.length || 0} identified
                  </p>
                  <p className="text-slate-600 mt-1">
                    Constraints: {analysis.extraction.project_constraints?.length || 0} identified
                  </p>
                </div>
              </div>

              {/* Filter buttons */}
              <div className="flex flex-wrap gap-2">
                {['all', 'Confirmed', 'Unclear', 'Missing', 'Needs Client Confirmation'].map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setStatusFilter(st)}
                    className={`rounded-lg px-3 py-1 text-xs font-semibold transition ${
                      statusFilter === st
                        ? 'bg-electric-600 text-white'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                  >
                    {st === 'all' ? 'All Classifications' : st}
                  </button>
                ))}
              </div>

              <div className="space-y-3">
                {filteredClassified.map((item) => (
                  <div key={item.id} className="saas-card p-4 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <StatusBadge status={item.status} />
                        <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-bold text-slate-600">
                          {item.category}
                        </span>
                      </div>
                      <span className="text-[11px] font-mono text-slate-400">{item.id}</span>
                    </div>
                    <p className="text-sm font-bold text-slate-900">{item.statement}</p>
                    <div className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600 flex items-start gap-2">
                      <MessageSquareQuote className="h-3.5 w-3.5 text-electric-600 shrink-0 mt-0.5" />
                      <span>
                        <strong>Client Evidence:</strong> {item.evidence}
                      </span>
                    </div>
                    {item.rationale && <p className="text-xs text-slate-500">{item.rationale}</p>}
                  </div>
                ))}
              </div>

              {analysis.extraction.unconfirmed_assumptions?.length > 0 && (
                <div className="saas-card border-amber-200 bg-amber-50/40 p-5">
                  <h3 className="text-sm font-bold text-amber-900 mb-2">
                    Unconfirmed Assumptions (Never Treated as Confirmed Requirements)
                  </h3>
                  <ul className="space-y-1.5 text-xs text-amber-800">
                    {analysis.extraction.unconfirmed_assumptions.map((a, i) => (
                      <li key={i}>• {a}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {activeTab === 'ambiguities' && (
            <div className="grid lg:grid-cols-2 gap-6">
              <div className="space-y-3">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 text-amber-600" />
                  Detected Ambiguities ({analysis.ambiguity_detection?.ambiguities?.length || 0})
                </h2>
                {(analysis.ambiguity_detection?.ambiguities || []).length === 0 ? (
                  <div className="saas-card p-5 text-xs text-slate-500">
                    No unresolved ambiguities detected.
                  </div>
                ) : (
                  analysis.ambiguity_detection.ambiguities.map((amb) => (
                    <div key={amb.id} className="saas-card p-4 space-y-2 border-amber-200/70">
                      <div className="flex items-center justify-between gap-2">
                        <span className="rounded-md bg-amber-50 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-700">
                          {amb.ambiguity_type.replace(/_/g, ' ')}
                        </span>
                        <StatusBadge status={amb.severity} />
                      </div>
                      <p className="text-xs italic text-slate-500">&ldquo;{amb.excerpt}&rdquo;</p>
                      <p className="text-sm font-bold text-slate-900">{amb.issue}</p>
                      <p className="text-xs text-slate-600">
                        <strong>Why clarification is needed:</strong> {amb.why_clarification_needed}
                      </p>
                    </div>
                  ))
                )}
              </div>

              <div className="space-y-3">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <HelpCircle className="h-4 w-4 text-rose-600" />
                  Missing Information ({analysis.missing_info_detection?.missing_items?.length || 0})
                </h2>
                {(analysis.missing_info_detection?.missing_items || []).map((m) => (
                  <div key={m.id} className="saas-card p-4 space-y-1.5 border-rose-200/70">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-rose-700">{m.area}</span>
                      <StatusBadge status={m.priority} />
                    </div>
                    <p className="text-sm font-semibold text-slate-900">{m.description}</p>
                    {m.why_important && <p className="text-xs text-slate-500">{m.why_important}</p>}
                  </div>
                ))}

                {(analysis.missing_info_detection?.resolved_items || []).length > 0 && (
                  <div className="pt-2 space-y-2">
                    <h3 className="text-sm font-bold text-emerald-700">
                      Resolved via Project Info &amp; Client Answers ({analysis.missing_info_detection.resolved_items.length})
                    </h3>
                    {analysis.missing_info_detection.resolved_items.map((r) => (
                      <div key={r.id} className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3 text-xs">
                        <div className="font-bold text-emerald-900">{r.area}</div>
                        <div className="text-emerald-800 mt-0.5">{r.resolution_evidence}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {activeTab === 'questions' && (
            <div className="saas-card p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold text-slate-900">
                    AI-Generated Clarification Questions
                  </h2>
                  <p className="text-xs text-slate-500">
                    Generated strictly for unresolved unclear/missing items. Already confirmed requirements are skipped.
                  </p>
                </div>
                {isFreelancer && analysis.generated_questions?.length > 0 && (
                  <button
                    type="button"
                    disabled={sendingQuestions}
                    onClick={handleSendSelectedQuestions}
                    className="btn-primary text-xs"
                  >
                    <Send className="h-3.5 w-3.5" />
                    {sendingQuestions ? 'Sending...' : 'Send Selected Questions to Client'}
                  </button>
                )}
              </div>

              {analysis.generated_questions?.length === 0 ? (
                <p className="text-xs text-emerald-700 font-semibold">
                  All key requirements are clarified! No pending AI clarification questions remain.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {analysis.generated_questions.map((q, idx) => (
                    <label
                      key={idx}
                      className="flex items-start gap-3 rounded-xl border border-slate-200 p-3.5 hover:bg-slate-50 cursor-pointer"
                    >
                      {isFreelancer && (
                        <input
                          type="checkbox"
                          checked={Boolean(selectedQuestions[idx])}
                          onChange={(e) =>
                            setSelectedQuestions((prev) => ({ ...prev, [idx]: e.target.checked }))
                          }
                          className="mt-1 h-4 w-4 rounded border-slate-300 text-electric-600"
                        />
                      )}
                      <div className="flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-bold text-slate-600">
                            {q.target_area}
                          </span>
                          <StatusBadge status={q.priority} />
                        </div>
                        <p className="text-sm font-semibold text-slate-900">{q.question}</p>
                        {q.context && <p className="text-xs text-slate-500">{q.context}</p>}
                      </div>
                    </label>
                  ))}
                </div>
              )}

              <div className="pt-2">
                <Link to={`/projects/${selectedId}/clarifications`} className="text-xs font-semibold text-electric-600 hover:underline">
                  Open Clarification Questions Thread →
                </Link>
              </div>
            </div>
          )}

          {activeTab === 'memory' && (
            <div className="grid lg:grid-cols-2 gap-6">
              <div className="saas-card p-5 space-y-3">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Clock className="h-4 w-4 text-electric-600" />
                  Project Conversation Memory (Isolated to {project?.name})
                </h2>
                {!memoryData?.timeline?.length ? (
                  <p className="text-xs text-slate-400">No memory events recorded yet.</p>
                ) : (
                  <div className="space-y-2.5 max-h-96 overflow-y-auto">
                    {memoryData.timeline.map((m) => (
                      <div key={m.id} className="rounded-xl border border-slate-200/80 bg-slate-50 p-3 text-xs space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-bold uppercase text-[10px] text-electric-700">
                            {m.entry_type.replace(/_/g, ' ')} · {m.actor_role} ({m.actor_name})
                          </span>
                          <span className="text-[10px] text-slate-400">{formatDateTime(m.created_at)}</span>
                        </div>
                        <p className="text-slate-700 whitespace-pre-wrap">{m.content}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="saas-card p-5 space-y-3">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <History className="h-4 w-4 text-cyanbrand-600" />
                  LLM Analysis Run History
                </h2>
                {historyItems.length === 0 ? (
                  <p className="text-xs text-slate-400">No LLM runs recorded yet.</p>
                ) : (
                  <div className="space-y-2.5 max-h-96 overflow-y-auto">
                    {historyItems.map((h) => (
                      <div key={h.id} className="rounded-xl border border-slate-200/80 p-3 text-xs space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-900">{h.analysis_type.replace(/_/g, ' ')}</span>
                          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                            {h.ai_mode} · {h.ai_model}
                          </span>
                        </div>
                        <p className="text-slate-500">
                          Validation: <strong>{h.validation_status}</strong> · Prompt: {h.prompt_version} ·{' '}
                          {formatDateTime(h.created_at)}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
