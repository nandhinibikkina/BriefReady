import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bell, CheckCheck } from 'lucide-react'
import { notificationsAPI } from '../services/api'
import EmptyState from '../components/common/EmptyState'
import { extractErrorMessage, formatDateTime } from '../utils/formatters'

export default function NotificationsPage() {
  const navigate = useNavigate()
  const [items, setItems] = useState([])
  const [unread, setUnread] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async () => {
    setLoading(true)
    try {
      const data = await notificationsAPI.list()
      setItems(data.items || [])
      setUnread(data.unread_count || 0)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleMarkAll = async () => {
    await notificationsAPI.markAllRead()
    load()
  }

  const handleClick = async (n) => {
    if (!n.is_read) {
      await notificationsAPI.markRead(n.id)
    }
    if (n.link) {
      navigate(n.link)
    } else {
      load()
    }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Notifications</h1>
          <p className="text-sm text-slate-500">
            Stay updated on new proposals, approvals, rejections, modification requests, and scope updates.
          </p>
        </div>
        {unread > 0 && (
          <button type="button" onClick={handleMarkAll} className="btn-secondary text-xs">
            <CheckCheck className="h-4 w-4 text-electric-600" />
            Mark all as read ({unread})
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {loading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-electric-600 border-t-transparent" />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={Bell}
          title="All caught up"
          description="In-app notifications appear here whenever proposals are submitted or decided."
        />
      ) : (
        <div className="space-y-3">
          {items.map((n) => (
            <button
              key={n.id}
              type="button"
              onClick={() => handleClick(n)}
              className={`w-full text-left saas-card p-4 transition hover:border-electric-300 ${
                !n.is_read ? 'border-electric-300 bg-electric-50/40' : ''
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-bold text-slate-900">{n.title}</span>
                <div className="flex items-center gap-2">
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                    {n.type.replace(/_/g, ' ')}
                  </span>
                  {!n.is_read && <span className="h-2.5 w-2.5 rounded-full bg-electric-600" />}
                </div>
              </div>
              <p className="mt-1 text-xs text-slate-600">{n.message}</p>
              <p className="mt-1.5 text-[11px] text-slate-400">{formatDateTime(n.created_at)}</p>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
