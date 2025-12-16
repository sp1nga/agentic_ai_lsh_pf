"use client"

import { useState, useEffect, useRef } from "react"
import axios from "axios"
import { Send, Bot, User, Loader2, BarChart3, AlertTriangle, FileText, Settings, Database, Activity, LogIn, Trash2, Terminal, Sliders, X, Save, Layers, Paperclip, Upload, ChevronDown, ChevronRight, GitBranch } from "lucide-react"
import ReactMarkdown from "react-markdown"
import remarkGfm from "remark-gfm"
import rehypeRaw from "rehype-raw"
import { cn } from "@/lib/utils"
import dynamic from "next/dynamic"

// Dynamically import WorkflowGraph (no SSR)
const WorkflowGraph = dynamic(() => import('./workflow-graph'), { ssr: false })

// Types
interface WorkflowStep {
    step: number
    name: string
    status: string
    detail?: string
}

interface Message {
    role: "user" | "assistant" | "system"
    content: string
    workflow_steps?: WorkflowStep[]
}

interface SearchResult {
    issue_text?: string
    site_name?: string
    accident_detail?: string
    content?: string
    [key: string]: any
}

interface ChatResponse {
    answer: string
    action: string
    search_results?: SearchResult[]
    sql_query?: string
    workflow_steps?: WorkflowStep[]
}

interface LoginResponse {
    status: string
    user?: {
        uid: string
        email: string
    }
}

interface Prompt {
    prompt_id: string
    name: string
    display_name: string
    description: string
    category: string
    template: string
    variables: string[]
    output_format: string
    version: number
    is_active: boolean
}

interface Schema {
    schema_id: string
    name: string
    display_name: string
    description: string
    category: string
    fields: Record<string, {
        korean_main: string
        data_type: string
        examples: (string | number)[]
        korean_synonyms: string[]
    }>
    version: number
    is_active: boolean
}

