import React, { useState } from 'react'
import { CheckCircle2, KeyRound, Save, User } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { authAPI } from '../services/api'
import StatusBadge from '../components/common/StatusBadge'
import { extractErrorMessage, formatDate } from '../utils/formatters'

export default function ProfilePage() {
  const { user, refreshUser } = useAuth()
  const isFreelancer = String(user?.role || '').trim().toLowerCase() === 'freelancer'

  const [profileForm, setProfileForm] = useState({
    name: user?.name || '',
    company: user?.company || '',
    title: user?.title || '',
    skillsText: (user?.skills || []).join(', '),
    experience: user?.experience || '',
    experience_years: user?.experience_years || 0,
    portfolio_url: user?.portfolio_url || '',
    availability: user?.availability || 'available',
    hourly_rate: user?.hourly_rate ?? '',
    daily_working_hours: user?.daily_working_hours ?? 6,
    bio: user?.bio || '',
  })
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '' })
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [saving, setSaving] = useState(false)

  const handleProfileSave = async (e) => {
    e.preventDefault()
    setMsg('')
    setErr('')
    setSaving(true)
    try {
      const payload = {
        name: profileForm.name,
        title: profileForm.title,
        bio: profileForm.bio,
        ...(isFreelancer
          ? {
              skills: profileForm.skillsText
                .split(',')
                .map((s) => s.trim())
                .filter(Boolean),
              experience: profileForm.experience,
              experience_years: Number(profileForm.experience_years || 0),
              portfolio_url: profileForm.portfolio_url,
              availability: profileForm.availability,
              ...(profileForm.hourly_rate !== '' && Number(profileForm.hourly_rate) > 0
                ? { hourly_rate: Number(profileForm.hourly_rate) }
                : {}),
              daily_working_hours: Number(profileForm.daily_working_hours || 6),
            }
          : {
              company: profileForm.company,
            }),
      }
      await authAPI.updateMe(payload)
      await refreshUser()
      setMsg('Profile updated successfully.')
    } catch (error) {
      setErr(extractErrorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  const handlePasswordChange = async (e) => {
    e.preventDefault()
    setMsg('')
    setErr('')
    setSaving(true)
    try {
      await authAPI.changePassword(pwForm)
      setPwForm({ current_password: '', new_password: '' })
      setMsg('Password changed successfully.')
    } catch (error) {
      setErr(extractErrorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          {isFreelancer ? 'My Freelancer Profile' : 'Client Profile & Security'}
        </h1>
        <p className="text-sm text-slate-500">
          {isFreelancer
            ? 'Clients see your skills, experience, portfolio, and availability in the Freelancer Directory.'
            : 'Manage your account identity, company details, and password.'}
        </p>
      </div>

      {msg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          <CheckCircle2 className="h-4 w-4" />
          <span>{msg}</span>
        </div>
      )}
      {err && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{err}</div>
      )}

      <div className="saas-card p-6">
        <div className="flex items-center gap-4 border-b border-slate-100 pb-5 mb-5">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-navy-900 text-xl font-bold text-white">
            {user?.name?.charAt(0)?.toUpperCase()}
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-900">{user?.name}</h2>
            <p className="text-sm text-slate-500">{user?.email}</p>
            <div className="mt-1.5 flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-electric-50 px-2.5 py-0.5 text-xs font-semibold uppercase text-electric-700">
                {user?.role}
              </span>
              {isFreelancer && <StatusBadge status={user?.availability || 'available'} />}
              <span className="text-xs text-slate-400">Joined {formatDate(user?.created_at)}</span>
            </div>
          </div>
        </div>

        <form onSubmit={handleProfileSave} className="space-y-4">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-800">
            <User className="h-4 w-4 text-electric-600" />
            <span>Profile Details</span>
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name</label>
              <input
                type="text"
                required
                value={profileForm.name}
                onChange={(e) => setProfileForm({ ...profileForm, name: e.target.value })}
                className="input-field"
              />
            </div>
            {isFreelancer ? (
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Professional Headline</label>
                <input
                  type="text"
                  value={profileForm.title}
                  onChange={(e) => setProfileForm({ ...profileForm, title: e.target.value })}
                  placeholder="Full-Stack Developer"
                  className="input-field"
                />
              </div>
            ) : (
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Company / Business Name</label>
                <input
                  type="text"
                  value={profileForm.company}
                  onChange={(e) => setProfileForm({ ...profileForm, company: e.target.value })}
                  className="input-field"
                />
              </div>
            )}
          </div>

          {isFreelancer && (
            <>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Skills (comma-separated)
                </label>
                <input
                  type="text"
                  value={profileForm.skillsText}
                  onChange={(e) => setProfileForm({ ...profileForm, skillsText: e.target.value })}
                  placeholder="React, FastAPI, MongoDB, Tailwind CSS"
                  className="input-field"
                />
              </div>

              <div className="grid sm:grid-cols-3 gap-4">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Experience Summary</label>
                  <input
                    type="text"
                    value={profileForm.experience}
                    onChange={(e) => setProfileForm({ ...profileForm, experience: e.target.value })}
                    className="input-field"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Years of Experience</label>
                  <input
                    type="number"
                    min="0"
                    max="60"
                    value={profileForm.experience_years}
                    onChange={(e) => setProfileForm({ ...profileForm, experience_years: e.target.value })}
                    className="input-field"
                  />
                </div>
              </div>

              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Portfolio URL</label>
                  <input
                    type="url"
                    value={profileForm.portfolio_url}
                    onChange={(e) => setProfileForm({ ...profileForm, portfolio_url: e.target.value })}
                    placeholder="https://..."
                    className="input-field"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Availability</label>
                  <select
                    value={profileForm.availability}
                    onChange={(e) => setProfileForm({ ...profileForm, availability: e.target.value })}
                    className="input-field"
                  >
                    <option value="available">Available (Full-Time)</option>
                    <option value="part_time">Available (Part-Time)</option>
                    <option value="busy">Busy (Limited Capacity)</option>
                    <option value="unavailable">Unavailable</option>
                  </select>
                </div>
              </div>

              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">
                    Default Hourly Rate (₹ / hr)
                  </label>
                  <input
                    type="number"
                    min="1"
                    step="50"
                    value={profileForm.hourly_rate}
                    onChange={(e) => setProfileForm({ ...profileForm, hourly_rate: e.target.value })}
                    placeholder="e.g., 500"
                    className="input-field"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">
                    Daily Working Hours (hrs / day)
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="16"
                    step="0.5"
                    value={profileForm.daily_working_hours}
                    onChange={(e) => setProfileForm({ ...profileForm, daily_working_hours: e.target.value })}
                    className="input-field"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Bio / Overview</label>
                <textarea
                  rows={3}
                  value={profileForm.bio}
                  onChange={(e) => setProfileForm({ ...profileForm, bio: e.target.value })}
                  placeholder="Describe your experience, domain focus, and delivery approach..."
                  className="input-field"
                />
              </div>
            </>
          )}

          <button type="submit" disabled={saving} className="btn-primary">
            <Save className="h-4 w-4" />
            Save Profile
          </button>
        </form>
      </div>

      <div className="saas-card p-6">
        <form onSubmit={handlePasswordChange} className="space-y-4">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-800">
            <KeyRound className="h-4 w-4 text-cyanbrand-600" />
            <span>Change Password</span>
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Current Password</label>
              <input
                type="password"
                required
                value={pwForm.current_password}
                onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">New Password</label>
              <input
                type="password"
                required
                minLength={6}
                value={pwForm.new_password}
                onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
                className="input-field"
              />
            </div>
          </div>
          <button type="submit" disabled={saving} className="btn-secondary">
            Update Password
          </button>
        </form>
      </div>
    </div>
  )
}
