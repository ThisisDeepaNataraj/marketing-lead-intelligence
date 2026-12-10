import React, { useEffect, useState } from 'react'
import { apiClient } from '@/api/client'
import { useAuth } from '@/context/AuthContext'
import { useTheme, type ThemePreference } from '@/context/ThemeContext'

interface MemberItem {
  id: string
  email: string
  full_name: string
  role: string
}

export const SettingsPage: React.FC = () => {
  const { user, activeOrg, refreshProfile } = useAuth()
  const { preference, setPreference } = useTheme()

  const [fullName, setFullName] = useState(user?.full_name || '')
  const [jobTitle, setJobTitle] = useState(user?.job_title || '')
  const [newOrgName, setNewOrgName] = useState('')
  const [members, setMembers] = useState<MemberItem[]>([])
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState('ANALYST')
  const [statusMsg, setStatusMsg] = useState('')

  useEffect(() => {
    if (activeOrg) {
      apiClient
        .get<MemberItem[]>('/orgs/members/')
        .then((r) => setMembers(r.data))
        .catch(() => {})
    }
  }, [activeOrg])

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault()
    await apiClient.patch('/auth/profile/', { full_name: fullName, job_title: jobTitle })
    await refreshProfile()
    setStatusMsg('Profile updated.')
  }

  const createOrg = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newOrgName.trim()) return
    await apiClient.post('/orgs/', { name: newOrgName.trim() })
    setNewOrgName('')
    await refreshProfile()
    setStatusMsg('Organization created.')
  }

  const addMember = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiClient.post('/orgs/members/', { email: inviteEmail, role: inviteRole })
      setInviteEmail('')
      const r = await apiClient.get<MemberItem[]>('/orgs/members/')
      setMembers(r.data)
      setStatusMsg('Member updated.')
    } catch (err: unknown) {
      setStatusMsg(
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
          'Unable to add member.',
      )
    }
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Workspace Settings</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Manage profile, appearance preference, organizations, and role-based access control.
        </p>
      </div>

      {statusMsg && (
        <div role="status" className="rounded-lg border border-brand-500/30 bg-brand-50 dark:bg-navy-800 px-4 py-2.5 text-sm">
          {statusMsg}
        </div>
      )}

      {/* Appearance 3-state control */}
      <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 space-y-3">
        <h2 className="text-base font-semibold">Appearance</h2>
        <div className="flex flex-wrap gap-2">
          {(['system', 'light', 'dark'] as ThemePreference[]).map((opt) => (
            <button
              key={opt}
              type="button"
              onClick={() => setPreference(opt)}
              className={`px-4 py-2 rounded-lg text-sm font-medium border capitalize ${
                preference === opt
                  ? 'bg-brand-600 text-white border-brand-600'
                  : 'border-slate-300 dark:border-navy-700'
              }`}
            >
              {opt}
            </button>
          ))}
        </div>
      </div>

      {/* Profile */}
      <form
        onSubmit={saveProfile}
        className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 space-y-4"
      >
        <h2 className="text-base font-semibold">User Profile</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="prof-name" className="block text-xs font-medium mb-1">Full Name</label>
            <input
              id="prof-name"
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="prof-title" className="block text-xs font-medium mb-1">Job Title</label>
            <input
              id="prof-title"
              type="text"
              value={jobTitle}
              onChange={(e) => setJobTitle(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 px-3 py-2 text-sm"
            />
          </div>
        </div>
        <button type="submit" className="rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium px-4 py-2">
          Save Profile
        </button>
      </form>

      {/* Organization Management */}
      <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 space-y-4">
        <h2 className="text-base font-semibold">Organizations & Team Members ({activeOrg?.name})</h2>
        <form onSubmit={createOrg} className="flex gap-2">
          <input
            type="text"
            value={newOrgName}
            onChange={(e) => setNewOrgName(e.target.value)}
            placeholder="New organization name..."
            className="flex-1 rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 px-3 py-2 text-sm"
          />
          <button type="submit" className="rounded-lg border border-slate-300 dark:border-navy-700 px-4 py-2 text-sm font-medium">
            Create Org
          </button>
        </form>

        {activeOrg?.role === 'ADMIN' && (
          <form onSubmit={addMember} className="flex flex-col sm:flex-row gap-2 pt-2">
            <input
              type="email"
              required
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="Registered user email..."
              className="flex-1 rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 px-3 py-2 text-sm"
            />
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value)}
              aria-label="Member role"
              className="rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 px-3 py-2 text-sm"
            >
              <option value="ADMIN">ADMIN</option>
              <option value="ANALYST">ANALYST</option>
              <option value="REVIEWER">REVIEWER</option>
              <option value="VIEWER">VIEWER</option>
            </select>
            <button type="submit" className="rounded-lg bg-brand-600 text-white text-sm font-medium px-4 py-2">
              Add / Update Member
            </button>
          </form>
        )}

        <div className="divide-y divide-slate-100 dark:divide-navy-800 text-sm">
          {members.map((m) => (
            <div key={m.id} className="py-2 flex items-center justify-between">
              <div>
                <span className="font-medium">{m.full_name}</span>{' '}
                <span className="text-xs text-slate-500">({m.email})</span>
              </div>
              <span className="text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 dark:bg-navy-800">
                {m.role}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
