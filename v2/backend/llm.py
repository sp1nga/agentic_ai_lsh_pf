from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import JsonOutputParser, StrOutputParser
from langchain_core.runnables import RunnablePassthrough
import json
import requests
import numpy as np
import os
import logging

# Get the same logger instance from main.py
logger = logging.getLogger(__name__)

# Import database module for dynamic prompt and schema loading
import database

# -------------------------------------------------------------------
# LLM Configuration
# -------------------------------------------------------------------
# Initialize ChatOpenAI
LLM = ChatOpenAI(
    base_url=os.getenv("OPENAI_BASE_URL", "http://192.168.10.226:8000/v1"),
    api_key=os.getenv("OPENAI_API_KEY", "corners1234"),
    model="openai/gpt-oss-20b",
    temperature=0
)

# -------------------------------------------------------------------
# Embedding Model (TEI Server)
# -------------------------------------------------------------------
# TEI Server Configuration
TEI_HOST = os.getenv("TEI_HOST", "http://192.168.10.226")
TEI_PORT = os.getenv("TEI_PORT", "8001")
TEI_ENDPOINT = f"{TEI_HOST}:{TEI_PORT}/embed"

def embed_query(text: str):
    """Embeds a query string using the external TEI server."""
    try:
        logger.info(f"🚀 Requesting embedding from TEI: {TEI_ENDPOINT}")
        response = requests.post(
            TEI_ENDPOINT,
            headers={"Content-Type": "application/json"},
            json={"inputs": [text]}, # TEI expects a list of inputs
            timeout=5 # Add timeout to prevent hanging
        )
        
        if response.status_code == 200:
            embedding_vectors = response.json()
            # TEI returns a list of vectors, we sent one input, so take the first one
            return embedding_vectors[0]
        else:
            logger.error(f"❌ TEI Error: {response.status_code} - {response.text}")
            return []
            
    except Exception as e:
        import traceback
        logger.error(f"❌ Embedding Error: {repr(e)}")
        traceback.print_exc()
        return []

# -------------------------------------------------------------------
# Router Logic - Uses dynamic prompt from DB
# -------------------------------------------------------------------
def router_llm(user_input, history=None):
    template = database.get_prompt_template("router")
    if not template:
        logger.error("❌ Router prompt not found in DB!")
        return {"action": "search_injury"}
    
    prompt = PromptTemplate.from_template(template)
    chain = prompt | LLM | JsonOutputParser()
    
    # Format history for prompt
    history_str = ""
    if history:
        for msg in history:
            history_str += f"{msg['role']}: {msg['content']}\n"
            
    try:
        return chain.invoke({"question": user_input, "history": history_str})
    except Exception as e:
        logger.error(f"❌ Router Error: {e}")
        return {"action": "search_injury"} # Default fallback

# -------------------------------------------------------------------
# Query Rewriting & Filter Extraction - Uses dynamic prompt from DB
# -------------------------------------------------------------------
def rewrite_query(user_input, history=None, mode="search_injury"):
    """
    Rewrites query and extracts filters.
    Uses mode-specific prompt: search_fatal, search_injury, search_site_issue
    """
    # Use mode as prompt_id directly
    template = database.get_prompt_template(mode)
    if not template:
        # Fallback to generic rewrite prompt
        logger.warning(f"⚠️ Prompt '{mode}' not found, falling back to 'rewrite'")
        template = database.get_prompt_template("rewrite")
        if not template:
            logger.error("❌ Rewrite prompt not found in DB!")
            return {"rewritten_query": user_input, "filters": {}}
    
    prompt = PromptTemplate.from_template(template)
    chain = prompt | LLM | JsonOutputParser()
    
    # Format history
    history_str = ""
    if history:
        recent_history = history[-4:] 
        for msg in recent_history:
            history_str += f"{msg['role']}: {msg['content']}\n"
            
    # Select Schema based on Mode - Load from DB dynamically
    if mode == "search_fatal":
        selected_schema = database.get_schema_fields("sif_case_vector")
    elif mode == "search_site_issue":
        selected_schema = database.get_schema_fields("site_vector")
    else:
        selected_schema = database.get_schema_fields("schema_descriptions")
    
    if not selected_schema:
        logger.warning(f"⚠️ Schema not found for mode {mode}, using empty schema")
        selected_schema = {}

    schema_str = json.dumps(selected_schema, ensure_ascii=False, indent=2)

    try:
        result = chain.invoke({
            "question": user_input, 
            "history": history_str,
            "schema": schema_str
        })
        logger.info(f"🔄 Rewritten Query: {result.get('rewritten_query')}")
        logger.info(f"🔍 Filters: {result.get('filters')}")
        return result
    except Exception as e:
        logger.error(f"❌ Rewrite Error: {e}")
        return {"rewritten_query": user_input, "filters": {}}

