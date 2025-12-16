from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from models import ChatRequest, ChatResponse, HistoryRequest, TaskCreateRequest, TaskUpdateRequest, UserLoginRequest, PromptUpdateRequest
import database
import llm
import utils
import filesearch
import uuid
from typing import List, Optional
import logging
from dotenv import load_dotenv
import os
import asyncio
import tempfile
from fastapi import WebSocket, WebSocketDisconnect

# Load .env from root directory (../../.env)
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), '.env'))

# WebSocket Connection Manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except:
                pass

manager = ConnectionManager()

# Custom Log Handler
class WebSocketLogHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.loop = None

    def emit(self, record):
        if not self.loop:
            return
            
        log_entry = self.format(record)
        try:
            # Use run_coroutine_threadsafe to schedule broadcast on the main loop
            asyncio.run_coroutine_threadsafe(manager.broadcast(log_entry), self.loop)
        except Exception:
            pass

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)
ws_handler = WebSocketLogHandler()
ws_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logging.getLogger().addHandler(ws_handler)
logger = logging.getLogger(__name__)

app = FastAPI(title="LH Chatbot API", version="2.0")

@app.on_event("startup")
async def startup_event():
    # Capture the running loop for the log handler
    ws_handler.loop = asyncio.get_running_loop()
    logger.info("=" * 50)
    logger.info("[OK] STARTUP EVENT EXECUTED")
    logger.info(f"[OK] Event loop captured: {ws_handler.loop}")
    logger.info("=" * 50)

# CORS Setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, specify the frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------------------------------------------
# Agent Workflow Logic (Ported from agent_graph.py)
# -------------------------------------------------------------------
# Since we are not using LangGraph explicitly here to keep it simple for the API first,
# we will implement the workflow logic directly in the endpoint.
# Or we can reconstruct the graph if needed, but a procedural approach is often easier for a simple API.

import json
from datetime import datetime

def emit_workflow_event(step_name: str, status: str, detail: str = ""):
    """Send workflow step event via WebSocket"""
    if not ws_handler.loop:
        return
    event = {
        "type": "workflow_step",
        "step": step_name,
        "status": status,
        "detail": detail,
        "timestamp": datetime.now().isoformat()
    }
    try:
        asyncio.run_coroutine_threadsafe(
            manager.broadcast(json.dumps(event)), 
            ws_handler.loop
        )
    except Exception:
        pass

