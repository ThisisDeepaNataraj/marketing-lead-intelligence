import React from 'react'

const VARIANT_MAP: Record<string, string> = {
  QUALIFIED: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
  CONVERTED: 'bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border-indigo-500/30',
  COMPLETED: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
  PROCESSED: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
  SYNCED: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
  MERGED: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
  NEW: 'bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-500/30',
  CONTACTED: 'bg-blue-500/15 text-blue-700 dark:text-blue-300 border-blue-500/30',
  RUNNING: 'bg-blue-500/15 text-blue-700 dark:text-blue-300 border-blue-500/30',
  PROCESSING: 'bg-blue-500/15 text-blue-700 dark:text-blue-300 border-blue-500/30',
  QUEUED: 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30',
  PENDING: 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30',
  PARTIAL: 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30',
  UNQUALIFIED: 'bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30',
  DISMISSED: 'bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30',
  DUPLICATE: 'bg-orange-500/15 text-orange-700 dark:text-orange-300 border-orange-500/30',
  FAILED: 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30',
}

export const StatusBadge: React.FC<{ value: string }> = ({ value }) => {
  const normalized = (value || 'UNKNOWN').toUpperCase()
  const classes =
    VARIANT_MAP[normalized] ||
    'bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30'
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border ${classes}`}
    >
      {normalized.replace(/_/g, ' ')}
    </span>
  )
}
