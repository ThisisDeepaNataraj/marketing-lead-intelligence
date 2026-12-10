import React, { useEffect, useState } from 'react'
import { Building2, Search } from 'lucide-react'
import { apiClient } from '@/api/client'
import { EmptyState } from '@/components/EmptyState'
import { StatusBadge } from '@/components/StatusBadge'
import type { CompanyItem, LeadItem } from '@/types'

export const CompaniesPage: React.FC = () => {
  const [companies, setCompanies] = useState<CompanyItem[]>([])
  const [search, setSearch] = useState('')
  const [detail, setDetail] = useState<{ company: CompanyItem; leads: LeadItem[] } | null>(null)

  useEffect(() => {
    const load = async () => {
      const res = await apiClient.get('/companies/', { params: search ? { search } : {} })
      setCompanies(res.data.results || res.data || [])
    }
    void load()
  }, [search])

  const openCompany = async (id: string) => {
    const res = await apiClient.get(`/companies/${id}/`)
    setDetail(res.data)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Companies Directory</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Normalized organizations with consolidated lead counts and graph sync state.
          </p>
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter companies..."
            className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 pl-9 pr-3 py-2 text-sm"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-4">
          {companies.length === 0 ? (
            <div className="sm:col-span-2">
              <EmptyState
                icon={<Building2 className="h-5 w-5" />}
                title="No companies discovered yet"
                description="Companies are automatically normalized and linked when lead documents are processed."
              />
            </div>
          ) : (
            companies.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => void openCompany(c.id)}
                className="text-left rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-4 hover:border-brand-500 transition"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="font-semibold text-slate-900 dark:text-white">{c.name}</div>
                  <StatusBadge value={c.graph_sync_status === 'FAILED' ? 'GRAPH_SYNC_OFF' : c.graph_sync_status} />
                </div>
                <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  {c.industry || 'Industry unspecified'} · {c.location || 'Location unspecified'}
                </div>
                <div className="mt-3 text-xs font-medium text-brand-600 dark:text-brand-100">
                  {c.lead_count} associated lead(s)
                </div>
              </button>
            ))
          )}
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5">
          <h2 className="text-base font-semibold mb-3">Company Contacts</h2>
          {detail ? (
            <div className="space-y-3">
              <div className="font-bold">{detail.company.name}</div>
              {detail.leads.map((l) => (
                <div key={l.id} className="rounded-lg bg-slate-50 dark:bg-navy-850 p-3 text-xs space-y-1">
                  <div className="font-semibold text-sm">{l.full_name}</div>
                  <div className="text-slate-500">{l.job_title || 'Contact'} · {l.email || 'No email'}</div>
                  <StatusBadge value={l.lead_status} />
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-500">Select a company card to view its linked leads.</p>
          )}
        </div>
      </div>
    </div>
  )
}
