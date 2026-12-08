import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, ArrowLeft, CheckSquare, Edit3, Plus, Save, Trash2, X } from 'lucide-react'
import { deliverablesAPI, projectsAPI } from '../services/api'
import ProjectSelectorBar from '../components/common/ProjectSelectorBar'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import { extractErrorMessage } from '../utils/formatters'

export default function DeliverablesPage() {
  const { id: routeProjectId } = useParams()
  const [projects, setProjects] = useState([])
  const [selectedId, setSelectedId] = useState(routeProjectId || '')
  const [deliverables, setDeliverables] = useState([])
  const [proposedDeliverables, setProposedDeliverables] = useState([])
  const [newItem, setNewItem] = useState({ title: '', description: '', category: 'Core', status: 'pending' })
  const [editingId, setEditingId] = useState(null)
  const [editDraft, setEditDraft] = useState({ title: '', description: '', category: '' })
  const [loading, setLoading] = useState(true)
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')

  const loadDeliverables = async (pid) => {
    if (!pid) {
      setDeliverables([])
      setProposedDeliverables([])
      return
    }
    const [list, proposed] = await Promise.all([
      deliverablesAPI.list(pid),
      deliverablesAPI.listProposed(pid).catch(() => []),
    ])
    setDeliverables(list)
    setProposedDeliverables(proposed)
  }

  useEffect(() => {
    setLoading(true)
    projectsAPI
      .list({ include_archived: false })
      .then(async (list) => {
        setProjects(list)
        const activeId = routeProjectId || selectedId || list[0]?.id || ''
        setSelectedId(activeId)
        if (activeId) await loadDeliverables(activeId)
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
      await loadDeliverables(pid)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  const handleStatusChange = async (d, nextStatus) => {
    setMsg('')
    setError('')
    try {
      const updated = await deliverablesAPI.update(selectedId, d.id, { status: nextStatus })
      setDeliverables((prev) => prev.map((x) => (x.id === d.id ? updated : x)))
      setMsg(`Updated "${updated.title}" to ${nextStatus.replace('_', ' ')}.`)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleSaveEdit = async (d) => {
    if (!editDraft.title.trim()) return
    setMsg('')
    setError('')
    try {
      const updated = await deliverablesAPI.update(selectedId, d.id, {
        title: editDraft.title,
        description: editDraft.description,
        category: editDraft.category,
      })
      setDeliverables((prev) => prev.map((x) => (x.id === d.id ? updated : x)))
      setEditingId(null)
      setMsg('Deliverable updated.')
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleAdd = async (e) => {
    e.preventDefault()
    if (!newItem.title.trim()) return
    setMsg('')
    setError('')
    try {
      const created = await deliverablesAPI.create(selectedId, newItem)
      setDeliverables((prev) => [...prev, created])
      setNewItem({ title: '', description: '', category: 'Core', status: 'pending' })
      setMsg('Deliverable added to confirmed checklist.')
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleRemove = async (delivId) => {
    setMsg('')
    setError('')
    try {
      await deliverablesAPI.remove(selectedId, delivId)
      setDeliverables((prev) => prev.filter((x) => x.id !== delivId))
      setMsg('Deliverable removed.')
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const doneCount = deliverables.filter((d) => (d.status || (d.is_completed ? 'completed' : 'pending')) === 'completed').length
  const pct = deliverables.length ? Math.round((doneCount / deliverables.length) * 100) : 0

  return (
    <div className="space-y-6">
      <div>
        {routeProjectId && (
          <Link
            to={`/projects/${routeProjectId}`}
            className="mb-1 inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Project
          </Link>
        )}
        <h1 className="text-2xl font-bold text-slate-900">Deliverables Checklist</h1>
        <p className="text-sm text-slate-500">
          Track confirmed deliverables (Pending, In Progress, Completed) separately from unapproved feature proposals.
        </p>
      </div>

      {!routeProjectId && (
        <ProjectSelectorBar
          projects={projects}
          selectedId={selectedId}
          onChange={handleProjectChange}
          emptyActionTo="/freelancer/requests"
          emptyActionLabel="Review Incoming Requests"
        />
      )}

      {msg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{msg}</div>
      )}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {selectedId && (
        <>
          <div className="saas-card p-6 space-y-5">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-base font-bold text-slate-900">Confirmed Scope Deliverables</h2>
                <p className="text-xs text-slate-500">
                  {doneCount} of {deliverables.length} deliverables completed ({pct}%)
                </p>
              </div>
              <div className="w-40 h-2.5 rounded-full bg-slate-200 overflow-hidden">
                <div className="h-full bg-electric-600 rounded-full transition-all" style={{ width: `${pct}%` }} />
              </div>
            </div>

            {loading ? (
              <div className="flex h-32 items-center justify-center">
                <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
              </div>
            ) : deliverables.length === 0 ? (
              <EmptyState
                icon={CheckSquare}
                title="No confirmed deliverables yet"
                description="Generate and save an AI Project Brief or add confirmed deliverables below."
              />
            ) : (
              <div className="divide-y divide-slate-100">
                {deliverables.map((d) => {
                  const status = d.status || (d.is_completed ? 'completed' : 'pending')
                  return (
                    <div key={d.id} className="py-3.5 space-y-2">
                      {editingId === d.id ? (
                        <div className="grid sm:grid-cols-12 gap-2 items-center">
                          <input
                            type="text"
                            value={editDraft.title}
                            onChange={(e) => setEditDraft({ ...editDraft, title: e.target.value })}
                            className="input-field py-2 text-xs sm:col-span-4"
                          />
                          <input
                            type="text"
                            value={editDraft.description}
                            onChange={(e) => setEditDraft({ ...editDraft, description: e.target.value })}
                            className="input-field py-2 text-xs sm:col-span-4"
                          />
                          <input
                            type="text"
                            value={editDraft.category}
                            onChange={(e) => setEditDraft({ ...editDraft, category: e.target.value })}
                            className="input-field py-2 text-xs sm:col-span-2"
                          />
                          <div className="flex gap-1 sm:col-span-2 justify-end">
                            <button
                              type="button"
                              onClick={() => handleSaveEdit(d)}
                              className="btn-primary py-1.5 px-2.5 text-xs"
                            >
                              <Save className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => setEditingId(null)}
                              className="btn-secondary py-1.5 px-2.5 text-xs"
                            >
                              <X className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      ) : (
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                          <div>
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={`text-sm font-semibold ${
                                  status === 'completed' ? 'line-through text-slate-400' : 'text-slate-900'
                                }`}
                              >
                                {d.title}
                              </span>
                              <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                                {d.category}
                              </span>
                              {d.source === 'approved_proposal' && (
                                <span className="rounded-full bg-cyanbrand-50 px-2 py-0.5 text-[10px] font-bold text-cyanbrand-600">
                                  Approved Feature (Version {d.version_added || 2})
                                </span>
                              )}
                            </div>
                            {d.description && <p className="mt-0.5 text-xs text-slate-500">{d.description}</p>}
                          </div>

                          <div className="flex items-center gap-2 shrink-0">
                            <select
                              value={status}
                              onChange={(e) => handleStatusChange(d, e.target.value)}
                              className="input-field py-1.5 px-2.5 text-xs w-36"
                            >
                              <option value="pending">Pending</option>
                              <option value="in_progress">In Progress</option>
                              <option value="completed">Completed</option>
                            </select>
                            <button
                              type="button"
                              onClick={() => {
                                setEditingId(d.id)
                                setEditDraft({
                                  title: d.title,
                                  description: d.description || '',
                                  category: d.category || 'Core',
                                })
                              }}
                              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                              title="Edit Deliverable"
                            >
                              <Edit3 className="h-4 w-4" />
                            </button>
                            <button
                              type="button"
                              onClick={() => handleRemove(d.id)}
                              className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                              title="Delete Deliverable"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )}

            <form onSubmit={handleAdd} className="pt-4 border-t border-slate-100 grid sm:grid-cols-12 gap-2">
              <input
                type="text"
                placeholder="New deliverable title..."
                value={newItem.title}
                onChange={(e) => setNewItem({ ...newItem, title: e.target.value })}
                className="input-field py-2 text-xs sm:col-span-4"
              />
              <input
                type="text"
                placeholder="Description (optional)"
                value={newItem.description}
                onChange={(e) => setNewItem({ ...newItem, description: e.target.value })}
                className="input-field py-2 text-xs sm:col-span-5"
              />
              <input
                type="text"
                placeholder="Category"
                value={newItem.category}
                onChange={(e) => setNewItem({ ...newItem, category: e.target.value })}
                className="input-field py-2 text-xs sm:col-span-2"
              />
              <button type="submit" className="btn-primary py-2 text-xs sm:col-span-1">
                <Plus className="h-4 w-4" />
              </button>
            </form>
          </div>

          {/* Proposed / Unconfirmed Deliverables */}
          <div className="saas-card p-6 border-amber-200/80 bg-amber-50/30">
            <div className="flex items-center gap-2 mb-3">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              <h2 className="text-base font-bold text-slate-900">
                Proposed / Unconfirmed Deliverables (Pending Client Approval)
              </h2>
            </div>
            {proposedDeliverables.length === 0 ? (
              <p className="text-xs text-slate-500">
                No unapproved proposal deliverables pending. Proposed feature items only join the official deliverables checklist after client approval.
              </p>
            ) : (
              <div className="space-y-2">
                {proposedDeliverables.map((item, idx) => (
                  <div
                    key={idx}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-white px-4 py-2.5 text-xs"
                  >
                    <div>
                      <span className="font-bold text-slate-900">{item.title}</span>
                      {item.description && <span className="text-slate-500"> — {item.description}</span>}
                      <div className="text-[11px] text-amber-700 mt-0.5">
                        From Proposal: {item.proposal_title} (Not part of official scope yet)
                      </div>
                    </div>
                    <StatusBadge status={item.proposal_status} />
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
