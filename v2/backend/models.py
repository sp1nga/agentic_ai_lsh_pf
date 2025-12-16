from pydantic import BaseModel
from typing import List, Optional, Any

class ChatRequest(BaseModel):
    user_input: str
    tid: str
    uid: str
    mode: Optional[str] = "auto" # auto, search_fatal, search_injury, search_sql, search_site_sql, search_site_issue, filesearch

class WorkflowStep(BaseModel):
    step: int
    name: str
    status: str  # "pending", "running", "done", "error"
    detail: Optional[str] = None

class ChatResponse(BaseModel):
    answer: str
    action: str
    search_results: Optional[List[Any]] = None
    sql_query: Optional[str] = None
    workflow_steps: Optional[List[WorkflowStep]] = None
    
class HistoryRequest(BaseModel):
    tid: str
    max_turns: Optional[int] = 5

class TaskCreateRequest(BaseModel):
    uid: str
    title: Optional[str] = None

class TaskUpdateRequest(BaseModel):
    tid: str
    title: str

class UserLoginRequest(BaseModel):
    uid: str
    password: str

class PromptUpdateRequest(BaseModel):
    template: str
    description: Optional[str] = None
    display_name: Optional[str] = None