def run_agent_workflow(user_input: str, tid: str, uid: str, mode: str = "auto"):
    logger.info(f"\n[User Input]: {user_input} (Mode: {mode})")
    
    # Workflow steps tracking
    workflow_steps = []
    
    def add_step(name: str, detail: str = ""):
        """각 단계 완료 시 호출. running→done 순차 발송으로 실시간 효과."""
        step_num = len(workflow_steps) + 1
        # 먼저 'running' 상태 발송 (실시간 효과)
        emit_workflow_event(name, "running", "")
        # 작업 완료 후 'done' 상태 발송
        workflow_steps.append({"step": step_num, "name": name, "status": "done", "detail": detail})
        emit_workflow_event(name, "done", detail)
    
    # 1. Load History - 실시간 효과를 위해 running 먼저, 완료 후 done
    emit_workflow_event("load_history", "running", "")
    history = database.load_chat_history(tid)
    workflow_steps.append({"step": 1, "name": "load_history", "status": "done", "detail": f"turns={len(history) if history else 0}"})
    emit_workflow_event("load_history", "done", f"turns={len(history) if history else 0}")
    
    # 2. Router
    # Always check with LLM first to see if it's just conversation
    router_res = llm.router_llm(user_input, history)
    llm_action = router_res.get("action", "search_injury")
    logger.info(f"🤖 LLM Suggested Action: {llm_action}")

    if llm_action == "nosearch":
        action = "nosearch"
        logger.info("Action: nosearch (Conversation)")
    elif mode == "auto":
        action = llm_action
        logger.info(f"Action: {action} (Auto)")
    else:
        action = mode
        logger.info(f"Action: {action} (Manual Override)")
    
    add_step("router", f"action={action}")
    
    search_results = []
    sql_query = None
    
    # 3. Execution
    if action == "nosearch":
        # Just chat
        add_step("skip_search", "no retrieval needed")
        
    elif action == "search_sql":
        # NL2SQL for accident statistics
        inspector = database.get_inspector()
        # Load schema from DB dynamically - using schema_descriptions for accident_sql table
        schema_fields = database.get_schema_fields("schema_descriptions")
        schema_info = utils.generate_schema_for_llm("accident_sql", inspector, schema_fields or {})
        add_step("load_schema", "accident_sql")
        
        sql_query = llm.natural_language_to_sql(user_input, schema_info, prompt_id="search_sql")
        add_step("nl2sql", f"query_generated={'yes' if sql_query else 'no'}")
        
        if sql_query:
            search_results = database.execute_sql_query(sql_query)
            add_step("execute_sql", f"rows={len(search_results) if search_results else 0}")
            
    elif action == "search_site_sql":
        # Site SQL
        inspector = database.get_inspector()
        # Load schema from DB dynamically
        schema_fields = database.get_schema_fields("site_sql")
        schema_info = utils.generate_schema_for_llm("site_sql", inspector, schema_fields or {})
        add_step("load_schema", "site_sql")
        
        sql_query = llm.natural_language_to_sql(user_input, schema_info, prompt_id="search_site_sql")
        add_step("nl2sql", f"query_generated={'yes' if sql_query else 'no'}")
        
        if sql_query:
            search_results = database.execute_sql_query(sql_query)
            add_step("execute_sql", f"rows={len(search_results) if search_results else 0}")
            
    elif action == "search_fatal_sql":
        # Fatal Accident SQL Statistics
        inspector = database.get_inspector()
        # Load schema from DB dynamically - using sif_case_sql for sif_case table
        schema_fields = database.get_schema_fields("sif_case_sql")
        logger.info(f"📋 Schema fields loaded: {list(schema_fields.keys()) if schema_fields else 'None'}")
        schema_info = utils.generate_schema_for_llm("sif_case", inspector, schema_fields or {})
        logger.info(f"📋 Schema info for LLM:\n{schema_info}")
        add_step("load_schema", "sif_case_sql")
        
        sql_query = llm.natural_language_to_sql(user_input, schema_info, prompt_id="search_fatal_sql")
        add_step("nl2sql", f"query_generated={'yes' if sql_query else 'no'}")
        
        if sql_query:
            search_results = database.execute_sql_query(sql_query)
            add_step("execute_sql", f"rows={len(search_results) if search_results else 0}")
            
    elif action in ["search_fatal", "search_injury", "search_site_issue"]:
        # Vector Search
        # 1. Rewrite & Filter
        rewrite_res = llm.rewrite_query(user_input, history, mode)
        rewritten_query = rewrite_res.get("rewritten_query", user_input)
        filters = rewrite_res.get("filters", {})
        add_step("rewrite_query", f"filters={list(filters.keys()) if filters else 'none'}")
        
        # 2. Embed
        query_vec = llm.embed_query(rewritten_query)
        add_step("embed_query", f"dim={len(query_vec) if query_vec else 0}")
        
        # 3. Search
        if action == "search_fatal":
            search_results = database.run_sif_vector_search(query_vec, filters=filters)
            add_step("sif_vector_search", f"results={len(search_results)}")
        elif action == "search_site_issue":
            search_results = database.run_site_vector_search(query_vec, filters=filters)
            add_step("site_vector_search", f"results={len(search_results)}")
        else: # search_injury
            search_results = database.run_hybrid_vector_search(rewritten_query, query_vec, filters=filters)
            add_step("hybrid_vector_search", f"results={len(search_results)}")
            
    elif action == "filesearch":
        # Ephemeral RAG - 사용자 업로드 파일 검색
        epid = filesearch.get_user_active_epid(uid, tid)
        if epid:
            # 쿼리 임베딩 및 FAISS 검색
            file_results = filesearch.search_file_content(epid, user_input, top_k=5)
            # 검색 결과를 search_results 형식으로 변환
            for r in file_results:
                search_results.append({
                    "content": r.get("text", ""),
                    "metadata": r.get("metadata", {}),
                    "score": r.get("score", 0)
                })
            logger.info(f"📄 Filesearch 완료: {epid} (결과 {len(search_results)}개)")
            add_step("filesearch", f"epid={epid}, results={len(search_results)}")
        else:
            logger.warning(f"⚠️ 활성 파일 인덱스 없음: {uid}__{tid}")
            add_step("filesearch", "no_active_index")
            
    # 4. Answer Generation
    if action in ["search_sql", "search_site_sql", "search_fatal_sql"] and sql_query:
        # Summarize SQL results
        if search_results:
            ans_res = llm.summarize_sql_results(sql_query, search_results, user_input)
            final_answer = ans_res["answer"]
            add_step("summarize_sql", "answer_generated")
        else:
            final_answer = "조건에 맞는 데이터가 없습니다."
            add_step("summarize_sql", "no_data")
    elif action == "nosearch":
         # Direct Chat
         # We can use generate_rag_answer with empty context or a simple chat chain
         ans_res = llm.generate_rag_answer(user_input, [], history)
         final_answer = ans_res["answer"]
         add_step("generate_answer", "direct_chat")
    elif action == "filesearch":
        # Filesearch RAG - 전용 프롬프트 사용
        if search_results:
            ans_res = llm.generate_rag_answer(user_input, search_results, history, prompt_id="filesearch_rag")
            final_answer = ans_res["answer"]
            add_step("rag_answer", "filesearch_rag")
        else:
            final_answer = "업로드된 파일이 없거나 만료되었습니다. 파일을 다시 업로드해주세요."
            add_step("rag_answer", "no_file")
    else:
        # RAG
        ans_res = llm.generate_rag_answer(user_input, search_results, history)
        final_answer = ans_res["answer"]
        add_step("rag_answer", f"context={len(search_results)}")
        
    logger.info(f"📝 Final Answer: {final_answer[:100]}...")
    
    # 5. Save History
    database.save_chat(tid, "user", user_input)
    database.save_chat(tid, "assistant", final_answer)
    add_step("save_history", "saved")

    # 6. Auto-update Task Title (if first turn)
    if not history: # If history was empty before this turn, it's the first message
        new_title = user_input[:20] + "..." if len(user_input) > 20 else user_input
        logger.info(f"📝 Auto-updating Task Title to: {new_title}")
        database.update_task_title(tid, new_title)
        add_step("update_title", new_title[:15])
    
    return {
        "answer": final_answer,
        "action": action,
        "search_results": search_results,
        "sql_query": sql_query,
        "workflow_steps": workflow_steps
    }

