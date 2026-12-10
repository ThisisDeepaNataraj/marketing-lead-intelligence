import React, { useEffect, useState } from 'react'
import { FileText, Trash2, UploadCloud } from 'lucide-react'
import { apiClient } from '@/api/client'
import { EmptyState } from '@/components/EmptyState'
import { StatusBadge } from '@/components/StatusBadge'
import type { UploadedFileItem } from '@/types'

export const UploadDataPage: React.FC = () => {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([])
  const [pastedText, setPastedText] = useState('')
  const [pastedTitle, setPastedTitle] = useState('marketing_notes.txt')
  const [autoProcess, setAutoProcess] = useState(true)
  const [dragActive, setDragActive] = useState(false)
  const [uploads, setUploads] = useState<UploadedFileItem[]>([])
  const [previewItem, setPreviewItem] = useState<UploadedFileItem | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  const loadUploads = async () => {
    try {
      const res = await apiClient.get('/uploads/')
      setUploads(res.data.results || res.data || [])
    } catch {
      // handled gracefully
    }
  }

  useEffect(() => {
    void loadUploads()
  }, [])

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragActive(false)
    if (e.dataTransfer.files?.length) {
      setSelectedFiles((prev) => [...prev, ...Array.from(e.dataTransfer.files)])
    }
  }

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (selectedFiles.length === 0 && !pastedText.trim()) {
      setFeedback({ type: 'error', text: 'Select at least one file or enter pasted marketing text.' })
      return
    }
    setSubmitting(true)
    setFeedback(null)
    try {
      const formData = new FormData()
      selectedFiles.forEach((file) => formData.append('files', file))
      if (pastedText.trim()) {
        formData.append('pasted_text', pastedText.trim())
        formData.append('title', pastedTitle.trim() || 'pasted_notes.txt')
      }
      formData.append('auto_process', autoProcess ? 'true' : 'false')

      const res = await apiClient.post<UploadedFileItem[]>('/uploads/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setSelectedFiles([])
      setPastedText('')
      setFeedback({
        type: 'success',
        text: `Ingested ${res.data.length} source(s)${autoProcess ? ' and ran extraction pipeline.' : '.'}`,
      })
      await loadUploads()
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string; detail?: string } } })?.response?.data?.message ||
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Upload failed. Verify file format and size.'
      setFeedback({ type: 'error', text: msg })
    } finally {
      setSubmitting(false)
    }
  }

  const handleDelete = async (id: string) => {
    await apiClient.delete(`/uploads/${id}/`)
    if (previewItem?.id === id) setPreviewItem(null)
    await loadUploads()
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Upload & Ingest Data</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Supported formats: CSV, XLSX, XLS, PDF (including OCR fallback), DOCX, TXT, or pasted text.
        </p>
      </div>

      {feedback && (
        <div
          role="status"
          className={`rounded-lg border px-4 py-3 text-sm ${
            feedback.type === 'success'
              ? 'border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-200'
              : 'border-rose-300 bg-rose-50 text-rose-800 dark:border-rose-700 dark:bg-rose-950/40 dark:text-rose-200'
          }`}
        >
          {feedback.text}
        </div>
      )}

      <form onSubmit={handleUploadSubmit} className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 space-y-4">
          <h2 className="text-base font-semibold">Multi-File Drag & Drop</h2>
          <div
            onDragOver={(e) => {
              e.preventDefault()
              setDragActive(true)
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            className={`rounded-xl border-2 border-dashed p-8 text-center transition ${
              dragActive
                ? 'border-brand-500 bg-brand-50/50 dark:bg-navy-800'
                : 'border-slate-300 dark:border-navy-700'
            }`}
          >
            <UploadCloud className="h-9 w-9 mx-auto text-brand-600 dark:text-brand-100 mb-2" />
            <p className="text-sm font-medium">Drag and drop files here, or browse</p>
            <p className="text-xs text-slate-500 mt-1">CSV, XLSX, XLS, PDF, DOCX, TXT (max 25 MB each)</p>
            <label className="mt-4 inline-block cursor-pointer rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-xs font-medium px-4 py-2">
              Choose Files
              <input
                type="file"
                multiple
                accept=".csv,.xlsx,.xls,.pdf,.docx,.txt"
                className="sr-only"
                onChange={(e) => {
                  if (e.target.files) {
                    setSelectedFiles((prev) => [...prev, ...Array.from(e.target.files!)])
                  }
                }}
              />
            </label>
          </div>

          {selectedFiles.length > 0 && (
            <ul className="space-y-1.5 text-xs">
              {selectedFiles.map((f, idx) => (
                <li
                  key={`${f.name}-${idx}`}
                  className="flex items-center justify-between rounded-lg bg-slate-100 dark:bg-navy-850 px-3 py-2"
                >
                  <span className="truncate font-medium">{f.name}</span>
                  <button
                    type="button"
                    onClick={() => setSelectedFiles((prev) => prev.filter((_, i) => i !== idx))}
                    className="text-rose-600 hover:underline ml-3"
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 space-y-4">
          <h2 className="text-base font-semibold">Paste Unstructured Marketing Notes</h2>
          <div>
            <label htmlFor="pasted-title" className="block text-xs font-medium mb-1">
              Source Label
            </label>
            <input
              id="pasted-title"
              type="text"
              value={pastedTitle}
              onChange={(e) => setPastedTitle(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-850 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="pasted-text" className="block text-xs font-medium mb-1">
              Raw Lead Text
            </label>
            <textarea
              id="pasted-text"
              rows={6}
              value={pastedText}
              onChange={(e) => setPastedText(e.target.value)}
              placeholder="Example: John works at ABC Technologies in Chennai. He is interested in CRM software and discovered our company through LinkedIn."
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-850 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex items-center justify-between pt-2">
            <label className="inline-flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={autoProcess}
                onChange={(e) => setAutoProcess(e.target.checked)}
                className="rounded border-slate-300"
              />
              Run AI extraction & graph sync immediately
            </label>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-brand-600 hover:bg-brand-700 disabled:opacity-60 text-white text-sm font-medium px-5 py-2.5"
            >
              {submitting ? 'Ingesting...' : 'Upload & Process'}
            </button>
          </div>
        </div>
      </form>

      {/* Upload History + Preview */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5">
          <h2 className="text-base font-semibold mb-4">Upload History</h2>
          {uploads.length === 0 ? (
            <EmptyState
              icon={<FileText className="h-5 w-5" />}
              title="No uploads yet"
              description="Uploaded files and pasted notes appear here with preserved source metadata."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-navy-800">
                  <tr>
                    <th className="py-2 pr-3">Source</th>
                    <th className="py-2 pr-3">Type</th>
                    <th className="py-2 pr-3">Size</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                  {uploads.map((u) => (
                    <tr key={u.id}>
                      <td className="py-2.5 pr-3 font-medium">
                        <button
                          type="button"
                          onClick={() => setPreviewItem(u)}
                          className="text-brand-600 dark:text-brand-100 hover:underline text-left"
                        >
                          {u.original_filename}
                        </button>
                      </td>
                      <td className="py-2.5 pr-3 text-xs">{u.file_type}</td>
                      <td className="py-2.5 pr-3 text-xs">{(u.file_size_bytes / 1024).toFixed(1)} KB</td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge value={u.status} />
                      </td>
                      <td className="py-2.5 text-right">
                        <button
                          type="button"
                          onClick={() => void handleDelete(u.id)}
                          aria-label={`Delete ${u.original_filename}`}
                          className="text-rose-600 hover:text-rose-700 p-1"
                        >
                          <Trash2 className="h-4 w-4" />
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
          <h2 className="text-base font-semibold mb-3">Source Preview</h2>
          {previewItem ? (
            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-500">{previewItem.original_filename}</div>
              <pre className="whitespace-pre-wrap text-xs bg-slate-100 dark:bg-navy-850 rounded-lg p-3 max-h-80 overflow-y-auto">
                {previewItem.raw_text_preview || 'No text preview available.'}
              </pre>
            </div>
          ) : (
            <p className="text-sm text-slate-500">Click an uploaded file name to preview extracted text.</p>
          )}
        </div>
      </div>
    </div>
  )
}
