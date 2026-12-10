import React, { useCallback, useEffect, useRef, useState } from 'react'
import cytoscape, { Core } from 'cytoscape'
import { Download, Expand, Maximize2, RefreshCw, Search, ZoomIn, ZoomOut } from 'lucide-react'
import { apiClient } from '@/api/client'
import { EmptyState } from '@/components/EmptyState'
import type { GraphEdge, GraphNode, GraphPayload } from '@/types'

const ENTITY_COLORS: Record<string, string> = {
  PERSON: '#2563eb',
  ORGANIZATION: '#7c3aed',
  LOCATION: '#059669',
  PRODUCT: '#d97706',
  INDUSTRY: '#0891b2',
  CAMPAIGN: '#db2777',
  MARKETING_SOURCE: '#ea580c',
}

const ALL_ENTITY_TYPES = Object.keys(ENTITY_COLORS)

export const KnowledgeGraphPage: React.FC = () => {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const cyRef = useRef<Core | null>(null)

  const [graphData, setGraphData] = useState<GraphPayload | null>(null)
  const [selectedTypes, setSelectedTypes] = useState<string[]>([])
  const [search, setSearch] = useState('')
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null)
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null)
  const [explainText, setExplainText] = useState('')
  const [loading, setLoading] = useState(true)

  const fetchGraph = useCallback(async () => {
    setLoading(true)
    try {
      const params: Record<string, string> = {}
      if (selectedTypes.length > 0) params.entity_types = selectedTypes.join(',')
      if (search.trim()) params.search = search.trim()
      const res = await apiClient.get<GraphPayload>('/graph/', { params })
      setGraphData(res.data)
    } finally {
      setLoading(false)
    }
  }, [selectedTypes, search])

  useEffect(() => {
    void fetchGraph()
  }, [fetchGraph])

  useEffect(() => {
    if (!containerRef.current || !graphData || graphData.nodes.length === 0) {
      cyRef.current?.destroy()
      cyRef.current = null
      return
    }

    const elements = [
      ...graphData.nodes.map((n) => ({
        data: {
          id: n.id,
          label: n.label,
          entity_type: n.entity_type,
          color: ENTITY_COLORS[n.entity_type] || '#475569',
          raw: n,
        },
      })),
      ...graphData.edges.map((e) => ({
        data: {
          id: e.id,
          source: e.source,
          target: e.target,
          label: e.label,
          raw: e,
        },
      })),
    ]

    const cy = cytoscape({
      container: containerRef.current,
      elements,
      style: [
        {
          selector: 'node',
          style: {
            'background-color': 'data(color)',
            label: 'data(label)',
            color: '#f8fafc',
            'font-size': '11px',
            'text-valign': 'bottom',
            'text-margin-y': 5,
            'text-outline-color': '#0b132b',
            'text-outline-width': 2,
            width: 34,
            height: 34,
          },
        },
        {
          selector: 'edge',
          style: {
            width: 2,
            'line-color': '#64748b',
            'target-arrow-color': '#64748b',
            'target-arrow-shape': 'triangle',
            'curve-style': 'bezier',
            label: 'data(label)',
            'font-size': '9px',
            color: '#94a3b8',
            'text-rotation': 'autorotate',
          },
        },
        {
          selector: '.faded',
          style: { opacity: 0.2 },
        },
        {
          selector: '.highlighted',
          style: { 'border-width': 3, 'border-color': '#facc15' },
        },
      ],
      layout: { name: 'cose', animate: false, nodeRepulsion: () => 8000 },
    })

    cy.on('tap', 'node', async (evt) => {
      const nodeData = evt.target.data('raw') as GraphNode
      setSelectedNode(nodeData)
      setSelectedEdge(null)
      cy.elements().addClass('faded').removeClass('highlighted')
      const hood = evt.target.closedNeighborhood()
      hood.removeClass('faded').addClass('highlighted')

      try {
        const exp = await apiClient.post('/graph/explain/', { node_id: nodeData.id })
        setExplainText(exp.data.summary || '')
      } catch {
        setExplainText('')
      }
    })

    cy.on('tap', 'edge', (evt) => {
      const edgeData = evt.target.data('raw') as GraphEdge
      setSelectedEdge(edgeData)
      setSelectedNode(null)
    })

    cy.on('tap', (evt) => {
      if (evt.target === cy) {
        cy.elements().removeClass('faded highlighted')
      }
    })

    cyRef.current = cy
    return () => {
      cy.destroy()
      cyRef.current = null
    }
  }, [graphData])

  const expandSelectedNode = async () => {
    if (!selectedNode) return
    const res = await apiClient.get<GraphPayload>(`/graph/nodes/${selectedNode.id}/expand/`)
    setGraphData((prev) => {
      if (!prev) return res.data
      const nodeMap = new Map(prev.nodes.map((n) => [n.id, n]))
      res.data.nodes.forEach((n) => nodeMap.set(n.id, n))
      const edgeMap = new Map(prev.edges.map((e) => [e.id, e]))
      res.data.edges.forEach((e) => edgeMap.set(e.id, e))
      return {
        nodes: Array.from(nodeMap.values()),
        edges: Array.from(edgeMap.values()),
        stats: res.data.stats,
      }
    })
  }

  const exportGraphPng = () => {
    if (!cyRef.current) return
    const pngDataUrl = cyRef.current.png({ full: true, scale: 2, bg: '#0B132B' })
    const a = document.createElement('a')
    a.href = pngDataUrl
    a.download = 'knowledge_graph.png'
    a.click()
  }

  const toggleType = (t: string) => {
    setSelectedTypes((prev) => (prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]))
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Knowledge Graph</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Interactive entity relationship explorer ({graphData?.stats.node_count || 0} nodes ·{' '}
            {graphData?.stats.edge_count || 0} edges · source: {graphData?.stats.backend || '—'})
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => cyRef.current?.zoom(cyRef.current.zoom() * 1.2)}
            aria-label="Zoom in"
            className="p-2 rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900"
          >
            <ZoomIn className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => cyRef.current?.zoom(cyRef.current.zoom() * 0.8)}
            aria-label="Zoom out"
            className="p-2 rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900"
          >
            <ZoomOut className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => cyRef.current?.fit()}
            aria-label="Fit graph"
            className="p-2 rounded-lg border border-slate-300 dark:border-navy-700 bg-white dark:bg-navy-900"
          >
            <Maximize2 className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={exportGraphPng}
            disabled={!graphData || graphData.nodes.length === 0}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white text-xs font-medium px-3.5 py-2"
          >
            <Download className="h-4 w-4" /> Export PNG
          </button>
        </div>
      </div>

      {/* Filter & Search Toolbar */}
      <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-4 space-y-3">
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search entities (person, company, product, location)..."
              className="w-full rounded-lg border border-slate-300 dark:border-navy-700 bg-slate-50 dark:bg-navy-850 pl-9 pr-3 py-2 text-sm"
            />
          </div>
          <button
            type="button"
            onClick={() => void fetchGraph()}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-300 dark:border-navy-700 px-3.5 py-2 text-sm"
          >
            <RefreshCw className="h-4 w-4" /> Reload
          </button>
        </div>
        <div className="flex flex-wrap gap-2">
          {ALL_ENTITY_TYPES.map((t) => {
            const active = selectedTypes.includes(t)
            return (
              <button
                key={t}
                type="button"
                onClick={() => toggleType(t)}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border transition ${
                  active
                    ? 'bg-navy-900 text-white border-brand-500'
                    : 'border-slate-300 dark:border-navy-700 text-slate-700 dark:text-slate-300'
                }`}
              >
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: ENTITY_COLORS[t] }}
                />
                {t.replace('_', ' ')}
              </button>
            )
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <div className="lg:col-span-3 rounded-xl border border-slate-200 dark:border-navy-700 bg-navy-900 overflow-hidden relative min-h-[520px]">
          {loading ? (
            <div className="absolute inset-0 flex items-center justify-center text-slate-300 text-sm">
              Building knowledge graph...
            </div>
          ) : !graphData || graphData.nodes.length === 0 ? (
            <div className="p-8">
              <EmptyState
                title="No graph entities yet"
                description="Ingest lead documents to automatically extract nodes and relationships."
              />
            </div>
          ) : (
            <div ref={containerRef} className="w-full h-[520px]" />
          )}
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900 p-5 space-y-4">
          <h2 className="text-base font-semibold">Inspector</h2>
          {selectedNode ? (
            <div className="space-y-3 text-sm">
              <div className="inline-block px-2 py-0.5 rounded text-xs font-semibold text-white" style={{ backgroundColor: ENTITY_COLORS[selectedNode.entity_type] || '#475569' }}>
                {selectedNode.entity_type}
              </div>
              <div className="text-lg font-bold">{selectedNode.label}</div>
              {explainText && <p className="text-xs text-slate-600 dark:text-slate-300">{explainText}</p>}
              {selectedNode.source_files && selectedNode.source_files.length > 0 && (
                <div className="text-xs">
                  <strong>Sources:</strong> {selectedNode.source_files.join(', ')}
                </div>
              )}
              {typeof selectedNode.properties?.source_snippet === 'string' &&
                selectedNode.properties.source_snippet && (
                  <blockquote className="rounded bg-slate-100 dark:bg-navy-850 p-2.5 text-xs italic">
                    {selectedNode.properties.source_snippet}
                  </blockquote>
                )}
              <button
                type="button"
                onClick={() => void expandSelectedNode()}
                className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-xs font-medium py-2"
              >
                <Expand className="h-3.5 w-3.5" /> Expand Connected Nodes
              </button>
            </div>
          ) : selectedEdge ? (
            <div className="space-y-3 text-sm">
              <div className="text-xs font-semibold uppercase text-brand-600 dark:text-brand-100">
                Relationship
              </div>
              <div className="text-base font-bold">{selectedEdge.label}</div>
              <div className="text-xs text-slate-500">
                Confidence: {Math.round(selectedEdge.confidence * 100)}% · Method: {selectedEdge.extraction_method}
              </div>
              <blockquote className="rounded bg-slate-100 dark:bg-navy-850 p-2.5 text-xs italic">
                {selectedEdge.snippet || 'No source snippet stored.'}
              </blockquote>
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              Click any node or edge in the canvas to inspect its properties, highlight neighbors, and view source evidence.
            </p>
          )}
        </div>
      </div>
    </div>
  )
}