# -------------------------------------------------------------------
# API Endpoints
# -------------------------------------------------------------------

@app.get("/")
def read_root():
    return {"message": "LH Chatbot API v2.0 is running"}

@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        result = run_agent_workflow(request.user_input, request.tid, request.uid, request.mode)
        return result
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    uid: str = Form(...),
    tid: str = Form(...),
    ttl_seconds: int = Form(86400)
):
    """
    파일 업로드 및 인덱싱
    - PDF/DOCX/PPTX/HWP → Docling 청킹 → TEI 임베딩 → FAISS 인덱스 생성
    """
    if not uid or not tid:
        raise HTTPException(status_code=400, detail="uid와 tid는 필수입니다")
    
    # 지원 파일 형식 확인
    SUPPORTED_EXTENSIONS = ['.pdf', '.docx', '.pptx', '.hwp']
    file_ext = os.path.splitext(file.filename.lower())[1]
    if file_ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"지원 형식: {', '.join(SUPPORTED_EXTENSIONS)}")
    
    try:
        # 임시 파일로 저장 (원본 확장자 유지)
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        logger.info(f"📤 파일 업로드: {file.filename} → {tmp_path}")
        
        # 파일 처리 파이프라인
        result = filesearch.process_uploaded_file(tmp_path, uid, tid, ttl_seconds)
        
        # 임시 파일 삭제
        os.unlink(tmp_path)
        
        if result.get("success"):
            return {
                "status": "success",
                "message": f"파일 '{file.filename}' 인덱싱 완료",
                "epid": result.get("epid"),
                "chunk_count": result.get("chunk_count")
            }
        else:
            raise HTTPException(status_code=500, detail=result.get("error", "파일 처리 실패"))
            
    except Exception as e:
        logger.error(f"❌ 파일 업로드 오류: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/history")