# -------------------------------------------------------------------
# RAG Answer Generation - Uses dynamic prompt from DB
# -------------------------------------------------------------------
def generate_rag_answer(user_input, search_results, history=None, prompt_id="rag"):
    template = database.get_prompt_template(prompt_id)
    if not template:
        logger.warning(f"⚠️ Prompt '{prompt_id}' not found, falling back to 'rag'")
        template = database.get_prompt_template("rag")
    if not template:
        logger.error("❌ RAG prompt not found in DB!")
        return {"answer": "프롬프트 로드 오류가 발생했습니다."}
    
    prompt = PromptTemplate.from_template(template)
    chain = prompt | LLM | StrOutputParser()
    
    # Format context
    context_str = ""
    if search_results:
        for i, res in enumerate(search_results):
            if "accident_detail" in res: # SIF
                context_str += f"{i+1}. [사망사고] {res['accident_detail']}\n"
            elif "issue_text" in res: # Site Issue
                # Construct detailed context from ALL available fields
                details = []
                if res.get('site_name'): details.append(f"현장명: {res['site_name']}")
                if res.get('contractor_name'): details.append(f"시공사: {res['contractor_name']}")
                if res.get('region_headquarters'): details.append(f"지역본부: {res['region_headquarters']}")
                if res.get('project_type'): details.append(f"공사유형: {res['project_type']}")
                if res.get('construction_scale'): details.append(f"공사규모: {res['construction_scale']}")
                if res.get('construction_months'): details.append(f"공사기간: {res['construction_months']}개월")
                if res.get('construction_cost_krw'): details.append(f"공사금액: {res['construction_cost_krw']:,}원")
                if res.get('construction_start_date'): details.append(f"착공일: {res['construction_start_date']}")
                if res.get('construction_end_date'): details.append(f"준공예정일: {res['construction_end_date']}")
                if res.get('progress_rate'): details.append(f"공정률: {res['progress_rate']}%")
                if res.get('regular_workers'): details.append(f"상주근로자: {res['regular_workers']}명")
                if res.get('inspection_round'): details.append(f"점검차수: {res['inspection_round']}차")
                if res.get('issue_type'): details.append(f"지적유형: {res['issue_type']}")
                if res.get('responsible_engineer_risk_assessment'): details.append(f"위험성평가: {res['responsible_engineer_risk_assessment']}점")
                if res.get('tower_crane_installation'): details.append(f"타워크레인: {res['tower_crane_installation']}")
                
                # Safety stats
                if res.get('is_fatal') is not None: details.append(f"사망사고여부: {'예' if res['is_fatal'] else '아니오'}")
                if res.get('num_deaths'): details.append(f"사망자수: {res['num_deaths']}명")
                if res.get('num_injuries'): details.append(f"부상자수: {res['num_injuries']}명")

                meta_info = ", ".join(details)
                context_str += f"{i+1}. [현장점검이슈] {res['issue_text']}\n   - 상세정보: {meta_info}\n"
            elif "content" in res:
                # Filesearch 또는 일반 사고 결과
                meta = res.get("metadata", {})
                pages = meta.get("pages", [])
                headings = meta.get("headings", [])
                
                # 페이지 정보 포맷
                page_info = f"(페이지: {', '.join(map(str, pages))})" if pages else ""
                heading_info = f"[{' > '.join(headings)}]" if headings else ""
                
                context_str += f"{i+1}. {heading_info} {res['content']} {page_info}\n"
    else:
        context_str = "검색 결과 없음."

    # Format history
    history_str = ""
    if history:
        for msg in history:
            history_str += f"{msg['role']}: {msg['content']}\n"

    logger.info(f"📄 RAG Context ({len(search_results)} results):\n{context_str[:500]}...") # Print first 500 chars

    try:
        answer = chain.invoke({
            "question": user_input,
            "context": context_str,
            "history": history_str
        })
        return {"answer": answer}
    except Exception as e:
        logger.error(f"❌ RAG Generation Error: {e}")
        return {"answer": "답변 생성 중 오류가 발생했습니다."}

