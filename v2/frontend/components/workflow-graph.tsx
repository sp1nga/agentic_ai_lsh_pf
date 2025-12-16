"use client"

import { useEffect, memo } from 'react'
import ReactFlow, {
    Node,
    Edge,
    Background,
    useNodesState,
    useEdgesState,
    MarkerType,
    Handle,
    Position,
    NodeProps,
} from 'reactflow'
import 'reactflow/dist/style.css'

// 커스텀 노드 컴포넌트 - 상하좌우 핸들
const CustomNode = memo(({ data }: NodeProps) => {
    return (
        <div className="px-3 py-2 rounded-md text-xs font-medium" style={data.style}>
            {/* 핸들들 - 투명하게 */}
            <Handle type="target" position={Position.Left} id="left" style={{ opacity: 0, width: 8, height: 8 }} />
            <Handle type="target" position={Position.Top} id="top" style={{ opacity: 0, width: 8, height: 8 }} />
            <Handle type="target" position={Position.Bottom} id="bottom" style={{ opacity: 0, width: 8, height: 8 }} />
            <Handle type="source" position={Position.Right} id="right" style={{ opacity: 0, width: 8, height: 8 }} />
            <Handle type="source" position={Position.Top} id="source-top" style={{ opacity: 0, width: 8, height: 8 }} />
            <Handle type="source" position={Position.Bottom} id="source-bottom" style={{ opacity: 0, width: 8, height: 8 }} />
            {data.label}
        </div>
    )
})
CustomNode.displayName = 'CustomNode'

const nodeTypes = { custom: CustomNode }

// 노드 스타일 정의
const getNodeStyle = (status: string) => {
    switch (status) {
        case 'running':
            return {
                background: 'linear-gradient(135deg, #f59e0b 0%, #d97706 100%)',
                color: 'white',
                border: '3px solid #fbbf24',
            }
        case 'done':
            return {
                background: 'linear-gradient(135deg, #22c55e 0%, #16a34a 100%)',
                color: 'white',
                border: '2px solid #22c55e',
            }
        case 'error':
            return {
                background: 'linear-gradient(135deg, #ef4444 0%, #dc2626 100%)',
                color: 'white',
                border: '2px solid #ef4444',
            }
        default:
            return {
                background: '#1f2937',
                color: '#6b7280',
                border: '2px solid #374151',
            }
    }
}

// 상태에 따른 className 반환
const getNodeClassName = (status: string) => {
    if (status === 'running') return 'workflow-node-running'
    if (status === 'done') return 'workflow-node-done'
    return 'workflow-node-pending'
}

// 초기 노드 정의 (전체 워크플로우)
const createInitialNodes = (): Node[] => [
    {
        id: 'load_history',
        type: 'custom',
        position: { x: 0, y: 150 },
        data: { label: '📨 Message Load', status: 'pending', style: getNodeStyle('pending') },
    },
    {
        id: 'router',
        type: 'custom',
        position: { x: 180, y: 150 },
        data: { label: '🔀 Router', status: 'pending', style: getNodeStyle('pending') },
    },
    // Vector Search Path
    {
        id: 'rewrite_query',
        type: 'custom',
        position: { x: 360, y: 50 },
        data: { label: '✏️ Rewrite', status: 'pending', style: getNodeStyle('pending') },
    },
    {
        id: 'embed_query',
        type: 'custom',
        position: { x: 540, y: 50 },
        data: { label: '🔢 Embed', status: 'pending', style: getNodeStyle('pending') },
    },
    {
        id: 'vector_search',
        type: 'custom',
        position: { x: 720, y: 50 },
        data: { label: '🔍 Vector Search', status: 'pending', style: getNodeStyle('pending') },
    },
    // SQL Path
    {
        id: 'load_schema',
        type: 'custom',
        position: { x: 360, y: 150 },
        data: { label: '📋 Schema', status: 'pending', style: getNodeStyle('pending') },
    },
    {
        id: 'nl2sql',
        type: 'custom',
        position: { x: 540, y: 150 },
        data: { label: '🗄️ NL2SQL', status: 'pending', style: getNodeStyle('pending') },
    },
    {
        id: 'execute_sql',
        type: 'custom',
        position: { x: 720, y: 150 },
        data: { label: '⚡ Execute', status: 'pending', style: getNodeStyle('pending') },
    },
    // Filesearch Path
    {
        id: 'filesearch',
        type: 'custom',
        position: { x: 540, y: 250 },
        data: { label: '📁 Filesearch', status: 'pending', style: getNodeStyle('pending') },
    },
    // NoSearch Path
    {
        id: 'nosearch',
        type: 'custom',
        position: { x: 360, y: 300 },
        data: { label: '💬 NoSearch', status: 'pending', style: getNodeStyle('pending') },
    },
    // Common End Nodes
    {
        id: 'rag_answer',
        type: 'custom',
        position: { x: 900, y: 150 },
        data: { label: '🤖 RAG Answer', status: 'pending', style: getNodeStyle('pending') },
    },
    {
        id: 'save_history',
        type: 'custom',
        position: { x: 1080, y: 150 },
        data: { label: '💾 Save', status: 'pending', style: getNodeStyle('pending') },
    },
]

