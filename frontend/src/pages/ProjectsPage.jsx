import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Archive,
  Calendar,
  Edit3,
  FolderKanban,
  Search,
  Trash2,
  UserCheck,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useAutoRefreshOnFocus } from '../hooks/useAutoRefreshOnFocus'
import { projectsAPI } from '../services/api'
import Modal from '../components/common/Modal'
import StatusBadge from '../components/common/StatusBadge'
import EmptyState from '../components/common/EmptyState'
import { extractErrorMessage, formatCurrency, formatDate } from '../utils/formatters'

export default function ProjectsPage() {
  const { user } = useAuth()
  const isFreelancer = String(user?.role || '').trim().toLowerCase() === 'freelancer'

  const [projects, setProjects] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [error, setError] = useState('')

  const [editingProject, setEditingProject] = useState(null)
  const [form, setForm] = useState({ name: '', description: '', budget: 0, duration_days: 14, deadline: '', status: 'active' })
  const [saving, setSaving] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState(null)

  const loadProjects = async () => {
    setLoading(true)
    try {
      const list = await projectsAPI.list({ include_archived: true })
      setProjects(list)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadProjects()
  }, [])

  useAutoRefreshOnFocus(() => {
    projectsAPI.list({ include_archived: true }).then(setProjects).catch(() => {})
  }, [])

  const openEdit = (p) => {
    setEditingProject(p)
    setForm({
      name: p.name,
      description: p.description || '',
      budget: p.budget,
      duration_days: p.duration_days,
      deadline: p.deadline || '',
      status: p.status,
    })
  }

  const handleSave = async (e) => {
    e.preventDefault()
    if (!editingProject) return
    setSaving(true)
    setError('')
    try {
      await projectsAPI.update(editingProject.id, {
        ...form,
        budget: Number(form.budget),
        duration_days: Number(form.duration_days),
        deadline: form.deadline || null,
      })
      setEditingProject(null)
      await loadProjects()
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const handleArchive = async (p) => {
    try {
      await projectsAPI.archive(p.id)
      await loadProjects()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return
    try {
      await projectsAPI.remove(deleteTarget.id)
      setDeleteTarget(null)
      await loadProjects()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const filtered = projects.filter((p) => {
    const matchesStatus = statusFilter === 'all' || p.status === statusFilter
    const q = search.toLowerCase()
    const matchesSearch =
      !q ||
      p.name.toLowerCase().includes(q) ||
      p.client_name.toLowerCase().includes(q) ||
      p.freelancer_name.toLowerCase().includes(q)
    return matchesStatus && matchesSearch
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Active Projects</h1>
          <p className="text-sm text-slate-500">
            {isFreelancer
              ? 'Assigned projects created from accepted client requests.'
              : 'Your active and completed projects with assigned freelancers.'}
          </p>
        </div>
        <Link to={isFreelancer ? '/freelancer/requests' : '/find-freelancers'} className="btn-primary">
          {isFreelancer ? 'Incoming Project Requests' : 'Find Freelancers'}
        </Link>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {/* Search & Filter */}
      <div className="saas-card p-4 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by project, client, or freelancer..."
            className="input-field pl-10"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="input-field sm:w-52"
        >
          <option value="all">All Statuses</option>
          <option value="brief_pending">Brief Preparation</option>
          <option value="scope_review">Scope Review</option>
          <option value="active">In Development</option>
          <option value="on_hold">On Hold</option>
          <option value="completed">Completed</option>
          <option value="archived">Archived</option>
        </select>
      </div>

      {loading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title="No assigned projects yet"
          description={
            isFreelancer
              ? 'Accept an incoming client project request to start generating its brief and managing scope.'
              : 'Browse registered freelancers and submit a project request. Accepted requests appear here.'
          }
          action={
            <Link to={isFreelancer ? '/freelancer/requests' : '/find-freelancers'} className="btn-primary">
              {isFreelancer ? 'View Incoming Requests' : 'Find Freelancers'}
            </Link>
          }
        />
      ) : (
        <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-5">
          {filtered.map((p) => (
            <div key={p.id} className="saas-card flex flex-col justify-between p-5 hover:shadow-elevated transition">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <Link to={`/projects/${p.id}`} className="text-base font-bold text-slate-900 hover:text-electric-600">
                    {p.name}
                  </Link>
                  <StatusBadge status={p.status} />
                </div>

                <div className="mt-2 flex flex-wrap gap-1.5">
                  <StatusBadge status={p.initial_scope_status || 'not_shared'} />
                </div>

                <p className="mt-2 text-xs text-slate-600 line-clamp-2">{p.description}</p>

                <div className="mt-4 space-y-2 rounded-xl bg-slate-50 p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-slate-500">
                      <UserCheck className="h-3.5 w-3.5" /> {isFreelancer ? 'Client' : 'Freelancer'}
                    </span>
                    <span className="font-semibold text-slate-800 truncate max-w-[160px]">
                      {isFreelancer ? p.client_name : p.freelancer_name}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500">Official Budget</span>
                    <span className="font-bold text-slate-900">{formatCurrency(p.budget, p.currency)}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-slate-500">
                      <Calendar className="h-3.5 w-3.5" /> Deadline
                    </span>
                    <span className="font-semibold text-slate-800">
                      {formatDate(p.deadline)} ({p.duration_days}d)
                    </span>
                  </div>
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between gap-2">
                <Link to={`/projects/${p.id}`} className="text-xs font-bold text-electric-600 hover:underline">
                  Open Project →
                </Link>
                {isFreelancer && (
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => openEdit(p)}
                      title="Edit Project"
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                    >
                      <Edit3 className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleArchive(p)}
                      title={p.status === 'archived' ? 'Restore Project' : 'Archive Project'}
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-amber-600"
                    >
                      <Archive className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(p)}
                      title="Delete Project"
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Edit Modal */}
      <Modal
        open={Boolean(editingProject)}
        onClose={() => setEditingProject(null)}
        title="Edit Project Details"
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Project Name</label>
            <input
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Description</label>
            <textarea
              rows={3}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="input-field"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Status</label>
              <select
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value })}
                className="input-field"
              >
                <option value="brief_pending">Brief Preparation</option>
                <option value="scope_review">Scope Review</option>
                <option value="active">In Development</option>
                <option value="on_hold">On Hold</option>
                <option value="completed">Completed</option>
                <option value="archived">Archived</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Deadline</label>
              <input
                type="date"
                value={form.deadline ? form.deadline.slice(0, 10) : ''}
                onChange={(e) => setForm({ ...form, deadline: e.target.value })}
                className="input-field"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2.5 pt-2">
            <button type="button" onClick={() => setEditingProject(null)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Saving...' : 'Save Changes'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Confirm Project Deletion"
        maxWidth="max-w-md"
      >
        <p className="text-sm text-slate-600">
          Are you sure you want to permanently delete <strong>{deleteTarget?.name}</strong> and all its briefs,
          clarifications, proposals, and version history?
        </p>
        <div className="mt-5 flex justify-end gap-2.5">
          <button type="button" onClick={() => setDeleteTarget(null)} className="btn-secondary">
            Cancel
          </button>
          <button
            type="button"
            onClick={handleDeleteConfirm}
            className="rounded-xl bg-rose-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-rose-700"
          >
            Delete Permanently
          </button>
        </div>
      </Modal>
    </div>
  )
}
