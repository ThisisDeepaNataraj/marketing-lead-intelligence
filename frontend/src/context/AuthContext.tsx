import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { apiClient } from '@/api/client'
import type { OrganizationSummary, UserProfile } from '@/types'

interface RegisterPayload {
  email: string
  password: string
  full_name: string
  job_title?: string
  organization_name: string
}

interface AuthContextValue {
  user: UserProfile | null
  activeOrg: OrganizationSummary | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (payload: RegisterPayload) => Promise<void>
  logout: () => Promise<void>
  refreshProfile: () => Promise<void>
  switchOrganization: (orgId: string) => void
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null)
  const [activeOrgId, setActiveOrgId] = useState<string | null>(() =>
    localStorage.getItem('mlip_active_org_id'),
  )
  const [loading, setLoading] = useState<boolean>(true)

  const syncActiveOrg = useCallback((profile: UserProfile, preferredOrgId?: string | null) => {
    const orgs = profile.organizations || []
    const currentId = preferredOrgId || localStorage.getItem('mlip_active_org_id')
    const matched =
      orgs.find((o) => o.id === currentId) || orgs.find((o) => o.is_default) || orgs[0] || null
    if (matched) {
      localStorage.setItem('mlip_active_org_id', matched.id)
      setActiveOrgId(matched.id)
    } else {
      localStorage.removeItem('mlip_active_org_id')
      setActiveOrgId(null)
    }
  }, [])

  const refreshProfile = useCallback(async () => {
    const token = localStorage.getItem('mlip_access_token')
    if (!token) {
      setUser(null)
      setLoading(false)
      return
    }
    try {
      const res = await apiClient.get<UserProfile>('/auth/profile/')
      setUser(res.data)
      syncActiveOrg(res.data)
    } catch {
      localStorage.removeItem('mlip_access_token')
      localStorage.removeItem('mlip_refresh_token')
      setUser(null)
    } finally {
      setLoading(false)
    }
  }, [syncActiveOrg])

  useEffect(() => {
    void refreshProfile()
  }, [refreshProfile])

  const login = async (email: string, password: string) => {
    const res = await apiClient.post('/auth/login/', { email, password })
    localStorage.setItem('mlip_access_token', res.data.access)
    localStorage.setItem('mlip_refresh_token', res.data.refresh)
    setUser(res.data.user)
    syncActiveOrg(res.data.user, res.data.active_organization_id)
  }

  const register = async (payload: RegisterPayload) => {
    const res = await apiClient.post('/auth/register/', payload)
    localStorage.setItem('mlip_access_token', res.data.access)
    localStorage.setItem('mlip_refresh_token', res.data.refresh)
    setUser(res.data.user)
    syncActiveOrg(res.data.user, res.data.active_organization_id)
  }

  const logout = async () => {
    const refresh = localStorage.getItem('mlip_refresh_token')
    try {
      if (refresh) {
        await apiClient.post('/auth/logout/', { refresh })
      }
    } finally {
      localStorage.removeItem('mlip_access_token')
      localStorage.removeItem('mlip_refresh_token')
      localStorage.removeItem('mlip_active_org_id')
      setUser(null)
      setActiveOrgId(null)
    }
  }

  const switchOrganization = (orgId: string) => {
    localStorage.setItem('mlip_active_org_id', orgId)
    setActiveOrgId(orgId)
  }

  const activeOrg =
    user?.organizations?.find((o) => o.id === activeOrgId) || user?.organizations?.[0] || null

  return (
    <AuthContext.Provider
      value={{
        user,
        activeOrg,
        loading,
        login,
        register,
        logout,
        refreshProfile,
        switchOrganization,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
