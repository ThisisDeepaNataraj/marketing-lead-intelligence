import React, { useEffect, useState } from 'react'
import { Check, RefreshCw, X } from 'lucide-react'
import { apiClient } from '@/api/client'
import { StatusBadge } from '@/components/StatusBadge'
import type { DuplicateCandidateItem, ProcessingJobItem, ProcessingLogItem } from '@/types'

export const ProcessingPage: React.FC = () => {
  const [jobs, setJobs] = useState<ProcessingJobItem[]>([])
  const [selectedJob, setSelectedJob] = useState<ProcessingJobItem | null>(null)
  const [logs, setLogs] = useState<ProcessingLogItem[]>([])
  const [duplicates, setDuplicates] = useState<DuplicateCandidateItem[]>([])
  const [loading, setLoading] = useState(true)

  const loadAll = async () => {
    setLoading(true)
    try {
      const [jobsRes, dupRes] = await Promise.all([
        apiClient.get('/processing/jobs/'),
        apiClient.get('/duplicates/?status=PENDING'),
      ])
      const jobList = jobsRes.data.results || jobsRes.data || []
      setJobs(jobList)
      setDuplicates(dupRes.data.results || dupRes.data || [])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadAll()
  }, [])

  const inspectLogs = async (job: ProcessingJobItem) => {
    setSelectedJob(job)
    const res = await apiClient.get<ProcessingLogItem[]>(`/processing/jobs/${job.id}/logs/`)
    setLogs(res.data)
  }

  const retryJob = async (jobId: string) => {
    await apiClient.post(`/processing/jobs/${jobId}/retry/`)
    await loadAll()
  }

  const resolveDuplicate = async (dupId: string, action: 'MERGE' | 'DISMISS') => {
    await apiClient.post(`/duplicates/${dupId}/resolve/`, { action })
    await loadAll()
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Data Processing & Duplicate Review
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Monitor background extraction jobs, inspect logs, and review uncertain duplicate matches.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadAll()}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 dark:border-navy-700 px-3.5 py-2 text-sm hover:bg-slate-100 dark:hover:bg-navy-800"
        >
          <RefreshCw className="h-4 w-4" />
          Refresh
        </button>
      </div>

      {/* Uncertain Duplicates Review Queue */}
      <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5">
        <h2 className="text-base font-semibold mb-3">
          Pending Duplicate Review Queue ({duplicates.length})
        </h2>
        {duplicates.length === 0 ? (
          <p className="text-sm text-slate-500">No uncertain duplicate matches awaiting human review.</p>
        ) : (
          <div className="space-y-3">
            {duplicates.map((d) => (
              <div
                key={d.id}
                className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 rounded-lg border border-amber-300/60 dark:border-amber-700/60 bg-amber-50/50 dark:bg-amber-950/20 p-4"
              >
                <div className="space-y-1 text-sm">
                  <div className="font-semibold">
                    {d.lead_a.full_name} ({d.lead_a.company_name || 'No company'}) vs{' '}
                    {d.lead_b.full_name} ({d.lead_b.company_name || 'No company'})
                  </div>
                  <div className="text-xs text-slate-600 dark:text-slate-400">
                    Reason: {d.match_reason} · Similarity: {(d.similarity_score * 100).toFixed(0)}%
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void resolveDuplicate(d.id, 'MERGE')}
                    className="inline-flex items-center gap-1 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-xs font-medium px-3 py-1.5"
                  >
                    <Check className="h-3.5 w-3.5" /> Confirm Duplicate (Merge)
                  </button>
                  <button
                    type="button"
                    onClick={() => void resolveDuplicate(d.id, 'DISMISS')}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900 text-xs font-medium px-3 py-1.5"
                  >
                    <X className="h-3.5 w-3.5" /> Keep Separate
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5">
          <h2 className="text-base font-semibold mb-4">Processing Jobs</h2>
          {loading ? (
            <p className="text-sm text-slate-500">Loading jobs...</p>
          ) : jobs.length === 0 ? (
            <p className="text-sm text-slate-500">No jobs recorded yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-navy-800">
                  <tr>
                    <th className="py-2 pr-3">File</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Leads</th>
                    <th className="py-2 pr-3">Relations</th>
                    <th className="py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                  {jobs.map((job) => (
                    <tr key={job.id}>
                      <td className="py-2.5 pr-3 font-medium">{job.uploaded_file_name}</td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge value={job.status} />
                      </td>
                      <td className="py-2.5 pr-3">{job.records_extracted}</td>
                      <td className="py-2.5 pr-3">{job.relationships_created}</td>
                      <td className="py-2.5 text-right space-x-2">
                        <button
                          type="button"
                          onClick={() => void inspectLogs(job)}
                          className="text-xs text-brand-600 dark:text-brand-100 hover:underline"
                        >
                          Logs
                        </button>
                        <button
                          type="button"
                          onClick={() => void retryJob(job.id)}
                          className="text-xs text-slate-600 dark:text-slate-300 hover:underline"
                        >
                          Retry
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5">
          <h2 className="text-base font-semibold mb-3">
            Job Execution Logs {selectedJob ? `— ${selectedJob.uploaded_file_name}` : ''}
          </h2>
          {logs.length === 0 ? (
            <p className="text-sm text-slate-500">Select a job&apos;s Logs button to inspect stage trace.</p>
          ) : (
            <div className="space-y-2 max-h-96 overflow-y-auto">
              {logs.map((log) => (
                <div
                  key={log.id}
                  className="rounded-lg border border-slate-200 dark:border-navy-800 p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between font-semibold">
                    <span>{log.stage}</span>
                    <StatusBadge value={log.level} />
                  </div>
                  <p className="mt-1 text-slate-600 dark:text-slate-300">{log.message}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
