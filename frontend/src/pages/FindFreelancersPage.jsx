import React, { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  CheckCircle2,
  ExternalLink,
  Paperclip,
  Plus,
  Search,
  Send,
  Trash2,
  User,
  Users,
  X,
} from 'lucide-react'
import { freelancersAPI, projectRequestsAPI } from '../services/api'
import Modal from '../components/common/Modal'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import { extractErrorMessage } from '../utils/formatters'

const INITIAL_REQUEST = {
  project_title: '',
  project_description: '',
  detailed_requirements: '',
  required_skills_text: '',
  expected_deliverables: [''],
  currency: '₹',
  budget: 15000,
  expected_deadline: '',
  attachments: [],
}

export default function FindFreelancersPage() {
  const navigate = useNavigate()
  const isFirstMount = useRef(true)

  const [freelancers, setFreelancers] = useState([])
  const [q, setQ] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [profileModal, setProfileModal] = useState(null)
  const [requestTarget, setRequestTarget] = useState(null)
  const [reqForm, setReqForm] = useState(INITIAL_REQUEST)
  const [submitting, setSubmitting] = useState(false)
  const [successMsg, setSuccessMsg] = useState('')

  const loadFreelancers = async (searchText = q) => {
    setLoading(true)
    setError('')
    try {
      const trimmed = searchText.trim()
      const list = await freelancersAPI.list(
        trimmed ? { q: trimmed, search_by: 'all' } : {}
      )
      setFreelancers(list)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadFreelancers('')
  }, [])

  useEffect(() => {
    if (isFirstMount.current) {
      isFirstMount.current = false
      return
    }
    const timer = setTimeout(() => {
      loadFreelancers(q)
    }, 220)
    return () => clearTimeout(timer)
  }, [q])

  const openRequestModal = (fl) => {
    const defaultDate = new Date(Date.now() + 21 * 86400000).toISOString().slice(0, 10)
    setReqForm({
      ...INITIAL_REQUEST,
      required_skills_text: (fl.skills || []).slice(0, 4).join(', '),
      expected_deadline: defaultDate,
    })
    setRequestTarget(fl)
    setProfileModal(null)
  }

  const handleFileAttach = async (e) => {
    const files = Array.from(e.target.files || []).slice(0, 5)
    const encoded = await Promise.all(
      files.map(
        (file) =>
          new Promise((resolve, reject) => {
            if (file.size > 4_000_000) {
              reject(new Error(`File ${file.name} exceeds 4 MB limit.`))
              return
            }
            const reader = new FileReader()
            reader.onload = () =>
              resolve({
                filename: file.name,
                content_type: file.type || 'application/octet-stream',
                size_bytes: file.size,
                data_base64: String(reader.result || ''),
              })
            reader.onerror = () => reject(new Error(`Failed to read ${file.name}`))
            reader.readAsDataURL(file)
          })
      )
    ).catch((err) => {
      setError(err.message)
      return []
    })

    if (encoded.length > 0) {
      setReqForm((prev) => ({
        ...prev,
        attachments: [...prev.attachments, ...encoded].slice(0, 5),
      }))
    }
  }

  const handleSendRequest = async (e) => {
    e.preventDefault()
    if (!requestTarget) return
    setSubmitting(true)
    setError('')
    try {
      await projectRequestsAPI.create({
        freelancer_id: requestTarget.id,
        project_title: reqForm.project_title,
        project_description: reqForm.project_description,
        detailed_requirements: reqForm.detailed_requirements,
        required_skills: reqForm.required_skills_text
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        expected_deliverables: reqForm.expected_deliverables.map((d) => d.trim()).filter(Boolean),
        currency: reqForm.currency,
        budget: Number(reqForm.budget),
        expected_deadline: reqForm.expected_deadline,
        attachments: reqForm.attachments,
      })
      setRequestTarget(null)
      setSuccessMsg(
        `Project request sent to ${requestTarget.name}! Status is Pending until they accept.`
      )
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  const getFreelancerDomain = (fl) =>
    fl.domain || fl.specialization || fl.primary_domain || fl.title || ''

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Find Freelancers</h1>
          <p className="text-sm text-slate-500">
            Browse all registered freelancers, review their specialization and skills, and send a project request.
          </p>
        </div>
        <span className="self-start sm:self-auto rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600">
          {freelancers.length} {freelancers.length === 1 ? 'Freelancer' : 'Freelancers'}
        </span>
      </div>

      {successMsg && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <span className="flex items-center gap-2 font-medium">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            {successMsg}
          </span>
          <button
            type="button"
            onClick={() => navigate('/client/requests')}
            className="text-xs font-bold text-emerald-700 underline"
          >
            View My Project Requests →
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Simple Search Bar */}
      <div className="saas-card p-4">
        <div className="relative">
          <Search className="absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search freelancers by name, professional title, domain, or skills..."
            className="input-field pl-10 pr-9"
          />
          {q && (
            <button
              type="button"
              onClick={() => setQ('')}
              aria-label="Clear search"
              className="absolute right-3 top-2.5 rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {loading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
        </div>
      ) : freelancers.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No matching freelancers found"
          description={
            q.trim()
              ? 'Try another name, title, domain, or skill keyword.'
              : 'No registered freelancer accounts are available yet.'
          }
          action={
            q.trim() && (
              <button type="button" onClick={() => setQ('')} className="btn-primary text-xs">
                Show All Freelancers
              </button>
            )
          }
        />
      ) : (
        <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-5">
          {freelancers.map((fl) => {
            const domainLabel = getFreelancerDomain(fl)
            return (
              <div key={fl.id} className="saas-card p-5 flex flex-col justify-between">
                <div>
                  {/* Profile Photo / Avatar, Name, Title, Availability */}
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-3 min-w-0">
                      {fl.avatar_url ? (
                        <img
                          src={fl.avatar_url}
                          alt={fl.name}
                          className="h-12 w-12 rounded-xl object-cover border border-slate-200 shrink-0"
                        />
                      ) : (
                        <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-navy-900 text-base font-bold text-white shrink-0">
                          {fl.name.charAt(0).toUpperCase()}
                        </div>
                      )}
                      <div className="min-w-0">
                        <h3 className="text-base font-bold text-slate-900 truncate">{fl.name}</h3>
                        <p className="text-xs text-slate-500 truncate">
                          {fl.title || 'Independent Developer'}
                        </p>
                      </div>
                    </div>
                    <StatusBadge status={fl.availability} className="shrink-0" />
                  </div>

                  {/* Domain / Primary Specialization in RED */}
                  {domainLabel && (
                    <div className="mt-3">
                      <span className="inline-flex items-center rounded-full border border-red-200 bg-red-50 px-3 py-1 text-xs font-bold text-red-600">
                        {domainLabel}
                      </span>
                    </div>
                  )}

                  {/* Experience Summary */}
                  <p className="mt-2.5 text-xs text-slate-600 line-clamp-2">
                    {fl.experience || fl.bio || 'Registered freelancer ready for project collaboration.'}
                  </p>

                  {/* Skills */}
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {(fl.skills || []).map((s) => (
                      <span
                        key={s}
                        className="rounded-lg bg-electric-50 px-2.5 py-0.5 text-[11px] font-semibold text-electric-700"
                      >
                        {s}
                      </span>
                    ))}
                  </div>

                  {/* Experience Years & Portfolio Link */}
                  <div className="mt-4 grid grid-cols-2 gap-2 rounded-xl bg-slate-50 p-3 text-xs">
                    <div>
                      <span className="text-slate-400">Experience</span>
                      <div className="font-bold text-slate-800">{fl.experience_years} yr(s)</div>
                    </div>
                    <div>
                      <span className="text-slate-400">Portfolio</span>
                      <div className="truncate font-semibold">
                        {fl.portfolio_url ? (
                          <a
                            href={fl.portfolio_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-electric-600 hover:underline"
                          >
                            View Portfolio <ExternalLink className="h-3 w-3" />
                          </a>
                        ) : (
                          <span className="text-slate-400 font-normal">Not provided</span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Actions */}
                <div className="mt-4 pt-3 border-t border-slate-100 flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setProfileModal(fl)}
                    className="btn-secondary flex-1 text-xs py-2"
                  >
                    <User className="h-3.5 w-3.5" />
                    View Profile
                  </button>
                  <button
                    type="button"
                    onClick={() => openRequestModal(fl)}
                    className="btn-primary flex-1 text-xs py-2"
                  >
                    <Send className="h-3.5 w-3.5" />
                    Send Project Request
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      )}

      {/* Freelancer Profile Modal */}
      <Modal
        open={Boolean(profileModal)}
        onClose={() => setProfileModal(null)}
        title={profileModal?.name || 'Freelancer Profile'}
        subtitle={profileModal?.title || 'Registered Freelancer'}
      >
        {profileModal && (
          <div className="space-y-4 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              {getFreelancerDomain(profileModal) && (
                <span className="inline-flex items-center rounded-full border border-red-200 bg-red-50 px-3 py-1 text-xs font-bold text-red-600">
                  {getFreelancerDomain(profileModal)}
                </span>
              )}
              <StatusBadge status={profileModal.availability} />
              <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-semibold text-slate-700">
                {profileModal.experience_years} years experience
              </span>
              {profileModal.portfolio_url && (
                <a
                  href={profileModal.portfolio_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-electric-600 hover:underline"
                >
                  Portfolio <ExternalLink className="h-3.5 w-3.5" />
                </a>
              )}
            </div>

            <div className="rounded-xl bg-slate-50 p-4 space-y-2">
              <div className="font-bold text-slate-800">Experience &amp; Bio</div>
              <p className="text-slate-600 leading-relaxed">
                {profileModal.experience}
                {profileModal.bio ? ` — ${profileModal.bio}` : ''}
              </p>
            </div>

            <div>
              <div className="font-bold text-slate-800 mb-2">Skills &amp; Technologies</div>
              <div className="flex flex-wrap gap-1.5">
                {(profileModal.skills || []).map((s) => (
                  <span
                    key={s}
                    className="rounded-lg bg-electric-50 px-2.5 py-1 font-semibold text-electric-700"
                  >
                    {s}
                  </span>
                ))}
              </div>
            </div>

            <div className="flex justify-end gap-2.5 pt-2">
              <button type="button" onClick={() => setProfileModal(null)} className="btn-secondary">
                Close
              </button>
              <button
                type="button"
                onClick={() => openRequestModal(profileModal)}
                className="btn-primary"
              >
                <Send className="h-4 w-4" />
                Send Project Request
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* Send Project Request Modal */}
      <Modal
        open={Boolean(requestTarget)}
        onClose={() => setRequestTarget(null)}
        title={`Send Project Request to ${requestTarget?.name || ''}`}
        subtitle="Provide your requirements, budget, and expected deadline. The project starts once the freelancer accepts."
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleSendRequest} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Project Title</label>
            <input
              type="text"
              required
              value={reqForm.project_title}
              onChange={(e) => setReqForm({ ...reqForm, project_title: e.target.value })}
              placeholder="e.g., Custom E-Commerce Storefront"
              className="input-field"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Project Description</label>
            <textarea
              rows={2}
              required
              minLength={10}
              value={reqForm.project_description}
              onChange={(e) => setReqForm({ ...reqForm, project_description: e.target.value })}
              placeholder="High-level summary of what you want built..."
              className="input-field"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Detailed Requirements (used by AI Brief Generator)
            </label>
            <textarea
              rows={4}
              required
              minLength={5}
              value={reqForm.detailed_requirements}
              onChange={(e) => setReqForm({ ...reqForm, detailed_requirements: e.target.value })}
              placeholder="Describe pages, user flows, integrations, mobile compatibility, etc."
              className="input-field"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Required Skills (comma-separated)
            </label>
            <input
              type="text"
              value={reqForm.required_skills_text}
              onChange={(e) => setReqForm({ ...reqForm, required_skills_text: e.target.value })}
              placeholder="React, FastAPI, MongoDB"
              className="input-field"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-semibold text-slate-700">Expected Deliverables</label>
              <button
                type="button"
                onClick={() =>
                  setReqForm({
                    ...reqForm,
                    expected_deliverables: [...reqForm.expected_deliverables, ''],
                  })
                }
                className="text-xs font-semibold text-electric-600 hover:underline inline-flex items-center gap-1"
              >
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
            </div>
            <div className="space-y-2">
              {reqForm.expected_deliverables.map((d, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <input
                    type="text"
                    value={d}
                    onChange={(e) => {
                      const next = [...reqForm.expected_deliverables]
                      next[idx] = e.target.value
                      setReqForm({ ...reqForm, expected_deliverables: next })
                    }}
                    placeholder="e.g., Responsive storefront & shopping cart"
                    className="input-field py-2 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      setReqForm({
                        ...reqForm,
                        expected_deliverables: reqForm.expected_deliverables.filter((_, i) => i !== idx),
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

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Currency</label>
              <select
                value={reqForm.currency}
                onChange={(e) => setReqForm({ ...reqForm, currency: e.target.value })}
                className="input-field"
              >
                <option value="₹">₹ (INR)</option>
                <option value="$">$ (USD)</option>
                <option value="€">€ (EUR)</option>
                <option value="£">£ (GBP)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Budget</label>
              <input
                type="number"
                required
                min="0"
                step="any"
                value={reqForm.budget}
                onChange={(e) => setReqForm({ ...reqForm, budget: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Expected Deadline</label>
              <input
                type="date"
                required
                value={reqForm.expected_deadline}
                onChange={(e) => setReqForm({ ...reqForm, expected_deadline: e.target.value })}
                className="input-field"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Optional File Attachments (max 5 files, 4 MB each)
            </label>
            <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-3 text-xs text-slate-600 hover:border-electric-400">
              <Paperclip className="h-4 w-4 text-electric-600" />
              <span>Attach specification PDF, wireframe, or brief document</span>
              <input type="file" multiple onChange={handleFileAttach} className="hidden" />
            </label>
            {reqForm.attachments.length > 0 && (
              <div className="mt-2 space-y-1">
                {reqForm.attachments.map((a, idx) => (
                  <div
                    key={idx}
                    className="flex items-center justify-between rounded-lg bg-slate-100 px-3 py-1.5 text-xs"
                  >
                    <span className="truncate">{a.filename}</span>
                    <button
                      type="button"
                      onClick={() =>
                        setReqForm({
                          ...reqForm,
                          attachments: reqForm.attachments.filter((_, i) => i !== idx),
                        })
                      }
                      className="text-rose-600 hover:underline ml-2"
                    >
                      Remove
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="flex justify-end gap-2.5 pt-2">
            <button type="button" onClick={() => setRequestTarget(null)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={submitting} className="btn-primary">
              <Send className="h-4 w-4" />
              {submitting ? 'Sending...' : 'Send Project Request'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