def get_history(request: HistoryRequest):
    history = database.load_chat_history(request.tid, request.max_turns)
    return history

@app.post("/tasks/create")
def create_new_task(request: TaskCreateRequest):
    tid, title = database.create_task(request.uid, request.title)
    if tid:
        return {"tid": tid, "title": title}
    raise HTTPException(status_code=500, detail="Failed to create task")

@app.get("/tasks/{uid}")
def list_tasks(uid: str):
    logger.info(f"📥 Fetching tasks for UID: {uid}")
    tasks = database.get_user_tasks(uid)
    return tasks

@app.post("/tasks/update")
def update_task(request: TaskUpdateRequest):
    database.update_task_title(request.tid, request.title)
    return {"status": "success"}

@app.delete("/tasks/{tid}")
def delete_task_endpoint(tid: str):
    success = database.delete_task(tid)
    if success:
        return {"status": "success"}
    raise HTTPException(status_code=500, detail="Failed to delete task")

@app.post("/login")
def login(request: UserLoginRequest):
    user = database.authenticate_user(request.uid, request.password)
    if user:
        return {"status": "success", "user": user}
    return {"status": "failed"}

class UserSignupRequest(BaseModel):
    uid: str
    email: str
    password: str

@app.post("/signup")
def signup(request: UserSignupRequest):
    """새 사용자 등록"""
    success = database.create_user(request.uid, request.email, request.password)
    if success:
        return {"status": "success", "message": "회원가입이 완료되었습니다."}
    return {"status": "failed", "message": "회원가입 실패 (이미 존재하는 아이디일 수 있습니다)"}

# -------------------------------------------------------------------
# Prompt Management Endpoints
# -------------------------------------------------------------------
@app.get("/prompts")
def list_prompts():
    """Get all prompts."""
    prompts = database.get_all_prompts()
    return prompts

@app.get("/prompts/{prompt_id}")
def get_prompt(prompt_id: str):
    """Get a single prompt by ID."""
    prompt = database.get_prompt(prompt_id)
    if prompt:
        return prompt
    raise HTTPException(status_code=404, detail=f"Prompt '{prompt_id}' not found")

@app.put("/prompts/{prompt_id}")
def update_prompt(prompt_id: str, request: PromptUpdateRequest):
    """Update a prompt."""
    updated = database.update_prompt(prompt_id, request.model_dump(exclude_none=True))
    if updated:
        return {"status": "success", "prompt": updated}
    raise HTTPException(status_code=500, detail=f"Failed to update prompt '{prompt_id}'")

# -------------------------------------------------------------------
# Schema Management Endpoints
# -------------------------------------------------------------------
@app.get("/schemas")
def list_schemas():
    """Get all schemas."""
    schemas = database.get_all_schemas()
    return schemas

@app.get("/schemas/{schema_id}")
def get_schema(schema_id: str):
    """Get a single schema by ID."""
    schema = database.get_schema(schema_id)
    if schema:
        return schema
    raise HTTPException(status_code=404, detail=f"Schema '{schema_id}' not found")

@app.put("/schemas/{schema_id}")
def update_schema(schema_id: str, request: dict):
    """Update a schema. Request body should contain 'fields' dict."""
    updated = database.update_schema(schema_id, request)
    if updated:
        return {"status": "success", "schema": updated}
    raise HTTPException(status_code=500, detail=f"Failed to update schema '{schema_id}'")

@app.websocket("/ws/logs")
async def websocket_endpoint(websocket: WebSocket):
    logger.info(f"[WS] Connection attempt from {websocket.client}")
    await manager.connect(websocket)
    logger.info(f"[WS] Connected! Total connections: {len(manager.active_connections)}")
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info(f"[WS] Disconnected. Remaining connections: {len(manager.active_connections)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
