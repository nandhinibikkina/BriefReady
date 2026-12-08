import React, { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  HelpCircle,
  ListChecks,
  MessageSquareQuote,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { briefAPI, projectsAPI } from '../services/api'
import AIBadge from '../components/common/AIBadge'
import { extractErrorMessage, formatCurrency, formatDate } from '../utils/formatters'

export default function BriefGeneratorPage() {
  const { id } = useParams()
  const navigate = useNavigate()

  const [projects, setProjects] = useState([])
  const [selectedProjectId, setSelectedProjectId] = useState(id || '')
  const [rawRequest, setRawRequest] = useState('')
  const [generated, setGenerated] = useState(null)
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    projectsAPI
      .list({ include_archived: false })
      .then((list) => {
        setProjects(list)
        if (!selectedProjectId && list.length > 0) {
          setSelectedProjectId(list[0].id)
        }
      })
      .catch((err) => setError(extractErrorMessage(err)))
  }, [selectedProjectId])

  useEffect(() => {
    if (id) setSelectedProjectId(id)
  }, [id])

  // Auto-load the client's submitted request text for the selected project
  useEffect(() => {
    if (!selectedProjectId) return
    projectsAPI
      .sourceRequest(selectedProjectId)
      .then((res) => {
        if (res?.formatted_text) {
          setRawRequest(res.formatted_text)
        }
      })
      .catch(() => {})
  }, [selectedProjectId])

  const handleGenerate = async () => {
    if (!selectedProjectId) {
      setError('Please select an assigned project first.')
      return
    }
    if (rawRequest.trim().length < 10) {
      setError('Please provide the client project request (at least 10 characters).')
      return
    }
    setError('')
    setLoading(true)
    try {
      const res = await briefAPI.generate(selectedProjectId, rawRequest)
      setGenerated(res)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  const updateListField = (field, index, value) => {
    setGenerated((prev) => {
      const nextList = [...prev.brief[field]]
      nextList[index] = value
      return { ...prev, brief: { ...prev.brief, [field]: nextList } }
    })
  }

  const removeListItem = (field, index) => {
    setGenerated((prev) => ({
      ...prev,
      brief: {
        ...prev.brief,
        [field]: prev.brief[field].filter((_, i) => i !== index),
      },
    }))
  }

  const addListItem = (field) => {
    setGenerated((prev) => ({
      ...prev,
      brief: {
        ...prev.brief,
        [field]: [...prev.brief[field], ''],
      },
    }))
  }

  const handleSaveBrief = async () => {
    if (!generated || !selectedProjectId) return
    setSaving(true)
    setError('')
    try {
      await briefAPI.save(selectedProjectId, {
        raw_client_request: generated.raw_client_request,
        ai_mode: generated.ai_mode,
        ai_model: generated.ai_model,
        brief: generated.brief,
      })
      navigate(`/projects/${selectedProjectId}/brief`)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const renderEditableSection = (title, field, icon, accentClass, badgeText) => {
    const Icon = icon
    const items = generated?.brief?.[field] || []
    return (
      <div className="saas-card p-5">
        <div className="flex items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <Icon className={`h-4 w-4 ${accentClass}`} />
            <h3 className="text-sm font-bold text-slate-900">{title}</h3>
            {badgeText && (
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                {badgeText}
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={() => addListItem(field)}
            className="inline-flex items-center gap-1 text-xs font-semibold text-electric-600 hover:underline"
          >
            <Plus className="h-3.5 w-3.5" /> Add
          </button>
        </div>
        <div className="space-y-2">
          {items.length === 0 ? (
            <p className="text-xs text-slate-400 italic">None identified.</p>
          ) : (
            items.map((item, idx) => (
              <div key={idx} className="flex items-start gap-2">
                <input
                  type="text"
                  value={item}
                  onChange={(e) => updateListField(field, idx, e.target.value)}
                  className="input-field py-2 text-xs"
                />
                <button
                  type="button"
                  onClick={() => removeListItem(field, idx)}
                  className="mt-1.5 rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        {id && (
          <Link
            to={`/projects/${id}`}
            className="mb-1 inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Project
          </Link>
        )}
        <h1 className="text-2xl font-bold text-slate-900">AI Project Brief Generator</h1>
        <p className="text-sm text-slate-500">
          Analyze the accepted client project request into confirmed, unclear, missing details, quotes, deliverables, and clarification questions.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {/* Input Card */}
      <div className="saas-card p-6 space-y-4">
        <div className="grid md:grid-cols-2 gap-4 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">Assigned Project</label>
            {projects.length === 0 ? (
              <div className="flex items-center justify-between rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-800">
                <span>No accepted projects assigned yet.</span>
                <Link to="/freelancer/requests" className="font-bold underline">
                  Review Incoming Requests
                </Link>
              </div>
            ) : (
              <select
                value={selectedProjectId}
                onChange={(e) => setSelectedProjectId(e.target.value)}
                className="input-field"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} — Client: {p.client_name}
                  </option>
                ))}
              </select>
            )}
          </div>
          {selectedProjectId && projects.find((p) => p.id === selectedProjectId) && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2">
              {(() => {
                const activeProj = projects.find((p) => p.id === selectedProjectId)
                return (
                  <>
                    <span>
                      Stored Budget:{' '}
                      <strong className="text-slate-900">
                        {formatCurrency(activeProj.budget, activeProj.currency)}
                      </strong>
                    </span>
                    <span>
                      Deadline:{' '}
                      <strong className="text-slate-900">
                        {formatDate(activeProj.deadline)} ({activeProj.duration_days}d)
                      </strong>
                    </span>
                  </>
                )
              })()}
            </div>
          )}
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1.5">
            Client Project Request Text (Auto-loaded from accepted request; editable for additional client notes)
          </label>
          <textarea
            rows={5}
            value={rawRequest}
            onChange={(e) => setRawRequest(e.target.value)}
            placeholder="Client requirements and messages..."
            className="input-field font-sans"
          />
          <p className="mt-1.5 text-[11px] text-slate-400">
            Strict Grounding: Never invents requirements · Separates confirmed vs unclear vs missing · Preserves exact original quotes.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={loading || !selectedProjectId}
            onClick={handleGenerate}
            className="btn-primary"
          >
            {loading ? (
              <>
                <RefreshCw className="h-4 w-4 animate-spin" />
                Analyzing Request...
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" />
                {generated ? 'Regenerate Brief' : 'Generate Brief'}
              </>
            )}
          </button>

          {generated && (
            <button type="button" disabled={saving} onClick={handleSaveBrief} className="btn-cyan">
              <Save className="h-4 w-4" />
              {saving ? 'Saving to Workspace...' : 'Save Brief to Project Workspace'}
            </button>
          )}
        </div>
      </div>

      {/* Generated Preview & Editor */}
      {generated && (
        <div className="space-y-5">
          <AIBadge aiMode={generated.ai_mode} aiModel={generated.ai_model} notice={generated.ai_notice} />

          <div className="grid sm:grid-cols-3 gap-4">
            <div className="saas-card p-4">
              <div className="text-[11px] font-semibold uppercase text-slate-400">Mentioned Platform</div>
              <div className="mt-1 text-sm font-bold text-slate-900">
                {generated.brief.extracted_metadata?.target_platform || 'Not specified'}
              </div>
            </div>
            <div className="saas-card p-4">
              <div className="text-[11px] font-semibold uppercase text-slate-400">Mentioned Budget</div>
              <div className="mt-1 text-sm font-bold text-slate-900">
                {generated.brief.extracted_metadata?.mentioned_budget || 'Not specified'}
              </div>
            </div>
            <div className="saas-card p-4">
              <div className="text-[11px] font-semibold uppercase text-slate-400">Mentioned Timeline</div>
              <div className="mt-1 text-sm font-bold text-slate-900">
                {generated.brief.extracted_metadata?.mentioned_timeline || 'Not specified'}
              </div>
            </div>
          </div>

          {generated.brief.project_overview && (
            <div className="saas-card p-5 space-y-3">
              <div>
                <h3 className="text-sm font-bold text-slate-900">Project Overview</h3>
                <p className="mt-1 text-xs text-slate-700 leading-relaxed">{generated.brief.project_overview}</p>
              </div>
              <div className="grid md:grid-cols-3 gap-4 pt-2 border-t border-slate-100 text-xs">
                <div>
                  <div className="font-bold text-slate-700 mb-1">Project Objectives</div>
                  <ul className="space-y-1 text-slate-600">
                    {(generated.brief.project_objectives || []).map((o, i) => (
                      <li key={i}>• {o}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="font-bold text-slate-700 mb-1">Technical Scope</div>
                  <ul className="space-y-1 text-slate-600">
                    {(generated.brief.technical_scope || []).map((t, i) => (
                      <li key={i}>• {t}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="font-bold text-slate-700 mb-1">Dependencies</div>
                  <ul className="space-y-1 text-slate-600">
                    {(generated.brief.dependencies || []).map((d, i) => (
                      <li key={i}>• {d}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          <div className="grid lg:grid-cols-2 gap-5">
            {renderEditableSection('1. Confirmed Requirements', 'confirmed_requirements', CheckCircle2, 'text-emerald-600', 'Explicitly stated')}
            {renderEditableSection('2. Unclear Requirements', 'unclear_requirements', AlertCircle, 'text-amber-600', 'Ambiguous')}
            {renderEditableSection('3. Missing Information', 'missing_information', AlertCircle, 'text-rose-600', 'Not provided')}
            {renderEditableSection('4. Exact Original Client Quotes', 'original_client_quotes', MessageSquareQuote, 'text-electric-600', 'Verbatim')}
            {renderEditableSection('6. Questions to Ask the Client', 'questions_for_client', HelpCircle, 'text-cyanbrand-600', 'Clarification needed')}
            {renderEditableSection('7. Suggested Assumptions', 'suggested_assumptions', AlertCircle, 'text-slate-600', 'Unconfirmed')}
          </div>

          {/* 5. Deliverables Checklist */}
          <div className="saas-card p-5">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <ListChecks className="h-4 w-4 text-electric-600" />
                <h3 className="text-sm font-bold text-slate-900">5. Deliverables Checklist</h3>
              </div>
              <button
                type="button"
                onClick={() =>
                  setGenerated((prev) => ({
                    ...prev,
                    brief: {
                      ...prev.brief,
                      deliverables_checklist: [
                        ...prev.brief.deliverables_checklist,
                        { title: '', description: '', category: 'Core' },
                      ],
                    },
                  }))
                }
                className="inline-flex items-center gap-1 text-xs font-semibold text-electric-600 hover:underline"
              >
                <Plus className="h-3.5 w-3.5" /> Add Deliverable
              </button>
            </div>
            <div className="space-y-2.5">
              {generated.brief.deliverables_checklist.map((d, idx) => (
                <div key={idx} className="grid sm:grid-cols-12 gap-2 items-center">
                  <input
                    type="text"
                    placeholder="Deliverable title"
                    value={d.title}
                    onChange={(e) => {
                      const next = [...generated.brief.deliverables_checklist]
                      next[idx] = { ...next[idx], title: e.target.value }
                      setGenerated({ ...generated, brief: { ...generated.brief, deliverables_checklist: next } })
                    }}
                    className="input-field py-2 text-xs sm:col-span-4"
                  />
                  <input
                    type="text"
                    placeholder="Description"
                    value={d.description}
                    onChange={(e) => {
                      const next = [...generated.brief.deliverables_checklist]
                      next[idx] = { ...next[idx], description: e.target.value }
                      setGenerated({ ...generated, brief: { ...generated.brief, deliverables_checklist: next } })
                    }}
                    className="input-field py-2 text-xs sm:col-span-5"
                  />
                  <input
                    type="text"
                    placeholder="Category"
                    value={d.category}
                    onChange={(e) => {
                      const next = [...generated.brief.deliverables_checklist]
                      next[idx] = { ...next[idx], category: e.target.value }
                      setGenerated({ ...generated, brief: { ...generated.brief, deliverables_checklist: next } })
                    }}
                    className="input-field py-2 text-xs sm:col-span-2"
                  />
                  <button
                    type="button"
                    onClick={() => removeListItem('deliverables_checklist', idx)}
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 justify-self-end"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-end">
            <button type="button" disabled={saving} onClick={handleSaveBrief} className="btn-primary px-6 py-3">
              <Save className="h-4 w-4" />
              {saving ? 'Saving...' : 'Save Brief to Project Workspace'}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
