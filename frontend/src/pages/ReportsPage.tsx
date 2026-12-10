import React, { useState } from 'react'
import { FileDown, FileSpreadsheet, FileText } from 'lucide-react'
import { apiClient } from '@/api/client'

export const ReportsPage: React.FC = () => {
  const [locationFilter, setLocationFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [sourceFilter, setSourceFilter] = useState('')
  const [downloading, setDownloading] = useState('')

  const downloadBlob = async (url: string, filename: string, params: Record<string, string> = {}) => {
    setDownloading(filename)
    try {
      const res = await apiClient.get(url, { params, responseType: 'blob' })
      const blobUrl = window.URL.createObjectURL(new Blob([res.data]))
      const link = document.createElement('a')
      link.href = blobUrl
      link.setAttribute('download', filename)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(blobUrl)
    } finally {
      setDownloading('')
    }
  }

  const leadFilterParams: Record<string, string> = {}
  if (locationFilter.trim()) leadFilterParams.location = locationFilter.trim()
  if (statusFilter) leadFilterParams.status = statusFilter
  if (sourceFilter.trim()) leadFilterParams.source = sourceFilter.trim()

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Reports & Exports</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Generate timestamped CSV, Excel, and PDF reports with applied filter metadata.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 space-y-4">
        <h2 className="text-base font-semibold">Filtered Lead Exports</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input
            type="text"
            value={locationFilter}
            onChange={(e) => setLocationFilter(e.target.value)}
            placeholder="Filter location (e.g. Chennai)"
            className="rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 px-3 py-2 text-sm"
          />
          <input
            type="text"
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            placeholder="Filter source (e.g. LinkedIn)"
            className="rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 px-3 py-2 text-sm"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Export status filter"
            className="rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 px-3 py-2 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="QUALIFIED">QUALIFIED</option>
            <option value="NEW">NEW</option>
            <option value="CONVERTED">CONVERTED</option>
            <option value="UNQUALIFIED">UNQUALIFIED</option>
          </select>
        </div>

        <div className="flex flex-wrap gap-3 pt-2">
          <button
            type="button"
            disabled={!!downloading}
            onClick={() =>
              void downloadBlob('/reports/leads/export/', 'leads_export.csv', {
                ...leadFilterParams,
                export_format: 'csv',
              })
            }
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium px-4 py-2"
          >
            <FileDown className="h-4 w-4" /> Export CSV
          </button>
          <button
            type="button"
            disabled={!!downloading}
            onClick={() =>
              void downloadBlob('/reports/leads/export/', 'leads_export.xlsx', {
                ...leadFilterParams,
                export_format: 'xlsx',
              })
            }
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-medium px-4 py-2"
          >
            <FileSpreadsheet className="h-4 w-4" /> Export Excel (XLSX)
          </button>
          <button
            type="button"
            disabled={!!downloading}
            onClick={() =>
              void downloadBlob('/reports/leads/export/', 'leads_export.pdf', {
                ...leadFilterParams,
                export_format: 'pdf',
              })
            }
            className="inline-flex items-center gap-2 rounded-lg bg-navy-900 dark:bg-navy-700 hover:bg-navy-800 text-white text-sm font-medium px-4 py-2"
          >
            <FileText className="h-4 w-4" /> Export PDF Report
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 space-y-4">
        <h2 className="text-base font-semibold">Analytics & Processing Summary Reports</h2>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            disabled={!!downloading}
            onClick={() =>
              void downloadBlob('/reports/analytics/export/', 'analytics_summary.pdf', {
                export_format: 'pdf',
              })
            }
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 dark:border-navy-700 px-4 py-2 text-sm font-medium hover:bg-slate-50 dark:hover:bg-navy-800"
          >
            <FileText className="h-4 w-4" /> Download Analytics PDF
          </button>
          <button
            type="button"
            disabled={!!downloading}
            onClick={() =>
              void downloadBlob('/reports/analytics/export/', 'analytics_summary.xlsx', {
                export_format: 'xlsx',
              })
            }
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 dark:border-navy-700 px-4 py-2 text-sm font-medium hover:bg-slate-50 dark:hover:bg-navy-800"
          >
            <FileSpreadsheet className="h-4 w-4" /> Download Analytics & Processing XLSX
          </button>
        </div>
      </div>
    </div>
  )
}
