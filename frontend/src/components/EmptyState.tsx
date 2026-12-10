import React from 'react'

interface EmptyStateProps {
  icon?: React.ReactNode
  title: string
  description: string
  action?: React.ReactNode
}

export const EmptyState: React.FC<EmptyStateProps> = ({ icon, title, description, action }) => (
  <div className="rounded-xl border border-dashed border-slate-300 dark:border-navy-700 bg-white/60 dark:bg-navy-900/50 p-10 text-center">
    {icon && (
      <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-brand-50 dark:bg-navy-800 text-brand-600 dark:text-brand-100">
        {icon}
      </div>
    )}
    <h3 className="text-base font-semibold text-slate-900 dark:text-white">{title}</h3>
    <p className="mt-1 text-sm text-slate-600 dark:text-slate-400 max-w-md mx-auto">{description}</p>
    {action && <div className="mt-5">{action}</div>}
  </div>
)