# -------------------------------------------------------------------
# NL2SQL Logic - Uses dynamic prompt from DB
# -------------------------------------------------------------------
def natural_language_to_sql(natural_query: str, schema_info: str, prompt_id: str = "sql"):
    """Generate SQL from natural language. prompt_id can be: sql_accident, sql_fatal, sql_site"""
    template = database.get_prompt_template(prompt_id)
    if not template:
        # Fallback to default sql prompt
        logger.warning(f"⚠️ Prompt '{prompt_id}' not found, falling back to 'sql'")
        template = database.get_prompt_template("sql")
        if not template:
            logger.error("❌ SQL prompt not found in DB!")
            return None
    
    prompt = PromptTemplate.from_template(template)
    chain = prompt | LLM | StrOutputParser()
    try:
        sql = chain.invoke({"question": natural_query, "schema_info": schema_info})
        clean_sql = sql.replace("```sql", "").replace("```", "").strip()
        
        # Validate that it's actually a SQL query
        sql_upper = clean_sql.upper()
        if not sql_upper.startswith("SELECT") and not sql_upper.startswith("WITH"):
            logger.warning(f"⚠️ LLM did not return valid SQL: {clean_sql[:100]}")
            return None
        
        logger.info(f"💻 Generated SQL: {clean_sql}")
        return clean_sql
    except Exception as e:
        logger.error(f"❌ NL2SQL Error: {e}")
        return None

# -------------------------------------------------------------------
# SQL Result Summarization - Uses dynamic prompt from DB
# -------------------------------------------------------------------
def summarize_sql_results(query, results, user_prompt):
    template = database.get_prompt_template("summary")
    if not template:
        logger.error("❌ Summary prompt not found in DB!")
        return {"answer": "프롬프트 로드 오류가 발생했습니다."}
    
    prompt = PromptTemplate.from_template(template)
    chain = prompt | LLM | StrOutputParser()
    
    # Format results
    results_str = str(results)
    if len(results_str) > 3000: # Truncate if too long
        results_str = results_str[:3000] + "...(생략됨)"
        
    try:
        answer = chain.invoke({
            "question": user_prompt,
            "query": query,
            "results": results_str
        })
        return {"answer": answer}
    except Exception as e:
        logger.error(f"❌ Summary Error: {e}")
        return {"answer": f"오류가 발생했습니다: {str(e)}"}

# -------------------------------------------------------------------
# Title Generation - Uses dynamic prompt from DB
# -------------------------------------------------------------------
def generate_title(user_input: str):
    template = database.get_prompt_template("title")
    if not template:
        logger.error("❌ Title prompt not found in DB!")
        return None
    
    prompt = PromptTemplate.from_template(template)
    chain = prompt | LLM | StrOutputParser()
    try:
        title = chain.invoke({"question": user_input}).strip().replace('"', '')
        return title
    except Exception as e:
        logger.error(f"❌ Title Generation Error: {e}")
        return None

