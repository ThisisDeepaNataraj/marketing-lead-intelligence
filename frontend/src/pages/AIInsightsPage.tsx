import React, { useEffect, useState } from 'react'
import { RefreshCw, Sparkles } from 'lucide-react'
import { apiClient } from '@/api/client'

interface InsightItem {
  category: string
  title: string
  observed_evidence: string
  observed_metrics: Record<string, unknown>
  ai_interpretation: string
  recommended_action: string
  confidence_note: string
}

export const AIInsightsPage: React.FC = () => {
  const [insights, setInsights] = useState<InsightItem[]>([])
  const [meta, setMeta] = useState<{ generated_at: string; provider: string } | null>(null)
  const [loading, setLoading] = useState(true)

  const generate = async () => {
    setLoading(true)
    try {
      const res = await apiClient.post('/insights/generate/', {})
      setInsights(res.data.insights || [])
      setMeta({ generated_at: res.data.generated_at, provider: res.data.provider })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void generate()
  }, [])

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">AI Marketing Insights</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Observed database evidence separated clearly from AI interpretations.
            {meta ? ` Provider: ${meta.provider}` : ''}
          </p>
        </div>
        <button
          type="button"
          onClick={() => void generate()}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium px-4 py-2"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Regenerate Insights
        </button>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-44 rounded-xl bg-slate-200 dark:bg-navy-800 animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {insights.map((item, idx) => (
            <article
              key={idx}
              className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 space-y-3 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1 text-xs font-semibold uppercase tracking-wider text-brand-600 dark:text-brand-100">
                  <Sparkles className="h-3.5 w-3.5" /> {item.category}
                </span>
              </div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">{item.title}</h2>
              <div className="rounded-lg bg-slate-50 dark:bg-navy-850 p-3 text-xs space-y-1">
                <div className="font-semibold text-emerald-700 dark:text-emerald-300">
                  Observed Database Evidence
                </div>
                <p className="text-slate-700 dark:text-slate-200">{item.observed_evidence}</p>
              </div>
              <div className="text-xs space-y-1">
                <div className="font-semibold text-slate-700 dark:text-slate-300">AI Interpretation</div>
                <p className="text-slate-600 dark:text-slate-400">{item.ai_interpretation}</p>
              </div>
              <div className="text-xs pt-2 border-t border-slate-200 dark:border-navy-800">
                <strong>Recommended Action:</strong> {item.recommended_action}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