// 초기 엣지 정의 - step 타입으로 꺾은선
const edgeLabelStyle = {
    fill: '#ffffff',
    fontSize: 9,
    fontWeight: 600
}
const edgeLabelBgStyle = {
    fill: '#374151',
    fillOpacity: 1
}

const createInitialEdges = (): Edge[] => [
    { id: 'e1', source: 'load_history', sourceHandle: 'right', target: 'router', targetHandle: 'left', type: 'step', markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#6b7280' } },
    // Vector path - Router 위쪽에서 출발
    {
        id: 'e2a', source: 'router', sourceHandle: 'source-top', target: 'rewrite_query', targetHandle: 'left', type: 'step',
        markerEnd: { type: MarkerType.ArrowClosed },
        label: 'SEARCH',
        labelStyle: edgeLabelStyle,
        labelBgStyle: edgeLabelBgStyle,
        labelBgPadding: [4, 4] as [number, number],
        labelBgBorderRadius: 4,
        style: { stroke: '#6b7280' }
    },
    { id: 'e3a', source: 'rewrite_query', sourceHandle: 'right', target: 'embed_query', targetHandle: 'left', type: 'step', markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#6b7280' } },
    { id: 'e4a', source: 'embed_query', sourceHandle: 'right', target: 'vector_search', targetHandle: 'left', type: 'step', markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#6b7280' } },
    { id: 'e5a', source: 'vector_search', sourceHandle: 'right', target: 'rag_answer', targetHandle: 'left', type: 'step', markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#6b7280' } },
    // SQL path
    {
        id: 'e2b', source: 'router', sourceHandle: 'right', target: 'load_schema', targetHandle: 'left', type: 'step',
        markerEnd: { type: MarkerType.ArrowClosed },
        label: 'SQL',
        labelStyle: edgeLabelStyle,
        labelBgStyle: edgeLabelBgStyle,
        labelBgPadding: [4, 4] as [number, number],
        labelBgBorderRadius: 4,
        style: { stroke: '#6b7280' }
    },
    { id: 'e3b', source: 'load_schema', sourceHandle: 'right', target: 'nl2sql', targetHandle: 'left', type: 'step', markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#6b7280' } },
    { id: 'e4b', source: 'nl2sql', sourceHandle: 'right', target: 'execute_sql', targetHandle: 'left', type: 'step', markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#6b7280' } },
    { id: 'e5b', source: 'execute_sql', sourceHandle: 'right', target: 'rag_answer', targetHandle: 'left', type: 'step', markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#6b7280' } },
    // Filesearch path - Router 하단에서 출발
    {
        id: 'e2c', source: 'router', sourceHandle: 'source-bottom', target: 'filesearch', targetHandle: 'left', type: 'step',
        markerEnd: { type: MarkerType.ArrowClosed },
        label: 'FILE',
        labelStyle: edgeLabelStyle,
        labelBgStyle: edgeLabelBgStyle,
        labelBgPadding: [4, 4] as [number, number],
        labelBgBorderRadius: 4,
        style: { stroke: '#6b7280' }
    },
    { id: 'e3c', source: 'filesearch', sourceHandle: 'right', target: 'rag_answer', targetHandle: 'left', type: 'step', markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#6b7280' } },
    // NoSearch path - nosearch 우측 출발 → rag_answer 하단 진입
    {
        id: 'e2d', source: 'router', sourceHandle: 'source-bottom', target: 'nosearch', targetHandle: 'left', type: 'step',
        markerEnd: { type: MarkerType.ArrowClosed },
        label: 'CHAT',
        labelStyle: edgeLabelStyle,
        labelBgStyle: edgeLabelBgStyle,
        labelBgPadding: [4, 4] as [number, number],
        labelBgBorderRadius: 4,
        style: { stroke: '#6b7280' }
    },
    { id: 'e3d', source: 'nosearch', sourceHandle: 'right', target: 'rag_answer', targetHandle: 'bottom', type: 'step', markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#6b7280' } },
    // Common
    { id: 'e6', source: 'rag_answer', sourceHandle: 'right', target: 'save_history', targetHandle: 'left', type: 'step', markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#6b7280' } },
]

interface WorkflowGraphProps {
    workflowEvents: { step: string; status: string; detail?: string }[]
    isVisible: boolean
    onClose: () => void
}

export default function WorkflowGraph({ workflowEvents, isVisible, onClose }: WorkflowGraphProps) {
    const [nodes, setNodes, onNodesChange] = useNodesState(createInitialNodes())
    const [edges, setEdges, onEdgesChange] = useEdgesState(createInitialEdges())

    // 워크플로우 이벤트가 변경될 때 노드 상태 업데이트
    useEffect(() => {
        if (workflowEvents.length === 0) {
            // 리셋
            setNodes(createInitialNodes())
            setEdges(createInitialEdges())
            return
        }

        // 노드 ID별 상태 맵 생성
        const nodeStatusMap: Record<string, string> = {}
        const stepToNodeMap: Record<string, string[]> = {
            'load_history': ['load_history'],
            'router': ['router'],
            'rewrite_query': ['rewrite_query'],
            'embed_query': ['embed_query'],
            'sif_vector_search': ['vector_search'],
            'hybrid_vector_search': ['vector_search'],
            'site_vector_search': ['vector_search'],
            'load_schema': ['load_schema'],
            'nl2sql': ['nl2sql'],
            'execute_sql': ['execute_sql'],
            'filesearch': ['filesearch'],
            'nosearch': ['nosearch'],
            'skip_search': ['nosearch'],
            'rag_answer': ['rag_answer'],
            'generate_answer': ['rag_answer', 'nosearch'],
            'summarize_sql': ['rag_answer'],
            'save_history': ['save_history'],
            'update_title': ['save_history'],
        }

        // 이벤트에서 노드 상태 맵 구축
        workflowEvents.forEach((e) => {
            const mappedNodes = stepToNodeMap[e.step] || []
            mappedNodes.forEach((nodeId) => {
                nodeStatusMap[nodeId] = e.status
            })
        })

        // 노드 업데이트
        setNodes((nds) =>
            nds.map((node) => {
                const status = nodeStatusMap[node.id]
                if (status) {
                    return {
                        ...node,
                        className: getNodeClassName(status),
                        data: { ...node.data, status, style: getNodeStyle(status) },
                    }
                }
                return node
            })
        )

        // 엣지 업데이트 - source와 target 모두 done이면 빨간색
        setEdges((eds) =>
            eds.map((edge) => {
                const sourceStatus = nodeStatusMap[edge.source]
                const targetStatus = nodeStatusMap[edge.target]

                if (sourceStatus === 'done' && (targetStatus === 'done' || targetStatus === 'running')) {
                    return {
                        ...edge,
                        style: { ...edge.style, stroke: '#ef4444', strokeWidth: 2 },
                        animated: targetStatus === 'running',
                    }
                }
                return edge
            })
        )
    }, [workflowEvents, setNodes, setEdges])

    if (!isVisible) return null

    return (
        <div className="w-full h-[280px] bg-gray-900 border-b border-gray-700 flex flex-col shrink-0">
            {/* Header */}
            <div className="flex items-center justify-between px-3 py-1 border-b border-gray-700 bg-gray-800 shrink-0">
                <h2 className="text-white text-xs font-semibold flex items-center gap-2">
                    📊 워크플로우
                </h2>
                <div className="flex items-center gap-3">
                    <div className="flex items-center gap-2 text-xs">
                        <span className="flex items-center gap-1">
                            <span className="w-2 h-2 rounded-full bg-gray-500"></span>
                            <span className="text-gray-400">대기</span>
                        </span>
                        <span className="flex items-center gap-1">
                            <span className="w-2 h-2 rounded-full bg-yellow-500 animate-pulse"></span>
                            <span className="text-gray-400">실행</span>
                        </span>
                        <span className="flex items-center gap-1">
                            <span className="w-2 h-2 rounded-full bg-green-500"></span>
                            <span className="text-gray-400">완료</span>
                        </span>
                    </div>
                    <button
                        onClick={onClose}
                        className="text-gray-400 hover:text-white transition-colors text-sm px-1"
                    >
                        ✕
                    </button>
                </div>
            </div>

            {/* Graph - 가로로 펼쳐지도록 */}
            <div className="flex-1 overflow-hidden">
                <ReactFlow
                    nodes={nodes}
                    edges={edges}
                    nodeTypes={nodeTypes}
                    onNodesChange={onNodesChange}
                    onEdgesChange={onEdgesChange}
                    fitView
                    fitViewOptions={{ minZoom: 0.5, maxZoom: 1, padding: 0.1 }}
                    proOptions={{ hideAttribution: true }}
                    nodesDraggable={false}
                    nodesConnectable={false}
                    elementsSelectable={false}
                    panOnDrag={true}
                    zoomOnScroll={true}
                    minZoom={0.2}
                    maxZoom={1}
                >
                    <Background color="#1f2937" gap={20} />
                </ReactFlow>
            </div>

            <style jsx global>{`
                @keyframes glow-pulse {
                    0% { 
                        box-shadow: 0 0 5px #f59e0b, 0 0 10px #f59e0b;
                        transform: scale(1);
                    }
                    50% { 
                        box-shadow: 0 0 20px #f59e0b, 0 0 40px #f59e0b, 0 0 60px #f59e0b;
                        transform: scale(1.05);
                    }
                    100% { 
                        box-shadow: 0 0 5px #f59e0b, 0 0 10px #f59e0b;
                        transform: scale(1);
                    }
                }
                .react-flow__node {
                    border-radius: 6px;
                    padding: 6px 10px;
                    font-size: 10px;
                    font-weight: 500;
                    transition: all 0.3s ease;
                }
                .react-flow__node.workflow-node-running {
                    animation: glow-pulse 0.8s ease-in-out infinite !important;
                }
                .react-flow__node.workflow-node-done {
                    box-shadow: 0 0 8px rgba(34, 197, 94, 0.5);
                }
            `}</style>
        </div>
    )
}
