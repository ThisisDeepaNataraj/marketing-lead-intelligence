import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Megaphone,
  Network,
  Search,
  Share2,
  Sparkles,
  UploadCloud,
  Users,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiClient } from '@/api/client'
import { EmptyState } from '@/components/EmptyState'
import { StatusBadge } from '@/components/StatusBadge'
import type { LeadItem, ProcessingJobItem } from '@/types'

interface KPIResponse {
  total_leads: number
  unique_companies: number
  qualified_leads: number
  unqualified_leads: number
  duplicate_records: number
  total_campaigns: number
  total_marketing_sources: number
  needs_review_count: number
}

export const DashboardPage: React.FC = () => {
  const [kpis, setKpis] = useState<KPIResponse | null>(null)
  const [bySource, setBySource] = useState<{ name: string; count: number }[]>([])
  const [jobs, setJobs] = useState<ProcessingJobItem[]>([])
  const [nlQuery, setNlQuery] = useState('')
  const [nlResults, setNlResults] = useState<{
    target: string
    total_count: number
    results: LeadItem[] | { id: string; name: string; industry: string; location: string; lead_count: number }[]
  } | null>(null)
  const [nlLoading, setNlLoading] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        const [kpiRes, distRes, jobRes] = await Promise.all([
          apiClient.get<KPIResponse>('/analytics/kpis/'),
          apiClient.get('/analytics/distributions/'),
          apiClient.get('/processing/jobs/'),
        ])
        if (!active) return
        setKpis(kpiRes.data)
        setBySource(distRes.data.by_source || [])
        setJobs((jobRes.data.results || jobRes.data || []).slice(0, 5))
      } catch {
        if (active) setError('Failed to load dashboard summary.')
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => {
      active = false
    }
  }, [])

  const handleNlSearch = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!nlQuery.trim()) return
    setNlLoading(true)
    try {
      const res = await apiClient.post('/search/nl/', { query: nlQuery })
      setNlResults(res.data)
    } finally {
      setNlLoading(false)
    }
  }

  const kpiCards = kpis
    ? [
        { label: 'Total Leads', value: kpis.total_leads, icon: Users, accent: 'text-blue-600 dark:text-blue-400' },
        { label: 'Unique Companies', value: kpis.unique_companies, icon: Building2, accent: 'text-indigo-600 dark:text-indigo-400' },
        { label: 'Qualified Leads', value: kpis.qualified_leads, icon: CheckCircle2, accent: 'text-emerald-600 dark:text-emerald-400' },
        { label: 'Duplicate Records', value: kpis.duplicate_records, icon: AlertTriangle, accent: 'text-amber-600 dark:text-amber-400' },
        { label: 'Campaigns', value: kpis.total_campaigns, icon: Megaphone, accent: 'text-purple-600 dark:text-purple-400' },
        { label: 'Marketing Sources', value: kpis.total_marketing_sources, icon: Share2, accent: 'text-cyan-600 dark:text-cyan-400' },
      ]
    : []

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Marketing Lead Intelligence Overview
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Real-time pipeline health, entity intelligence, and natural-language lead discovery.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link
            to="/upload"
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-white px-4 py-2 text-sm font-medium transition"
          >
            <UploadCloud className="h-4 w-4" />
            Upload Data
          </Link>
          <Link
            to="/graph"
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 px-4 py-2 text-sm font-medium hover:bg-slate-50 dark:hover:bg-navy-800 transition"
          >
            <Network className="h-4 w-4" />
            Explore Graph
          </Link>
        </div>
      </div>

      {/* Natural-Language Search Bar */}
      <form
        onSubmit={handleNlSearch}
        className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-4 shadow-sm"
      >
        <label htmlFor="dashboard-nl-search" className="block text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
          Intelligent Natural-Language Search
        </label>
        <div className="flex flex-col sm:flex-row gap-2.5">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              id="dashboard-nl-search"
              type="search"
              enterKeyHint="search"
              value={nlQuery}
              onChange={(e) => setNlQuery(e.target.value)}
              placeholder='Try: "Show all leads from Chennai interested in CRM software."'
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
          <button
            type="submit"
            disabled={nlLoading}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-navy-900 dark:bg-brand-600 hover:bg-navy-800 dark:hover:bg-brand-700 text-white px-5 py-2.5 text-sm font-medium transition"
          >
            <Sparkles className="h-4 w-4" />
            {nlLoading ? 'Searching...' : 'Ask Platform'}
          </button>
        </div>

        {nlResults && (
          <div className="mt-4 pt-4 border-t border-slate-200 dark:border-navy-800">
            <div className="flex items-center justify-between text-xs text-slate-600 dark:text-slate-400 mb-2">
              <span>
                Matched <strong>{nlResults.total_count}</strong> {nlResults.target}
              </span>
              <button
                type="button"
                onClick={() => setNlResults(null)}
                className="text-brand-600 dark:text-brand-100 hover:underline"
              >
                Clear
              </button>
            </div>
            {nlResults.results.length === 0 ? (
              <p className="text-sm text-slate-500">No matching records found for that query.</p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {nlResults.results.slice(0, 6).map((item: any) => (
                  <div
                    key={item.id}
                    className="rounded-lg border border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 p-3 text-sm"
                  >
                    <div className="font-semibold text-slate-900 dark:text-white">
                      {item.full_name || item.name}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                      {item.company_name || item.industry || '—'} · {item.location || 'Unspecified'}
                    </div>
                    {item.lead_status && (
                      <div className="mt-2">
                        <StatusBadge value={item.lead_status} />
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </form>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-300 bg-rose-50 dark:bg-rose-950/40 p-4 text-sm text-rose-700 dark:text-rose-200">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid grid-cols-2 lg:grid-cols-6 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-24 rounded-xl bg-slate-200 dark:bg-navy-800 animate-pulse" />
          ))}
        </div>
      ) : kpis && kpis.total_leads === 0 ? (
        <EmptyState
          icon={<UploadCloud className="h-6 w-6" />}
          title="No marketing leads ingested yet"
          description="Upload CSV, Excel, PDF, DOCX, TXT, or paste raw lead notes to generate structured records, interactive knowledge graphs, and analytics."
          action={
            <Link
              to="/upload"
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 text-white px-4 py-2 text-sm font-medium hover:bg-brand-700"
            >
              Upload First Dataset <ArrowRight className="h-4 w-4" />
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
            {kpiCards.map(({ label, value, icon: Icon, accent }) => (
              <div
                key={label}
                className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-4 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</span>
                  <Icon className={`h-4 w-4 ${accent}`} />
                </div>
                <div className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">{value}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 shadow-sm">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-base font-semibold">Leads by Marketing Source</h2>
                <Link to="/analytics" className="text-xs text-brand-600 dark:text-brand-100 hover:underline">
                  Full Analytics
                </Link>
              </div>
              {bySource.length === 0 ? (
                <p className="text-sm text-slate-500 py-10 text-center">No marketing source records yet.</p>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={bySource}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 shadow-sm">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-base font-semibold">Recent Processing Jobs</h2>
                <Link to="/processing" className="text-xs text-brand-600 dark:text-brand-100 hover:underline">
                  View Pipeline
                </Link>
              </div>
              {jobs.length === 0 ? (
                <p className="text-sm text-slate-500 py-10 text-center">No processing jobs yet.</p>
              ) : (
                <div className="space-y-3">
                  {jobs.map((job) => (
                    <div
                      key={job.id}
                      className="flex items-center justify-between rounded-lg border border-slate-200 dark:border-navy-800 px-3.5 py-2.5"
                    >
                      <div className="min-w-0">
                        <div className="text-sm font-medium truncate">{job.uploaded_file_name}</div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">
                          {job.records_extracted} leads · {job.relationships_created} relationships
                        </div>
                      </div>
                      <StatusBadge value={job.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  )
}
