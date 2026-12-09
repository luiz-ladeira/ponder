import { useEffect, useState, useCallback, useRef } from 'react'
import {
  ReactFlow,
  Background,
  Controls,
  useNodesState,
  useEdgesState,
  MarkerType,
  type Node,
  type Edge,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { toPng } from 'html-to-image'
import axios from 'axios'

const WOE_COLORS: Record<string, string> = {
  High: '#35611f',
  Moderate: '#7d5200',
  Low: '#8d3621',
  'Not Specified': '#9aa0a6',
}

interface GraphData {
  nodes: { id: string; label: string; type: string }[]
  edges: { source: string; target: string; ker_id: string; woe: string; ratings_stale?: boolean; adjacency: string }[]
}

interface Props {
  evalId: string
  onEdgeClick: (evalId: string) => void
  refreshKey?: number
}

export default function NetworkGraph({ evalId, onEdgeClick, refreshKey }: Props) {
  const [graph, setGraph] = useState<GraphData | null>(null)
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([])
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([])
  const [exporting, setExporting] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)

  const fetchGraph = useCallback(() => {
    axios.get(`/api/evaluation/${evalId}/graph`).then((r) => setGraph(r.data))
  }, [evalId])

  useEffect(() => { fetchGraph() }, [fetchGraph])
  // Re-fetch when parent signals a refresh (e.g. after validation)
  useEffect(() => { if (refreshKey !== undefined && refreshKey > 0) fetchGraph() }, [refreshKey, fetchGraph])

  useEffect(() => {
    if (!graph) return

    const nodeCount = graph.nodes.length
    const spacing = 260
    const offsetX = (nodeCount - 1) * spacing / 2

    const rfNodes: Node[] = graph.nodes.map((n, i) => ({
      id: String(n.id),
      position: { x: i * spacing - offsetX + 300, y: 150 },
      data: { label: n.label || n.id },
      style: {
        background: '#2b3136',
        color: 'white',
        border: '1px solid #3f464c',
        borderRadius: 8,
        padding: '10px 16px',
        fontSize: 13,
        width: 200,
        textAlign: 'center' as const,
        whiteSpace: 'pre-wrap' as const,
      },
    }))

    // Edge thickness keys off the qualitative rating (no numeric score exists).
    const RATING_WIDTH: Record<string, number> = {
      High: 6, Moderate: 4, Low: 2.5, 'Not Specified': 1.5,
    }
    const rfEdges: Edge[] = graph.edges.map((e) => {
      const stale = !!e.ratings_stale
      // Stale verdicts render grey + dashed so a stale rating is never trusted unknowingly.
      const color = stale ? '#9aa0a6' : (WOE_COLORS[e.woe] || '#9aa0a6')
      const strokeWidth = RATING_WIDTH[e.woe] ?? 2
      const dash = stale ? '4 4' : (e.adjacency === 'non-adjacent' ? '6 3' : undefined)
      return {
        id: `${e.source}-${e.target}`,
        source: String(e.source),
        target: String(e.target),
        label: stale ? `${e.woe} ⚠ stale` : e.woe,
        animated: false,
        style: {
          stroke: color,
          strokeWidth,
          strokeDasharray: dash,
          opacity: stale ? 0.7 : 1,
        },
        markerEnd: { type: MarkerType.ArrowClosed, color },
        labelStyle: { fill: stale ? '#3f464c' : '#4b5157', fontSize: 11 },
        labelBgStyle: { fill: '#fcfcfb' },
        data: { evalId },
      }
    })

    setNodes(rfNodes)
    setEdges(rfEdges)
  }, [graph, setNodes, setEdges])

  const handleEdgeClick = useCallback((_: React.MouseEvent, edge: Edge) => {
    const eid = edge.data?.evalId as string | undefined
    if (eid) onEdgeClick(eid)
  }, [onEdgeClick])

  const handleExportPng = useCallback(async () => {
    if (!containerRef.current) return
    setExporting(true)
    try {
      // Find the ReactFlow viewport element
      const rfEl = containerRef.current.querySelector('.react-flow__renderer') as HTMLElement
        || containerRef.current
      const dataUrl = await toPng(rfEl, {
        backgroundColor: 'transparent',
        pixelRatio: 3,
        filter: (node) => {
          // Exclude controls and attribution
          if (node.classList?.contains('react-flow__controls')) return false
          if (node.classList?.contains('react-flow__attribution')) return false
          return true
        },
      })
      const a = document.createElement('a')
      a.href = dataUrl
      a.download = `KER-graph-${evalId.slice(0, 8)}.png`
      a.click()
    } finally {
      setExporting(false)
    }
  }, [evalId])

  return (
    <div ref={containerRef} style={{ width: '100%', height: '100%', minHeight: 400, position: 'relative' }}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onEdgeClick={handleEdgeClick}
        fitView
        fitViewOptions={{ padding: 0.3 }}
        proOptions={{ hideAttribution: true }}
      >
        <Background color="#3f464c" gap={20} />
        <Controls />
      </ReactFlow>

      {/* Legend */}
      <div style={{
        position: 'absolute', bottom: 56, right: 16,
        background: 'white', padding: '8px 12px', borderRadius: 8,
        boxShadow: '0 1px 4px rgba(0,0,0,0.12)', fontSize: 12, zIndex: 10,
      }}>
        {Object.entries(WOE_COLORS).map(([label, color]) => (
          <div key={label} style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4 }}>
            <div style={{ width: 16, height: 3, background: color, borderRadius: 2 }} />
            {label}
          </div>
        ))}
        <div style={{ marginTop: 4, color: '#9aa0a6' }}>Dashed = non-adjacent</div>
      </div>

      {/* Export button */}
      <button
        onClick={handleExportPng}
        disabled={exporting}
        style={{
          position: 'absolute', bottom: 16, right: 16, zIndex: 10,
          padding: '5px 12px', fontSize: 12, borderRadius: 6,
          background: '#1f2328', color: 'white', border: 'none', cursor: 'pointer',
        }}
      >
        {exporting ? '…' : '⬇ PNG'}
      </button>
    </div>
  )
}