// MessageItem Component - 메시지별 워크플로우 상태 관리
function MessageItem({ msg, idx }: { msg: Message; idx: number }) {
    const [workflowOpen, setWorkflowOpen] = useState(false)

    return (
        <div
            key={idx}
            className={cn(
                "flex w-full",
                msg.role === "user" ? "justify-end" : "justify-start"
            )}
        >
            <div
                className={cn(
                    "px-5 py-3 rounded-2xl max-w-[80%] shadow-sm leading-relaxed",
                    msg.role === "user"
                        ? "bg-blue-600 text-white rounded-tr-none"
                        : "bg-white dark:bg-gray-800 border border-gray-100 dark:border-gray-700 text-gray-800 dark:text-gray-100 rounded-tl-none"
                )}
            >
                {/* Workflow Expander for assistant messages */}
                {msg.role === "assistant" && msg.workflow_steps && msg.workflow_steps.length > 0 && (
                    <div className="mb-3 border-b border-gray-200 dark:border-gray-700 pb-2">
                        <button
                            onClick={() => setWorkflowOpen(!workflowOpen)}
                            className="flex items-center gap-1 text-xs text-gray-500 hover:text-gray-700 dark:hover:text-gray-300 transition-colors"
                        >
                            {workflowOpen ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
                            <span>워크플로우 ({msg.workflow_steps.length} steps)</span>
                        </button>
                        {workflowOpen && (
                            <div className="mt-2 p-2 bg-gray-50 dark:bg-gray-900 rounded-lg space-y-1">
                                {msg.workflow_steps.map((step) => (
                                    <div key={step.step} className="flex items-center gap-2 text-xs">
                                        <span className="text-green-500">✓</span>
                                        <span className="font-medium text-gray-700 dark:text-gray-300">{step.step}. {step.name}</span>
                                        {step.detail && (
                                            <span className="text-gray-400">— {step.detail}</span>
                                        )}
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                )}
                <div className="prose dark:prose-invert max-w-none text-sm">
                    <ReactMarkdown
                        remarkPlugins={[remarkGfm]}
                        rehypePlugins={[rehypeRaw]}
                        components={{
                            p: ({ node, ...props }) => <p className="mb-2 last:mb-0" {...props} />,
                            ul: ({ node, ...props }) => <ul className="list-disc pl-4 mb-2" {...props} />,
                            ol: ({ node, ...props }) => <ol className="list-decimal pl-4 mb-2" {...props} />,
                            li: ({ node, ...props }) => <li className="mb-1" {...props} />,
                            strong: ({ node, ...props }) => <strong className="font-semibold" {...props} />,
                            table: ({ node, ...props }) => <div className="overflow-x-auto my-4"><table className="min-w-full divide-y divide-gray-300 dark:divide-gray-700 border border-gray-300 dark:border-gray-700 rounded-lg" {...props} /></div>,
                            thead: ({ node, ...props }) => <thead className="bg-gray-50 dark:bg-gray-800" {...props} />,
                            tbody: ({ node, ...props }) => <tbody className="divide-y divide-gray-200 dark:divide-gray-700 bg-white dark:bg-gray-900" {...props} />,
                            tr: ({ node, ...props }) => <tr className="hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors" {...props} />,
                            th: ({ node, ...props }) => <th className="px-3 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase tracking-wider border-b border-gray-200 dark:border-gray-700" {...props} />,
                            td: ({ node, ...props }) => <td className="px-3 py-2 whitespace-nowrap text-sm text-gray-700 dark:text-gray-300 border-b border-gray-100 dark:border-gray-800" {...props} />,
                        }}
                    >
                        {msg.content}
                    </ReactMarkdown>
                </div>
            </div>
        </div>
    )
}

export default function ChatInterface() {
    // Auth State
    const [isLoggedIn, setIsLoggedIn] = useState(false)
    const [authTab, setAuthTab] = useState<"login" | "signup">("login")
    const [loginUid, setLoginUid] = useState("")
    const [loginPassword, setLoginPassword] = useState("")
    const [loginError, setLoginError] = useState("")
    // Signup State
    const [signupUid, setSignupUid] = useState("")
    const [signupEmail, setSignupEmail] = useState("")
    const [signupPassword, setSignupPassword] = useState("")
    const [signupMessage, setSignupMessage] = useState("")

    // Chat State
    const [input, setInput] = useState("")
    const [messages, setMessages] = useState<Message[]>([])
    const [loading, setLoading] = useState(false)
    const [mode, setMode] = useState("auto")
    const [tid, setTid] = useState("")
    const [uid, setUid] = useState("")
    const messagesEndRef = useRef<HTMLDivElement>(null)

    // Task State
    const [tasks, setTasks] = useState<{ tid: string; title: string }[]>([])
    const [isSidebarOpen, setIsSidebarOpen] = useState(true)

    // Log State
    const [showLogs, setShowLogs] = useState(false)
    const [logs, setLogs] = useState<string[]>([])
    const logsEndRef = useRef<HTMLDivElement>(null)

    // Prompt Management State
    const [showPromptManager, setShowPromptManager] = useState(false)
    const [prompts, setPrompts] = useState<Prompt[]>([])
    const [selectedPrompt, setSelectedPrompt] = useState<Prompt | null>(null)
    const [editedTemplate, setEditedTemplate] = useState("")
    const [promptSaving, setPromptSaving] = useState(false)
    const [promptMessage, setPromptMessage] = useState("")

    // Schema Management State
    const [showSchemaManager, setShowSchemaManager] = useState(false)
    const [schemas, setSchemas] = useState<Schema[]>([])
    const [selectedSchema, setSelectedSchema] = useState<Schema | null>(null)
    const [editedFields, setEditedFields] = useState("")
    const [schemaSaving, setSchemaSaving] = useState(false)
    const [schemaMessage, setSchemaMessage] = useState("")

    // File Upload State
    const [uploadedFile, setUploadedFile] = useState<File | null>(null)
    const [uploading, setUploading] = useState(false)
    const [uploadMessage, setUploadMessage] = useState("")
    const fileInputRef = useRef<HTMLInputElement>(null)

    // Workflow Graph State
    const [showWorkflowGraph, setShowWorkflowGraph] = useState(false)
    const [workflowEvents, setWorkflowEvents] = useState<{ step: string; status: string; detail?: string }[]>([])
    const wsRef = useRef<WebSocket | null>(null)

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
    }

    useEffect(() => {
        scrollToBottom()
    }, [messages])

    // WebSocket for Logs
    useEffect(() => {
        if (!showLogs) return

        // Use the same hostname as the frontend, but port 8000
        const protocol = window.location.protocol === "https:" ? "wss:" : "ws:"
        const host = window.location.hostname
        const wsUrl = `${protocol}//${host}:8000/ws/logs`

        const ws = new WebSocket(wsUrl)

        ws.onopen = () => {
            setLogs((prev) => [...prev, `✅ Connected to ${wsUrl}`])
        }

        ws.onmessage = (event) => {
            setLogs((prev) => [...prev, event.data])
        }

        ws.onerror = (e) => {
            console.error("WebSocket error:", e)
            setLogs((prev) => [...prev, `⚠️ Connection error to ${wsUrl}`])
        }

        return () => {
            ws.close()
        }
    }, [showLogs])

    // WebSocket for Workflow Events (always connected)
    useEffect(() => {
        const protocol = window.location.protocol === "https:" ? "wss:" : "ws:"
        const host = window.location.hostname
        const wsUrl = `${protocol}//${host}:8000/ws/logs`

        const ws = new WebSocket(wsUrl)
        wsRef.current = ws

        ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data)
                console.log("[WS] Received:", data)  // 디버그 로그
                if (data.type === "workflow_step") {
                    console.log("[Workflow] Step event:", data.step, data.status)
                    setWorkflowEvents((prev) => {
                        // 같은 step이면 업데이트, 아니면 추가
                        const existing = prev.findIndex((e) => e.step === data.step)
                        if (existing >= 0) {
                            const updated = [...prev]
                            updated[existing] = { step: data.step, status: data.status, detail: data.detail }
                            return updated
                        }
                        return [...prev, { step: data.step, status: data.status, detail: data.detail }]
                    })

                    // save_history 완료 시 5초 후 리셋
                    if (data.step === 'save_history' && data.status === 'done') {
                        setTimeout(() => {
                            setWorkflowEvents([])
                        }, 5000)
                    }
                }
            } catch {
                // Not JSON, ignore (regular log message)
            }
        }

        return () => {
            ws.close()
        }
    }, [])

    // Auto-scroll logs
    useEffect(() => {
        if (showLogs && logsEndRef.current) {
            logsEndRef.current.scrollIntoView({ behavior: "smooth" })
        }
    }, [logs, showLogs])

    // Fetch tasks when logged in
    useEffect(() => {
        if (isLoggedIn && uid) {
            fetchTasks()
        }
    }, [isLoggedIn, uid])

    const fetchTasks = async () => {
        try {
            const res = await axios.get(`http://192.168.10.56:8000/tasks/${uid}`)
            setTasks(res.data)
        } catch (e) {
            console.error("Failed to fetch tasks", e)
        }
    }

    const loadTaskHistory = async (taskId: string) => {
        try {
            setLoading(true)
            const res = await axios.post("http://192.168.10.56:8000/history", {
                tid: taskId,
                max_turns: 20
            })
            // Convert history to messages
            const loadedMessages = res.data.map((item: any) => ({
                role: item.role,
                content: item.content
            }))
            setMessages(loadedMessages)
            setTid(taskId)
        } catch (e) {
            console.error("Failed to load history", e)
        } finally {
            setLoading(false)
        }
    }

    // Create a new task (chat session)
    const startNewTask = async () => {
        if (!uid) return
        try {
            const res = await axios.post("http://192.168.10.56:8000/tasks/create", {
                uid: uid,
                title: "새로운 대화"
            })
            setTid(res.data.tid)
            setMessages([])
            fetchTasks() // Refresh list
        } catch (e) {
            console.error("Failed to create task", e)
        }
    }

    // Delete a task
    const deleteTask = async (taskId: string, e: React.MouseEvent) => {
        e.stopPropagation() // Prevent triggering loadTaskHistory
        if (!confirm("정말 이 대화를 삭제하시겠습니까?")) return

        try {
            await axios.delete(`http://192.168.10.56:8000/tasks/${taskId}`)
            // If deleted current task, clear messages
            if (tid === taskId) {
                setTid("")
                setMessages([])
            }
            fetchTasks() // Refresh list
        } catch (e) {
            console.error("Failed to delete task", e)
        }
    }

    // Prompt Management Functions
    const fetchPrompts = async () => {
        try {
            const res = await axios.get<Prompt[]>("http://192.168.10.56:8000/prompts")
            setPrompts(res.data)
        } catch (e) {
            console.error("Failed to fetch prompts", e)
        }
    }

    const selectPrompt = (prompt: Prompt) => {
        setSelectedPrompt(prompt)
        setEditedTemplate(prompt.template)
        setPromptMessage("")
    }

    const savePrompt = async () => {
        if (!selectedPrompt) return
        setPromptSaving(true)
        setPromptMessage("")

        try {
            await axios.put(`http://192.168.10.56:8000/prompts/${selectedPrompt.prompt_id}`, {
                template: editedTemplate
            })
            setPromptMessage("✅ 저장 완료! 다음 대화부터 적용됩니다.")
            // Refresh the prompt list
            fetchPrompts()
            // Update selected prompt with new template
            setSelectedPrompt({ ...selectedPrompt, template: editedTemplate })
        } catch (e) {
            console.error("Failed to save prompt", e)
            setPromptMessage("❌ 저장 실패")
        } finally {
            setPromptSaving(false)
        }
    }

    // Fetch prompts when prompt manager opens
    useEffect(() => {
        if (showPromptManager) {
            fetchPrompts()
        }
    }, [showPromptManager])

    // Schema Management Functions
    const fetchSchemas = async () => {
        try {
            const res = await axios.get<Schema[]>("http://192.168.10.56:8000/schemas")
            setSchemas(res.data)
        } catch (e) {
            console.error("Failed to fetch schemas", e)
        }
    }

    const selectSchema = (schema: Schema) => {
        setSelectedSchema(schema)
        setEditedFields(JSON.stringify(schema.fields, null, 2))
        setSchemaMessage("")
    }

    const saveSchema = async () => {
        if (!selectedSchema) return
        setSchemaSaving(true)
        setSchemaMessage("")

        try {
            const parsedFields = JSON.parse(editedFields)
            await axios.put(`http://192.168.10.56:8000/schemas/${selectedSchema.schema_id}`, {
                fields: parsedFields
            })
            setSchemaMessage("✅ 저장 완료! 다음 대화부터 적용됩니다.")
            fetchSchemas()
            setSelectedSchema({ ...selectedSchema, fields: parsedFields })
        } catch (e) {
            console.error("Failed to save schema", e)
            setSchemaMessage("❌ 저장 실패 (JSON 형식 확인)")
        } finally {
            setSchemaSaving(false)
        }
    }

    // Fetch schemas when schema manager opens
    useEffect(() => {
        if (showSchemaManager) {
            fetchSchemas()
        }
    }, [showSchemaManager])

    const handleLogin = async (e: React.FormEvent) => {
        e.preventDefault()
        setLoginError("")

        if (!loginUid || !loginPassword) {
            setLoginError("아이디와 비밀번호를 입력해주세요.")
            return
        }

        try {
            const res = await axios.post<LoginResponse>("http://192.168.10.56:8000/login", {
                uid: loginUid,
                password: loginPassword
            })

            if (res.data.status === "success" && res.data.user) {
                setIsLoggedIn(true)
                setUid(res.data.user.uid)
                // Don't auto-create task here, fetch existing ones first
                // If no tasks, maybe create one? Let's leave it to user or fetchTasks logic
            } else {
                setLoginError("로그인 실패: 아이디 또는 비밀번호가 잘못되었습니다.")
            }
        } catch (error) {
            console.error("Login error:", error)
            setLoginError("로그인 중 오류가 발생했습니다.")
        }
    }

    const handleSignup = async (e: React.FormEvent) => {
        e.preventDefault()
        setSignupMessage("")

        if (!signupUid || !signupEmail || !signupPassword) {
            setSignupMessage("❌ 모든 필드를 입력해주세요.")
            return
        }

        try {
            const res = await axios.post("http://192.168.10.56:8000/signup", {
                uid: signupUid,
                email: signupEmail,
                password: signupPassword
            })

            if (res.data.status === "success") {
                setSignupMessage("✅ 회원가입 완료! 로그인해주세요.")
                setSignupUid("")
                setSignupEmail("")
                setSignupPassword("")
                setTimeout(() => setAuthTab("login"), 1500)
            } else {
                setSignupMessage(`❌ ${res.data.message}`)
            }
        } catch (error) {
            console.error("Signup error:", error)
            setSignupMessage("❌ 회원가입 중 오류가 발생했습니다.")
        }
    }

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault()
        if (!input.trim() || loading) return

        const userMessage = { role: "user" as const, content: input }
        setMessages((prev) => [...prev, userMessage])
        setInput("")
        setLoading(true)

        // If no TID (shouldn't happen if logic is correct, but safe guard), create one
        let currentTid = tid
        if (!currentTid) {
            try {
                const res = await axios.post("http://192.168.10.56:8000/tasks/create", {
                    uid: uid,
                    title: input.slice(0, 20) // Use first message as title initially
                })
                currentTid = res.data.tid
                setTid(currentTid)
                fetchTasks()
            } catch (e) {
                console.error("Failed to create task on submit", e)
                return
            }
        }

        try {
            const res = await axios.post<ChatResponse>("http://192.168.10.56:8000/chat", {
                user_input: userMessage.content,
                tid: currentTid,
                uid: uid,
                mode: mode
            })

            const botMessage = {
                role: "assistant" as const,
                content: res.data.answer,
                workflow_steps: res.data.workflow_steps
            }
            setMessages((prev) => [...prev, botMessage])

            // Refresh tasks to update title if it changed (optional, backend updates title?)
            // Currently backend doesn't auto-update title on chat, but we could.
        } catch (error) {
            console.error("Chat error:", error)
            setMessages((prev) => [...prev, { role: "assistant", content: "죄송합니다. 오류가 발생했습니다." }])
        } finally {
            setLoading(false)
        }
    }

    // Login/Signup Screen
    if (!isLoggedIn) {
        return (
            <div className="flex items-center justify-center min-h-screen bg-gray-50 dark:bg-gray-900">
                <div className="w-full max-w-md p-8 space-y-6 bg-white dark:bg-gray-800 rounded-xl shadow-lg">
                    <div className="flex flex-col items-center space-y-2">
                        <div className="p-3 bg-blue-100 dark:bg-blue-900 rounded-full">
                            <Bot className="w-8 h-8 text-blue-600 dark:text-blue-400" />
                        </div>
                        <h1 className="text-2xl font-bold text-gray-900 dark:text-white">LH 건설안전 챗봇</h1>
                    </div>

                    {/* Tab Selector */}
                    <div className="flex rounded-lg bg-gray-100 dark:bg-gray-700 p-1">
                        <button
                            onClick={() => setAuthTab("login")}
                            className={cn(
                                "flex-1 py-2 text-sm font-medium rounded-md transition-colors",
                                authTab === "login"
                                    ? "bg-white dark:bg-gray-600 text-blue-600 dark:text-blue-400 shadow-sm"
                                    : "text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-300"
                            )}
                        >
                            로그인
                        </button>
                        <button
                            onClick={() => setAuthTab("signup")}
                            className={cn(
                                "flex-1 py-2 text-sm font-medium rounded-md transition-colors",
                                authTab === "signup"
                                    ? "bg-white dark:bg-gray-600 text-blue-600 dark:text-blue-400 shadow-sm"
                                    : "text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-300"
                            )}
                        >
                            회원가입
                        </button>
                    </div>

                    {/* Login Form */}
                    {authTab === "login" && (
                        <form onSubmit={handleLogin} className="space-y-4">
                            <div className="space-y-2">
                                <label className="text-sm font-medium text-gray-700 dark:text-gray-300">아이디</label>
                                <input
                                    type="text"
                                    value={loginUid}
                                    onChange={(e) => setLoginUid(e.target.value)}
                                    className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                                    placeholder="아이디를 입력하세요"
                                />
                            </div>
                            <div className="space-y-2">
                                <label className="text-sm font-medium text-gray-700 dark:text-gray-300">비밀번호</label>
                                <input
                                    type="password"
                                    value={loginPassword}
                                    onChange={(e) => setLoginPassword(e.target.value)}
                                    className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                                    placeholder="비밀번호를 입력하세요"
                                />
                            </div>
                            {loginError && (
                                <p className="text-sm text-red-500 text-center">{loginError}</p>
                            )}
                            <button
                                type="submit"
                                className="w-full py-2 text-white bg-blue-600 rounded-lg hover:bg-blue-700 transition-colors flex items-center justify-center gap-2"
                            >
                                <LogIn className="w-4 h-4" />
                                로그인
                            </button>
                        </form>
                    )}

                    {/* Signup Form */}
                    {authTab === "signup" && (
                        <form onSubmit={handleSignup} className="space-y-4">
                            <div className="space-y-2">
                                <label className="text-sm font-medium text-gray-700 dark:text-gray-300">아이디</label>
                                <input
                                    type="text"
                                    value={signupUid}
                                    onChange={(e) => setSignupUid(e.target.value)}
                                    className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                                    placeholder="사용할 아이디"
                                />
                            </div>
                            <div className="space-y-2">
                                <label className="text-sm font-medium text-gray-700 dark:text-gray-300">이메일</label>
                                <input
                                    type="email"
                                    value={signupEmail}
                                    onChange={(e) => setSignupEmail(e.target.value)}
                                    className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                                    placeholder="이메일 주소"
                                />
                            </div>
                            <div className="space-y-2">
                                <label className="text-sm font-medium text-gray-700 dark:text-gray-300">비밀번호</label>
                                <input
                                    type="password"
                                    value={signupPassword}
                                    onChange={(e) => setSignupPassword(e.target.value)}
                                    className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                                    placeholder="비밀번호"
                                />
                            </div>
                            {signupMessage && (
                                <p className={cn(
                                    "text-sm text-center",
                                    signupMessage.startsWith("✅") ? "text-green-500" : "text-red-500"
                                )}>{signupMessage}</p>
                            )}
                            <button
                                type="submit"
                                className="w-full py-2 text-white bg-green-600 rounded-lg hover:bg-green-700 transition-colors flex items-center justify-center gap-2"
                            >
                                <User className="w-4 h-4" />
                                회원가입
                            </button>
                        </form>
                    )}
                </div>
            </div>
        )
    }

    // Chat Screen
    return (
        <div className="flex h-screen bg-white dark:bg-gray-900 overflow-hidden">
            {/* Sidebar */}
            <aside className={cn(
                "w-64 bg-gray-50 dark:bg-gray-800 border-r border-gray-200 dark:border-gray-700 flex flex-col transition-all duration-300 shrink-0",
                !isSidebarOpen && "-ml-64"
            )}>
                <div className="p-4 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between">
                    <h2 className="font-semibold text-gray-700 dark:text-gray-200">대화 목록</h2>
                    <button onClick={startNewTask} className="p-2 hover:bg-gray-200 dark:hover:bg-gray-700 rounded-full" title="새 대화">
                        <Settings className="w-4 h-4" /> {/* Using Settings icon as placeholder for Plus if not imported, but let's assume we can add Plus */}
                    </button>
                </div>
                <div className="flex-1 overflow-y-auto p-2 space-y-1">
                    <button
                        onClick={startNewTask}
                        className="w-full flex items-center gap-2 px-3 py-2 text-sm font-medium text-blue-600 bg-blue-50 hover:bg-blue-100 rounded-lg mb-2"
                    >
                        <span className="text-lg">+</span> 새로운 대화
                    </button>
                    {tasks.map((task: any) => (
                        <div key={task.tid} className="group relative flex items-center">
                            <button
                                onClick={() => loadTaskHistory(task.tid)}
                                className={cn(
                                    "w-full text-left px-3 py-2 text-sm rounded-lg truncate transition-colors pr-8", // Added pr-8 for space for delete button
                                    tid === task.tid
                                        ? "bg-gray-200 dark:bg-gray-700 text-gray-900 dark:text-white font-medium"
                                        : "text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700"
                                )}
                            >
                                {task.title}
                            </button>
                            <button
                                onClick={(e) => deleteTask(task.tid, e)}
                                className="absolute right-2 p-1 text-gray-400 hover:text-red-500 opacity-0 group-hover:opacity-100 transition-opacity"
                                title="삭제"
                            >
                                <Trash2 className="w-4 h-4" />
                            </button>
                        </div>
                    ))}
                </div>
                <div className="p-4 border-t border-gray-200 dark:border-gray-700">
                    <div className="flex items-center gap-2 text-sm text-gray-500">
                        <User className="w-4 h-4" />
                        <span className="truncate">{uid}</span>
                    </div>
                </div>
            </aside>

            {/* Main Content */}
            <div className="flex-1 flex flex-col h-full w-full">
                {/* Header */}
                <header className="flex items-center justify-between px-6 py-4 border-b bg-white dark:bg-gray-900 z-10">
                    <div className="flex items-center gap-2">
                        <button onClick={() => setIsSidebarOpen(!isSidebarOpen)} className="mr-2 p-1 hover:bg-gray-100 rounded-md">
                            <Bot className="w-5 h-5" />
                        </button>
                        <div className="p-2 bg-blue-600 rounded-lg">
                            <Bot className="w-6 h-6 text-white" />
                        </div>
                        <div>
                            <h1 className="text-xl font-bold tracking-tight">LH 건설안전 챗봇</h1>
                        </div>
                        <button
                            onClick={() => setShowLogs(!showLogs)}
                            className={cn(
                                "ml-2 p-2 rounded-md transition-colors",
                                showLogs ? "bg-gray-200 dark:bg-gray-700 text-blue-600" : "hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-500"
                            )}
                            title="실시간 로그 보기"
                        >
                            <Terminal className="w-5 h-5" />
                        </button>
                        <button
                            onClick={() => setShowPromptManager(true)}
                            className="ml-1 p-2 rounded-md hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-500 transition-colors"
                            title="프롬프트 설정"
                        >
                            <Sliders className="w-5 h-5" />
                        </button>
                        <button
                            onClick={() => setShowSchemaManager(true)}
                            className="ml-1 p-2 rounded-md hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-500 transition-colors"
                            title="스키마 설정"
                        >
                            <Layers className="w-5 h-5" />
                        </button>
                        <button
                            onClick={() => {
                                setWorkflowEvents([])
                                setShowWorkflowGraph(true)
                            }}
                            className={cn(
                                "ml-1 p-2 rounded-md transition-colors",
                                showWorkflowGraph ? "bg-gray-200 dark:bg-gray-700 text-purple-600" : "hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-500"
                            )}
                            title="워크플로우 시각화"
                        >
                            <GitBranch className="w-5 h-5" />
                        </button>
                    </div>

                    {/* Mode Selector */}
                    <div className="flex flex-wrap items-center gap-2 bg-gray-100 dark:bg-gray-700 p-1 rounded-lg overflow-x-auto max-w-full">
                        {[
                            { id: "auto", label: "자동", icon: Settings },
                            { id: "search_sql", label: "사고통계", icon: Database },
                            { id: "search_injury", label: "사고사례", icon: Activity },
                            { id: "search_fatal", label: "사망사례", icon: FileText },
                            { id: "search_fatal_sql", label: "사망통계", icon: BarChart3 },
                            { id: "search_site_sql", label: "현장통계", icon: BarChart3 },
                            { id: "search_site_issue", label: "현장이슈", icon: AlertTriangle },
                            { id: "filesearch", label: "파일검색", icon: FileText },
                        ].map((m) => (
                            <button
                                key={m.id}
                                onClick={() => setMode(m.id)}
                                className={cn(
                                    "flex items-center gap-1 px-3 py-1.5 rounded-md text-sm font-medium transition-all whitespace-nowrap",
                                    mode === m.id
                                        ? "bg-white dark:bg-gray-600 text-blue-600 dark:text-blue-400 shadow-sm"
                                        : "text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200"
                                )}
                            >
                                <m.icon className="w-4 h-4" />
                                {m.label}
                            </button>
                        ))}
                    </div>
                </header>

                {/* Workflow Graph - 헤더 아래에 배치 */}
                <WorkflowGraph
                    workflowEvents={workflowEvents}
                    isVisible={showWorkflowGraph}
                    onClose={() => setShowWorkflowGraph(false)}
                />

                {/* Main Layout with Logs */}
                <div className="flex-1 flex overflow-hidden">
                    {/* Chat Area */}
                    <main className="flex-1 overflow-y-auto p-4 md:p-6 space-y-6">
                        {messages.length === 0 && (
                            <div className="flex flex-col items-center justify-center h-full text-center text-gray-500 space-y-4">
                                <Bot className="w-16 h-16 text-gray-300" />
                                <p className="text-lg">건설 안전에 대해 무엇이든 물어보세요.</p>
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 max-w-lg w-full">
                                    <button onClick={() => setInput("최근 발생한 사망사고 알려줘")} className="p-3 bg-white dark:bg-gray-800 rounded-lg border hover:border-blue-500 transition-colors text-sm text-left">
                                        최근 발생한 사망사고 알려줘
                                    </button>
                                    <button onClick={() => setInput("경기도 지역 현장 점검 이슈 보여줘")} className="p-3 bg-white dark:bg-gray-800 rounded-lg border hover:border-blue-500 transition-colors text-sm text-left">
                                        경기도 지역 현장 점검 이슈 보여줘
                                    </button>
                                </div>
                            </div>
                        )}

                        {messages.map((msg, idx) => (
                            <MessageItem key={idx} msg={msg} idx={idx} />
                        ))}
                        {loading && (
                            <div className="flex justify-start">
                                <div className="bg-white dark:bg-gray-800 px-5 py-3 rounded-2xl rounded-tl-none border border-gray-100 dark:border-gray-700 flex items-center gap-2">
                                    <Loader2 className="w-4 h-4 animate-spin text-blue-600" />
                                    <span className="text-sm text-gray-500">답변을 생성하고 있습니다...</span>
                                </div>
                            </div>
                        )}
                        <div ref={messagesEndRef} />
                    </main>

                    {/* Log Panel */}
                    {showLogs && (
                        <div className="w-96 border-l border-gray-200 dark:border-gray-700 bg-gray-900 text-gray-100 flex flex-col font-mono text-xs">
                            <div className="p-2 border-b border-gray-700 font-semibold flex justify-between items-center bg-gray-800">
                                <span>Backend Logs</span>
                                <button onClick={() => setLogs([])} className="text-xs hover:text-white text-gray-400">Clear</button>
                            </div>
                            <div className="flex-1 overflow-y-auto p-2 space-y-1">
                                {logs.length === 0 && <div className="text-gray-500 italic">Waiting for logs...</div>}
                                {logs.map((log, i) => (
                                    <div key={i} className="break-all whitespace-pre-wrap border-b border-gray-800 pb-1 mb-1 last:border-0">
                                        {log}
                                    </div>
                                ))}
                                <div ref={logsEndRef} />
                            </div>
                        </div>
                    )}
                </div>

                {/* Input Area */}
                <footer className="p-4 bg-white dark:bg-gray-900 border-t border-gray-200 dark:border-gray-800">
                    {/* File upload message */}
                    {uploadMessage && (
                        <div className={`mb-2 text-sm text-center ${uploadMessage.includes('완료') ? 'text-green-600' : uploadMessage.includes('실패') ? 'text-red-600' : 'text-blue-600'}`}>
                            {uploadMessage}
                        </div>
                    )}
                    <form onSubmit={handleSubmit} className="flex gap-2 max-w-4xl mx-auto">
                        {/* Hidden file input */}
                        <input
                            type="file"
                            ref={fileInputRef}
                            onChange={async (e) => {
                                const file = e.target.files?.[0]
                                if (!file) return
                                const supportedExts = ['.pdf', '.docx', '.pptx', '.hwp']
                                const fileExt = file.name.toLowerCase().slice(file.name.lastIndexOf('.'))
                                if (!supportedExts.includes(fileExt)) {
                                    setUploadMessage('지원 형식: PDF, DOCX, PPTX, HWP')
                                    return
                                }
                                setUploadedFile(file)
                                setUploading(true)
                                setUploadMessage(`📤 '${file.name}' 업로드 중...`)

                                // Ensure tid exists
                                let currentTid = tid
                                if (!currentTid) {
                                    try {
                                        const res = await axios.post("http://192.168.10.56:8000/tasks/create", {
                                            uid: uid,
                                            title: file.name.slice(0, 20)
                                        })
                                        currentTid = res.data.tid
                                        setTid(currentTid)
                                        fetchTasks()
                                    } catch (err) {
                                        console.error('Failed to create task', err)
                                        setUploadMessage('❌ 업로드 실패')
                                        setUploading(false)
                                        return
                                    }
                                }

                                try {
                                    const formData = new FormData()
                                    formData.append('file', file)
                                    formData.append('uid', uid)
                                    formData.append('tid', currentTid)

                                    const res = await axios.post('http://192.168.10.56:8000/upload', formData, {
                                        headers: { 'Content-Type': 'multipart/form-data' },
                                        timeout: 300000  // 5분 타임아웃 (Docling 처리 시간 고려)
                                    })

                                    setUploadMessage(`✅ '${file.name}' 분석 완료! (${res.data.chunk_count}개 청크)`)
                                    setMode('filesearch')
                                } catch (err) {
                                    console.error('Upload failed', err)
                                    setUploadMessage('❌ 파일 처리 실패')
                                } finally {
                                    setUploading(false)
                                    setUploadedFile(null)
                                    if (fileInputRef.current) fileInputRef.current.value = ''
                                }
                            }}
                            accept=".pdf,.docx,.pptx,.hwp"
                            className="hidden"
                        />
                        {/* File upload button */}
                        <button
                            type="button"
                            onClick={() => fileInputRef.current?.click()}
                            disabled={uploading}
                            className="px-3 py-3 bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300 rounded-xl hover:bg-gray-200 dark:hover:bg-gray-600 disabled:opacity-50 transition-colors"
                            title="PDF 파일 업로드"
                        >
                            {uploading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Paperclip className="w-5 h-5" />}
                        </button>
                        <input
                            value={input}
                            onChange={(e) => setInput(e.target.value)}
                            placeholder="메시지를 입력하세요..."
                            className="flex-1 px-4 py-3 bg-gray-50 dark:bg-gray-800 border-0 rounded-xl focus:ring-2 focus:ring-blue-500 dark:text-white"
                            disabled={loading}
                        />
                        <button
                            type="submit"
                            disabled={loading || !input.trim()}
                            className="px-4 py-3 bg-blue-600 text-white rounded-xl hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                        >
                            <Send className="w-5 h-5" />
                        </button>
                    </form>
                </footer>
            </div>

            {/* Prompt Management Modal */}
            {showPromptManager && (
                <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
                    <div className="bg-white dark:bg-gray-800 rounded-xl shadow-2xl w-[90%] max-w-5xl h-[80vh] flex flex-col">
                        {/* Modal Header */}
                        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700">
                            <h2 className="text-xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
                                <Sliders className="w-5 h-5" />
                                프롬프트 설정
                            </h2>
                            <button
                                onClick={() => {
                                    setShowPromptManager(false)
                                    setSelectedPrompt(null)
                                    setPromptMessage("")
                                }}
                                className="p-2 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg transition-colors"
                            >
                                <X className="w-5 h-5" />
                            </button>
                        </div>

                        {/* Modal Body */}
                        <div className="flex-1 flex overflow-hidden">
                            {/* Prompt List */}
                            <div className="w-64 border-r border-gray-200 dark:border-gray-700 overflow-y-auto">
                                <div className="p-2 space-y-1">
                                    {prompts.map((prompt) => (
                                        <button
                                            key={prompt.prompt_id}
                                            onClick={() => selectPrompt(prompt)}
                                            className={cn(
                                                "w-full text-left px-4 py-3 rounded-lg transition-colors",
                                                selectedPrompt?.prompt_id === prompt.prompt_id
                                                    ? "bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300"
                                                    : "hover:bg-gray-100 dark:hover:bg-gray-700"
                                            )}
                                        >
                                            <div className="font-medium text-sm">{prompt.display_name}</div>
                                            <div className="text-xs text-gray-500 dark:text-gray-400 mt-1">{prompt.category}</div>
                                        </button>
                                    ))}
                                </div>
                            </div>

                            {/* Prompt Editor */}
                            <div className="flex-1 flex flex-col p-6 overflow-hidden">
                                {selectedPrompt ? (
                                    <>
                                        <div className="mb-4">
                                            <h3 className="text-lg font-semibold text-gray-900 dark:text-white">{selectedPrompt.display_name}</h3>
                                            <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">{selectedPrompt.description}</p>
                                            <div className="flex gap-2 mt-2">
                                                <span className="px-2 py-1 text-xs bg-gray-100 dark:bg-gray-700 rounded">v{selectedPrompt.version}</span>
                                                <span className="px-2 py-1 text-xs bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300 rounded">
                                                    변수: {selectedPrompt.variables.join(", ")}
                                                </span>
                                            </div>
                                        </div>

                                        <div className="flex-1 flex flex-col min-h-0">
                                            <label className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">템플릿 내용</label>
                                            <textarea
                                                value={editedTemplate}
                                                onChange={(e) => setEditedTemplate(e.target.value)}
                                                className="flex-1 w-full p-4 border border-gray-300 dark:border-gray-600 rounded-lg bg-gray-50 dark:bg-gray-900 text-sm font-mono resize-none focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:text-white"
                                                placeholder="프롬프트 템플릿..."
                                            />
                                        </div>

                                        <div className="mt-4 flex items-center justify-between">
                                            <div className="text-sm">
                                                {promptMessage && (
                                                    <span className={promptMessage.includes("✅") ? "text-green-600" : "text-red-600"}>
                                                        {promptMessage}
                                                    </span>
                                                )}
                                            </div>
                                            <button
                                                onClick={savePrompt}
                                                disabled={promptSaving || editedTemplate === selectedPrompt.template}
                                                className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                                            >
                                                {promptSaving ? (
                                                    <Loader2 className="w-4 h-4 animate-spin" />
                                                ) : (
                                                    <Save className="w-4 h-4" />
                                                )}
                                                저장
                                            </button>
                                        </div>
                                    </>
                                ) : (
                                    <div className="flex-1 flex items-center justify-center text-gray-500 dark:text-gray-400">
                                        <div className="text-center">
                                            <Sliders className="w-12 h-12 mx-auto mb-4 opacity-50" />
                                            <p>왼쪽에서 프롬프트를 선택하세요</p>
                                        </div>
                                    </div>
                                )}
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* Schema Management Modal */}
            {showSchemaManager && (
                <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
                    <div className="bg-white dark:bg-gray-800 rounded-xl shadow-2xl w-[90%] max-w-6xl h-[85vh] flex flex-col">
                        {/* Modal Header */}
                        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700">
                            <h2 className="text-xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
                                <Layers className="w-5 h-5" />
                                스키마 설정
                            </h2>
                            <button
                                onClick={() => {
                                    setShowSchemaManager(false)
                                    setSelectedSchema(null)
                                    setSchemaMessage("")
                                }}
                                className="p-2 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg transition-colors"
                            >
                                <X className="w-5 h-5" />
                            </button>
                        </div>

                        {/* Modal Body */}
                        <div className="flex-1 flex overflow-hidden">
                            {/* Schema List */}
                            <div className="w-64 border-r border-gray-200 dark:border-gray-700 overflow-y-auto">
                                <div className="p-2 space-y-1">
                                    {schemas.map((schema) => (
                                        <button
                                            key={schema.schema_id}
                                            onClick={() => selectSchema(schema)}
                                            className={cn(
                                                "w-full text-left px-4 py-3 rounded-lg transition-colors",
                                                selectedSchema?.schema_id === schema.schema_id
                                                    ? "bg-green-100 dark:bg-green-900 text-green-700 dark:text-green-300"
                                                    : "hover:bg-gray-100 dark:hover:bg-gray-700"
                                            )}
                                        >
                                            <div className="font-medium text-sm">{schema.display_name}</div>
                                            <div className="text-xs text-gray-500 dark:text-gray-400 mt-1">{schema.category}</div>
                                        </button>
                                    ))}
                                </div>
                            </div>

                            {/* Schema Editor */}
                            <div className="flex-1 flex flex-col p-6 overflow-hidden">
                                {selectedSchema ? (
                                    <>
                                        <div className="mb-4">
                                            <h3 className="text-lg font-semibold text-gray-900 dark:text-white">{selectedSchema.display_name}</h3>
                                            <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">{selectedSchema.description}</p>
                                            <div className="flex gap-2 mt-2">
                                                <span className="px-2 py-1 text-xs bg-gray-100 dark:bg-gray-700 rounded">v{selectedSchema.version}</span>
                                                <span className="px-2 py-1 text-xs bg-green-100 dark:bg-green-900 text-green-700 dark:text-green-300 rounded">
                                                    필드 {Object.keys(selectedSchema.fields).length}개
                                                </span>
                                            </div>
                                        </div>

                                        <div className="flex-1 flex flex-col min-h-0">
                                            <label className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">필드 정의 (JSON)</label>
                                            <textarea
                                                value={editedFields}
                                                onChange={(e) => setEditedFields(e.target.value)}
                                                className="flex-1 w-full p-4 border border-gray-300 dark:border-gray-600 rounded-lg bg-gray-50 dark:bg-gray-900 text-xs font-mono resize-none focus:ring-2 focus:ring-green-500 focus:border-transparent dark:text-white"
                                                placeholder="스키마 필드 JSON..."
                                            />
                                        </div>

                                        <div className="mt-4 flex items-center justify-between">
                                            <div className="text-sm">
                                                {schemaMessage && (
                                                    <span className={schemaMessage.includes("✅") ? "text-green-600" : "text-red-600"}>
                                                        {schemaMessage}
                                                    </span>
                                                )}
                                            </div>
                                            <button
                                                onClick={saveSchema}
                                                disabled={schemaSaving}
                                                className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                                            >
                                                {schemaSaving ? (
                                                    <Loader2 className="w-4 h-4 animate-spin" />
                                                ) : (
                                                    <Save className="w-4 h-4" />
                                                )}
                                                저장
                                            </button>
                                        </div>
                                    </>
                                ) : (
                                    <div className="flex-1 flex items-center justify-center text-gray-500 dark:text-gray-400">
                                        <div className="text-center">
                                            <Layers className="w-12 h-12 mx-auto mb-4 opacity-50" />
                                            <p>왼쪽에서 스키마를 선택하세요</p>
                                        </div>
                                    </div>
                                )}
                            </div>
                        </div>
                    </div>
                </div>
            )}
        </div>
    )
}
