import React, { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  Activity,
  Bell,
  BrainCircuit,
  Briefcase,
  CheckSquare,
  ClipboardList,
  FileCheck2,
  FolderKanban,
  GitBranch,
  GitCompare,
  Inbox,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Menu,
  MessageCircleQuestion,
  Send,
  ShieldCheck,
  Sparkles,
  User,
  Users,
  X,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { notificationsAPI } from '../../services/api'
import { formatDateTime } from '../../utils/formatters'

export default function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)
  const [notifications, setNotifications] = useState([])
  const [unreadCount, setUnreadCount] = useState(0)

  const loadNotifications = async () => {
    try {
      const data = await notificationsAPI.list()
      setNotifications(data.items || [])
      setUnreadCount(data.unread_count || 0)
    } catch {
      // Ignore transient polling errors
    }
  }

  useEffect(() => {
    loadNotifications()
    const interval = setInterval(loadNotifications, 20000)
    return () => clearInterval(interval)
  }, [])

  const handleMarkRead = async (n) => {
    if (!n.is_read) {
      await notificationsAPI.markRead(n.id)
      loadNotifications()
    }
    setNotifOpen(false)
    if (n.link) navigate(n.link)
  }

  const handleMarkAllRead = async () => {
    await notificationsAPI.markAllRead()
    loadNotifications()
  }

  const isFreelancer = String(user?.role || '').trim().toLowerCase() === 'freelancer'

  const clientNavItems = [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/find-freelancers', label: 'Find Freelancers', icon: Users },
    { to: '/client/requests', label: 'My Project Requests', icon: Send },
    { to: '/projects', label: 'My Active Projects', icon: FolderKanban },
    { to: '/requirements-analysis', label: 'Requirement Analysis', icon: BrainCircuit },
    { to: '/briefs', label: 'Project Briefs', icon: FileCheck2 },
    { to: '/clarifications', label: 'Clarification Questions', icon: MessageCircleQuestion },
    { to: '/scope-changes', label: 'Request Scope Change', icon: GitCompare },
    { to: '/client-portal', label: 'Feature Approvals', icon: ShieldCheck },
    { to: '/scope-history', label: 'Scope History', icon: GitBranch },
    { to: '/notifications', label: 'Notifications', icon: Bell, badge: unreadCount },
    { to: '/profile', label: 'Profile', icon: User },
  ]

  const freelancerNavItems = [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/profile', label: 'My Profile', icon: User },
    { to: '/freelancer/requests', label: 'Incoming Project Requests', icon: Inbox },
    { to: '/projects', label: 'My Active Projects', icon: FolderKanban },
    { to: '/requirements-analysis', label: 'Requirement Analysis', icon: BrainCircuit },
    { to: '/brief-generator', label: 'AI Brief Generator', icon: Sparkles },
    { to: '/workspace', label: 'Project Workspace', icon: Briefcase },
    { to: '/clarifications', label: 'Clarification Questions', icon: MessageCircleQuestion },
    { to: '/deliverables', label: 'Deliverables Checklist', icon: CheckSquare },
    { to: '/suggestions', label: 'AI Suggestions', icon: Lightbulb },
    { to: '/scope-changes', label: 'Scope Change Detector', icon: GitCompare },
    { to: '/proposals', label: 'Feature Proposals', icon: ClipboardList },
    { to: '/impact-analyzer', label: 'Scope Impact Analyzer', icon: Activity },
    { to: '/approval-status', label: 'Client Approval Status', icon: ShieldCheck },
    { to: '/versions', label: 'Version History', icon: GitBranch },
    { to: '/notifications', label: 'Notifications', icon: Bell, badge: unreadCount },
  ]

  const navItems = isFreelancer ? freelancerNavItems : clientNavItems

  const renderSidebarLinks = () => (
    <nav className="flex-1 space-y-1 px-3 py-4 overflow-y-auto">
      {navItems.map((item) => {
        const Icon = item.icon
        return (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `flex items-center justify-between rounded-xl px-3.5 py-2 text-[13px] font-medium transition-all ${
                isActive
                  ? 'bg-electric-600 text-white shadow-sm'
                  : 'text-slate-300 hover:bg-navy-800 hover:text-white'
              }`
            }
          >
            <span className="flex items-center gap-2.5 truncate">
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </span>
            {item.badge > 0 && (
              <span className="rounded-full bg-cyanbrand-500 px-2 py-0.5 text-[10px] font-bold text-navy-950 shrink-0">
                {item.badge}
              </span>
            )}
          </NavLink>
        )
      })}
    </nav>
  )

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 bg-navy-900 text-white border-r border-navy-800">
        <div className="flex h-16 items-center gap-2.5 px-5 border-b border-navy-800 shrink-0">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-electric-500 to-cyanbrand-500 text-white font-bold shadow-sm">
            BR
          </div>
          <div>
            <div className="font-display text-base font-bold tracking-tight text-white">BriefReady</div>
            <div className="text-[10px] text-cyanbrand-500 font-medium uppercase tracking-wider">
              {isFreelancer ? 'Freelancer Hub' : 'Client Hub'}
            </div>
          </div>
        </div>

        {renderSidebarLinks()}

        <div className="border-t border-navy-800 p-4 shrink-0">
          <div className="rounded-xl bg-navy-800/80 p-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-white truncate">{user?.name}</span>
              <span className="rounded-md bg-cyanbrand-500/20 px-2 py-0.5 text-[10px] font-bold uppercase text-cyanbrand-100 shrink-0">
                {user?.role}
              </span>
            </div>
            <p className="mt-0.5 text-[11px] text-slate-400 truncate">{user?.email}</p>
            <button
              type="button"
              onClick={() => {
                logout()
                navigate('/login')
              }}
              className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg bg-navy-900/90 px-3 py-1.5 text-xs font-semibold text-slate-300 hover:bg-navy-950 hover:text-white transition"
            >
              <LogOut className="h-3.5 w-3.5" />
              Logout
            </button>
          </div>
        </div>
      </aside>

      {/* Mobile Sidebar Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-navy-950/60 backdrop-blur-sm" onClick={() => setSidebarOpen(false)} />
          <aside className="relative z-10 flex w-72 flex-col bg-navy-900 text-white">
            <div className="flex h-16 items-center justify-between px-5 border-b border-navy-800">
              <div className="flex items-center gap-2.5">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-electric-600 font-bold text-sm">
                  BR
                </div>
                <span className="font-display font-bold">BriefReady</span>
              </div>
              <button
                type="button"
                onClick={() => setSidebarOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderSidebarLinks()}
            <div className="border-t border-navy-800 p-4">
              <button
                type="button"
                onClick={() => {
                  logout()
                  navigate('/login')
                }}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-navy-800 px-3 py-2 text-xs font-semibold text-slate-200"
              >
                <LogOut className="h-4 w-4" />
                Logout
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col lg:pl-64 min-w-0">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white/90 px-4 sm:px-6 backdrop-blur-md">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:block">
              <p className="text-xs font-medium text-slate-500">
                From Project Clarity to Continuous Scope Management
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span
              className={`hidden sm:inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold ${
                isFreelancer
                  ? 'bg-electric-50 text-electric-700 border border-electric-200'
                  : 'bg-cyanbrand-50 text-cyanbrand-600 border border-cyanbrand-100'
              }`}
            >
              {isFreelancer ? 'Freelancer Account' : 'Client Account'}
            </span>

            {/* Notification Bell */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((v) => !v)
                  loadNotifications()
                }}
                className="relative rounded-xl border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50 transition"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-electric-600 px-1 text-[10px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl border border-slate-200 bg-white shadow-elevated z-50">
                  <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
                    <span className="text-sm font-bold text-slate-900">Notifications</span>
                    {unreadCount > 0 && (
                      <button
                        type="button"
                        onClick={handleMarkAllRead}
                        className="text-xs font-semibold text-electric-600 hover:underline"
                      >
                        Mark all read
                      </button>
                    )}
                  </div>
                  <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                    {notifications.length === 0 ? (
                      <div className="px-4 py-8 text-center text-xs text-slate-500">
                        No notifications yet.
                      </div>
                    ) : (
                      notifications.slice(0, 8).map((n) => (
                        <button
                          key={n.id}
                          type="button"
                          onClick={() => handleMarkRead(n)}
                          className={`w-full text-left px-4 py-3 hover:bg-slate-50 transition ${
                            !n.is_read ? 'bg-electric-50/40' : ''
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <p className="text-xs font-semibold text-slate-900">{n.title}</p>
                            {!n.is_read && <span className="mt-1 h-2 w-2 rounded-full bg-electric-600 shrink-0" />}
                          </div>
                          <p className="mt-1 text-xs text-slate-600 line-clamp-2">{n.message}</p>
                          <p className="mt-1 text-[10px] text-slate-400">{formatDateTime(n.created_at)}</p>
                        </button>
                      ))
                    )}
                  </div>
                  <div className="border-t border-slate-100 px-4 py-2.5 text-center">
                    <Link
                      to="/notifications"
                      onClick={() => setNotifOpen(false)}
                      className="text-xs font-semibold text-electric-600 hover:underline"
                    >
                      View all notifications
                    </Link>
                  </div>
                </div>
              )}
            </div>

            <Link
              to="/profile"
              className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
            >
              <div className="flex h-6 w-6 items-center justify-center rounded-full bg-navy-900 text-[11px] font-bold text-white">
                {user?.name?.charAt(0)?.toUpperCase() || 'U'}
              </div>
              <span className="hidden md:inline max-w-[120px] truncate">{user?.name}</span>
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
