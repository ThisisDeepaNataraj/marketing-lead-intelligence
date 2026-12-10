import React, { useCallback, useEffect, useState } from 'react'
import { CheckCircle2, Search, ShieldAlert } from 'lucide-react'
import { apiClient } from '@/api/client'
import { EmptyState } from '@/components/EmptyState'
import { StatusBadge } from '@/components/StatusBadge'
import type { LeadItem } from '@/types'

export const LeadsPage: React.FC = () => {
  const [leads, setLeads] = useState<LeadItem[]>([])
  const [selectedLead, setSelectedLead] = useState<LeadItem | null>(null)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [locationFilter, setLocationFilter] = useState('')
  const [loading, setLoading] = useState(true)

  const loadLeads = useCallback(async () => {
    setLoading(true)
    try {
      const params: Record<string, string> = {}
      if (search.trim()) params.search = search.trim()
      if (statusFilter) params.status = statusFilter
      if (locationFilter.trim()) params.location = locationFilter.trim()
      const res = await apiClient.get('/leads/', { params })
      setLeads(res.data.results || res.data || [])
    } finally {
      setLoading(false)
    }
  }, [search, statusFilter, locationFilter])

  useEffect(() => {
    void loadLeads()
  }, [loadLeads])

  const updateLeadStatus = async (leadId: string, newStatus: string, verify = false) => {
    const payload: Record<string, unknown> = { lead_status: newStatus }
    if (verify) payload.needs_review = false
    const res = await apiClient.patch<LeadItem>(`/leads/${leadId}/`, payload)
    setSelectedLead(res.data)
    await loadLeads()
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Structured Leads</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Filter, verify low-confidence extractions, and inspect original document evidence.
        </p>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3 rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-4">
        <div className="relative md:col-span-2">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search name, email, company, product..."
            className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 pl-9 pr-3 py-2 text-sm"
          />
        </div>
        <input
          type="text"
          value={locationFilter}
          onChange={(e) => setLocationFilter(e.target.value)}
          placeholder="Filter by location (e.g. Chennai)"
          className="rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 px-3 py-2 text-sm"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by lead status"
          className="rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="NEW">NEW</option>
          <option value="CONTACTED">CONTACTED</option>
          <option value="QUALIFIED">QUALIFIED</option>
          <option value="UNQUALIFIED">UNQUALIFIED</option>
          <option value="CONVERTED">CONVERTED</option>
          <option value="DUPLICATE">DUPLICATE</option>
        </select>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5">
          {loading ? (
            <p className="text-sm text-slate-500">Loading leads...</p>
          ) : leads.length === 0 ? (
            <EmptyState
              title="No matching leads"
              description="Upload a dataset or adjust your active filters to view structured leads."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-navy-800">
                  <tr>
                    <th className="py-2 pr-3">Lead</th>
                    <th className="py-2 pr-3">Company</th>
                    <th className="py-2 pr-3">Location</th>
                    <th className="py-2 pr-3">Source</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2">Confidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                  {leads.map((lead) => (
                    <tr
                      key={lead.id}
                      onClick={() => setSelectedLead(lead)}
                      className="cursor-pointer hover:bg-slate-50 dark:hover:bg-navy-850"
                    >
                      <td className="py-2.5 pr-3">
                        <div className="font-medium flex items-center gap-1.5">
                          <span>{lead.full_name}</span>
                          {lead.needs_review && (
                            <span title="Flagged for human review">
                              <ShieldAlert className="h-3.5 w-3.5 text-amber-500" />
                            </span>
                          )}
                        </div>
                        <div className="text-xs text-slate-500">{lead.email || lead.normalized_phone || 'No contact'}</div>
                      </td>
                      <td className="py-2.5 pr-3">{lead.company_name || '—'}</td>
                      <td className="py-2.5 pr-3">{lead.location || '—'}</td>
                      <td className="py-2.5 pr-3 text-xs">{lead.marketing_source_name || '—'}</td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge value={lead.lead_status} />
                      </td>
                      <td className="py-2.5 text-xs">{Math.round(lead.confidence_score * 100)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 space-y-4">
          <h2 className="text-base font-semibold">Lead Evidence & Verification</h2>
          {selectedLead ? (
            <div className="space-y-3 text-sm">
              <div>
                <div className="text-lg font-bold">{selectedLead.full_name}</div>
                <div className="text-xs text-slate-500">
                  {selectedLead.job_title || 'Role unspecified'} · {selectedLead.company_name || 'Independent'}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div><strong>Email:</strong> {selectedLead.email || '—'}</div>
                <div><strong>Phone:</strong> {selectedLead.normalized_phone || selectedLead.phone || '—'}</div>
                <div><strong>Location:</strong> {selectedLead.location || '—'}</div>
                <div><strong>Industry:</strong> {selectedLead.industry || '—'}</div>
                <div><strong>Source:</strong> {selectedLead.marketing_source_name || '—'}</div>
                <div><strong>Campaign:</strong> {selectedLead.campaign_name || '—'}</div>
              </div>
              {selectedLead.interests.length > 0 && (
                <div>
                  <div className="text-xs font-semibold mb-1">Product Interests</div>
                  <div className="flex flex-wrap gap-1.5">
                    {selectedLead.interests.map((i) => (
                      <span
                        key={i.id}
                        className="px-2 py-0.5 rounded bg-brand-50 dark:bg-navy-800 text-brand-700 dark:text-brand-100 text-xs"
                      >
                        {i.product_or_service}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              <div>
                <div className="text-xs font-semibold mb-1">
                  Source Evidence ({selectedLead.source_file_name || selectedLead.extraction_method})
                </div>
                <blockquote className="rounded-lg bg-slate-100 dark:bg-navy-850 p-3 text-xs italic text-slate-700 dark:text-slate-300">
                  {selectedLead.source_snippet || 'Manual entry'}
                </blockquote>
              </div>
              <div className="pt-2 border-t border-slate-200 dark:border-navy-800 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => void updateLeadStatus(selectedLead.id, 'QUALIFIED', true)}
                  className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium px-3 py-1.5"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Mark Qualified & Verified
                </button>
                <button
                  type="button"
                  onClick={() => void updateLeadStatus(selectedLead.id, 'UNQUALIFIED', true)}
                  className="rounded-lg border border-slate-300 dark:border-navy-700 text-xs font-medium px-3 py-1.5"
                >
                  Mark Unqualified
                </button>
              </div>
            </div>
          ) : (
            <p className="text-sm text-slate-500">Click any lead row to inspect extracted fields and source snippets.</p>
          )}
        </div>
      </div>
    </div>
  )
}
