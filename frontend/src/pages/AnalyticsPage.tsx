import React, { useCallback, useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiClient } from '@/api/client'
import { EmptyState } from '@/components/EmptyState'

const CHART_COLORS = ['#2563eb', '#7c3aed', '#059669', '#d97706', '#0891b2', '#db2777']

export const AnalyticsPage: React.FC = () => {
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [kpis, setKpis] = useState<Record<string, number> | null>(null)
  const [dist, setDist] = useState<Record<string, { name: string; count: number; qualified_count?: number }[]> | null>(null)
  const [trends, setTrends] = useState<{ month: string; leads: number; qualified: number }[]>([])
  const [funnel, setFunnel] = useState<{ available: boolean; reason?: string; stages: { stage: string; count: number }[] } | null>(null)

  const loadAnalytics = useCallback(async () => {
    const params: Record<string, string> = {}
    if (dateFrom) params.date_from = dateFrom
    if (dateTo) params.date_to = dateTo
    const [kRes, dRes, tRes, fRes] = await Promise.all([
      apiClient.get('/analytics/kpis/', { params }),
      apiClient.get('/analytics/distributions/', { params }),
      apiClient.get('/analytics/trends/', { params }),
      apiClient.get('/analytics/funnel/', { params }),
    ])
    setKpis(kRes.data)
    setDist(dRes.data)
    setTrends(tRes.data.monthly_trends || [])
    setFunnel(fRes.data)
  }, [dateFrom, dateTo])

  useEffect(() => {
    void loadAnalytics()
  }, [loadAnalytics])

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Marketing Analytics</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Database-driven distributions, acquisition trends, and campaign performance.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div>
            <label htmlFor="date-from" className="block text-[11px] text-slate-500">From</label>
            <input
              id="date-from"
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label htmlFor="date-to" className="block text-[11px] text-slate-500">To</label>
            <input
              id="date-to"
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 px-2.5 py-1.5 text-xs"
            />
          </div>
          {(dateFrom || dateTo) && (
            <button
              type="button"
              onClick={() => {
                setDateFrom('')
                setDateTo('')
              }}
              className="mt-4 text-xs text-brand-600 hover:underline"
            >
              Reset
            </button>
          )}
        </div>
      </div>

      {kpis && (
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-3">
          {[
            ['Total Leads', kpis.total_leads],
            ['Companies', kpis.unique_companies],
            ['Qualified', kpis.qualified_leads],
            ['Unqualified', kpis.unqualified_leads],
            ['Duplicates', kpis.duplicate_records],
            ['Campaigns', kpis.total_campaigns],
            ['Sources', kpis.total_marketing_sources],
          ].map(([label, val]) => (
            <div key={String(label)} className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-3.5">
              <div className="text-xs text-slate-500">{label}</div>
              <div className="text-xl font-bold mt-1">{val}</div>
            </div>
          ))}
        </div>
      )}

      {kpis && kpis.total_leads === 0 ? (
        <EmptyState
          title="No analytics records in selected range"
          description="Ingest lead datasets or broaden the date filter to view distributions and trends."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <ChartCard title="Leads by Location">
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={dist?.by_location || []}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>

          <ChartCard title="Leads by Industry">
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={dist?.by_industry || []}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#7c3aed" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>

          <ChartCard title="Leads by Marketing Source">
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={dist?.by_source || []}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#059669" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>

          <ChartCard title="Lead Status Distribution">
            <ResponsiveContainer width="100%" height={240}>
              <PieChart>
                <Pie
                  data={dist?.by_status || []}
                  dataKey="count"
                  nameKey="name"
                  outerRadius={85}
                  label
                >
                  {(dist?.by_status || []).map((_, idx) => (
                    <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </ChartCard>

          <ChartCard title="Monthly Lead Acquisition Trends">
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={trends}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Line type="monotone" dataKey="leads" stroke="#2563eb" strokeWidth={2} />
                <Line type="monotone" dataKey="qualified" stroke="#059669" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </ChartCard>

          <ChartCard title="Top Companies by Lead Volume">
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={dist?.by_company || []}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#0891b2" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>

          <ChartCard title="Campaign Performance">
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={dist?.by_campaign || []}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" name="Total Leads" fill="#2563eb" radius={[4, 4, 0, 0]} />
                <Bar dataKey="qualified_count" name="Qualified" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>

          {funnel?.available && (
            <ChartCard title="Lead Conversion Funnel">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={funnel.stages} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis type="number" allowDecimals={false} />
                  <YAxis dataKey="stage" type="category" width={120} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#db2777" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>
          )}
        </div>
      )}
    </div>
  )
}

const ChartCard: React.FC<{ title: string; children: React.ReactNode }> = ({ title, children }) => (
  <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 shadow-sm">
    <h2 className="text-base font-semibold mb-4">{title}</h2>
    {children}
  </div>
)
