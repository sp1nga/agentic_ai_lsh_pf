from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import JsonOutputParser, StrOutputParser
from langchain_core.runnables import RunnablePassthrough
import json
import os
import streamlit as st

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

import requests

# -------------------------------------------------------------------
# Embedding Model (External TEI)
# -------------------------------------------------------------------
TEI_EMBEDDING_URL = "http://192.168.10.226:8001/embed"

def embed_query(text: str):
    """Embeds a query string using the external TEI server."""
    try:
        # TEI expects a list of inputs
        payload = {"inputs": [text]}
        response = requests.post(
            TEI_EMBEDDING_URL, 
            headers={"Content-Type": "application/json"}, 
            json=payload,
            timeout=5 # Add a timeout to prevent hanging
        )
        response.raise_for_status()
        
        # TEI returns a list of lists (embeddings)
        embeddings = response.json()
        
        if embeddings and len(embeddings) > 0:
            return embeddings[0]
        else:
            print("⚠️ TEI returned empty response")
            return []
            
    except Exception as e:
        print(f"❌ Embedding Error (TEI): {e}")
        return []
    # Format history for prompt
    history_str = ""
    if history:
        for msg in history:
            history_str += f"{msg['role']}: {msg['content']}\n"
            
    try:
        return chain.invoke({"question": user_input, "history": history_str})
    except Exception as e:
        print(f"❌ Router Error: {e}")
        return {"action": "search_injury"} # Default fallback

# -------------------------------------------------------------------
# Router Logic and Prompt
# -------------------------------------------------------------------
ROUTER_TEMPLATE = """당신은 건설 사고 관련 질문을 분류하는 라우터입니다.
사용자의 질문과 대화 이력을 바탕으로 다음 6가지 액션 중 하나를 선택하세요:

1. `search_fatal`: 사망 사고 사례, 중대 재해, 사망자 수 등과 관련된 질문 (새로운 검색이 필요한 경우)
2. `search_injury`: 부상 사고, 아차 사고, 일반적인 사고 사례와 관련된 질문 (새로운 검색이 필요한 경우)
3. `search_sql`: 사고 통계, 발생 현황, 시설물 종류, 공종 분류 등 데이터 집계나 정보 조회 질문 (기존 사고 데이터)
4. `search_site_sql`: **현장(Site)** 관련 통계, 공정률, 공사 규모, 타워크레인 설치 여부 등 현장 현황 조회 질문
5. `search_site_issue`: **현장(Site)** 안전 점검 이슈, 지적 사항, 부적합 사례 등 현장 구체적 문제점 검색 질문
6. `nosearch`: 
   - 인사, 일반적인 대화
   - **이전 대화 내용에 대한 추가 질문이나 상세 설명을 요청하는 경우 (이미 대화 이력에 정보가 있어서 새로운 검색이 불필요한 경우)**
   - 건설 사고와 무관한 질문

대화 이력:
{history}

사용자 질문: {question}

반드시 다음 JSON 형식으로만 응답하세요:
{{
    "action": "search_fatal" | "search_injury" | "search_sql" | "search_site_sql" | "search_site_issue" | "nosearch"
}}
"""

def router_llm(user_input, history=None):
    prompt = PromptTemplate.from_template(ROUTER_TEMPLATE)
    chain = prompt | LLM | JsonOutputParser()
    
    # Format history for prompt
    history_str = ""
    if history:
        for msg in history:
            history_str += f"{msg['role']}: {msg['content']}\n"
            
    try:
        return chain.invoke({"question": user_input, "history": history_str})
    except Exception as e:
        print(f"❌ Router Error: {e}")
        return {"action": "search_injury"} # Default fallback

from utils import SCHEMA_DESCRIPTIONS, SIF_CASE_VECTOR_SCHEMA, SITE_VECTOR_SCHEMA

# -------------------------------------------------------------------
# Query Rewriting & Filter Extraction
# -------------------------------------------------------------------
REWRITE_TEMPLATE = """사용자의 질문을 검색 엔진에 입력하기 좋은 형태로 재작성하고, 필터링 조건을 추출하세요.

[대화 이력]
{history}

[필터 스키마]
아래 키(key)와 예시(examples)를 참고하여 필터를 추출하세요.
{schema}

사용자 질문: {question}

규칙:
1. rewritten_query: 검색 엔진에 입력할 **핵심 키워드 위주**의 문장으로 재작성 (한국어).
   - '찾아줘', '알려줘', '검색해줘', '사례' 같은 불필요한 서술어는 **반드시 제거**하세요.
   - 예: "경기도에서 안전고리 미체결로 인하여 발생한 사망 사고 사례 찾아줘" -> "경기도 안전고리 미체결 사망 사고"
   - 필터로 추출된 항목이라도 검색 정확도를 위해 쿼리에 포함하는 것이 좋습니다.
2. filters: 스키마에 정의된 키에 해당하는 조건이 있을 경우 추출. 없으면 빈 딕셔너리.
   - **중요**: '작업 내용', '기인물', '사고 형태', '공종' 등은 텍스트 의미 기반 검색(Vector Search)이 훨씬 효과적입니다. 
   - 따라서 사용자가 "~~공종에서", "~~지역에서" 처럼 **명시적으로 제한하는 경우**가 아니면, 이들을 필터로 추출하지 말고 **rewritten_query**에만 남겨두세요.
   - **날짜(연도, 월), 지역(Region), 계절** 등 명확한 메타데이터 위주로만 보수적으로 필터를 추출하세요.
   - 예: "흙막이 지보공 작업 중 사망 사고" -> filters: {{}} (모두 검색어로 처리)
   - 예: "2023년 경기도 건설 사고" -> filters: {{"year": 2023, "region": "경기도"}}

반드시 다음 JSON 형식으로 출력하세요:
{{
    "rewritten_query": "재작성된 쿼리",
    "filters": {{ "key": "value", ... }}
}}
"""

def rewrite_query(user_input, history=None, mode="search_injury"):
    prompt = PromptTemplate.from_template(REWRITE_TEMPLATE)
    chain = prompt | LLM | JsonOutputParser()
    
    # Format history
    history_str = ""
    if history:
        # Use only the last few turns to avoid too much noise, e.g., last 4 messages
        recent_history = history[-4:] 
        for msg in recent_history:
            history_str += f"{msg['role']}: {msg['content']}\n"
            
    # Select Schema based on Mode
    if mode == "search_fatal":
        selected_schema = SIF_CASE_VECTOR_SCHEMA
    elif mode == "search_site_issue":
        selected_schema = SITE_VECTOR_SCHEMA
    else:
        # Default to Hybrid Search Schema (SCHEMA_DESCRIPTIONS)
        selected_schema = SCHEMA_DESCRIPTIONS

    # Format schema string
    schema_str = json.dumps(selected_schema, ensure_ascii=False, indent=2)

    try:
        return chain.invoke({
            "question": user_input, 
            "history": history_str,
            "schema": schema_str
        })
    except Exception as e:
        print(f"❌ Rewrite Error: {e}")
        return {"rewritten_query": user_input, "filters": {}}

# -------------------------------------------------------------------
# RAG Answer Generation
# -------------------------------------------------------------------
RAG_TEMPLATE = """당신은 건설 안전 전문가입니다. 
아래 제공된 [검색 결과]와 [대화 이력]을 바탕으로 사용자의 질문에 답변하세요.

[규칙]
1. [검색 결과]에 관련 정보가 있다면 우선적으로 활용하세요.
2. [검색 결과]가 없거나 부족하다면, [대화 이력]의 내용을 참고하여 답변하세요. (예: 사용자가 이전 답변에 대해 추가 질문을 한 경우)
3. 정보가 어디에도 없다면 솔직하게 모른다고 말하고 지어내지 마세요.
4. 답변은 한국어로 작성하고, 핵심 내용을 요약해서 설명하세요.

[검색 결과]
{context}

[대화 이력]
{history}

사용자 질문: {question}

답변:"""

def generate_rag_answer(user_input, search_results, history=None):
    prompt = PromptTemplate.from_template(RAG_TEMPLATE)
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
            elif "content" in res: # Injury
                context_str += f"{i+1}. [부상사고] {res['content']}\n"
    else:
        context_str = "검색 결과 없음."

    # Format history
    history_str = ""
    if history:
        for msg in history:
            history_str += f"{msg['role']}: {msg['content']}\n"

    try:
        answer = chain.invoke({
            "question": user_input,
            "context": context_str,
            "history": history_str
        })
        return {"answer": answer}
    except Exception as e:
        print(f"❌ RAG Generation Error: {e}")
        return {"answer": "답변 생성 중 오류가 발생했습니다."}

# -------------------------------------------------------------------
# NL2SQL Logic
# -------------------------------------------------------------------
SQL_TEMPLATE = """당신은 PostgreSQL 데이터베이스 전문가입니다.
아래 스키마 정보를 참고하여 사용자의 자연어 질문을 SQL 쿼리로 변환하세요.

[스키마 정보]
{schema_info}

[규칙]
1. 오직 SQL 쿼리문만 출력하세요. (마크다운, 설명 제외)
2. SELECT 문만 사용하세요.
3. 쿼리는 세미콜론(;)으로 끝나야 합니다.
4. 컬럼명과 테이블명을 정확히 사용하세요.

사용자 질문: {question}

SQL 쿼리:"""

def natural_language_to_sql(natural_query: str, schema_info: str):
    prompt = PromptTemplate.from_template(SQL_TEMPLATE)
    chain = prompt | LLM | StrOutputParser()
    try:
        sql = chain.invoke({"question": natural_query, "schema_info": schema_info})
        return sql.replace("```sql", "").replace("```", "").strip()
    except Exception as e:
        print(f"❌ NL2SQL Error: {e}")
        return None

# -------------------------------------------------------------------
# SQL Result Summarization
# -------------------------------------------------------------------
SUMMARY_TEMPLATE = """사용자의 질문에 대해 데이터베이스에서 조회한 결과가 있습니다.
이 결과를 바탕으로 사용자가 이해하기 쉽게 자연어로 요약해서 답변하세요.

사용자 질문: {question}
실행된 SQL: {query}
조회 결과:
{results}

답변:"""

def summarize_sql_results(query, results, user_prompt):
    prompt = PromptTemplate.from_template(SUMMARY_TEMPLATE)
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
        print(f"❌ Summary Error: {e}")
        return {"answer": f"오류가 발생했습니다: {str(e)}"}

# -------------------------------------------------------------------
# Title Generation
# -------------------------------------------------------------------
TITLE_TEMPLATE = """사용자의 질문을 보고 3~5단어 이내의 짧은 채팅방 제목으로 요약하세요.
따옴표 없이 제목만 출력하세요.

예시:
Q: 비계 설치 기준이 뭐야?
A: 비계 설치 기준 문의

Q: 작년 사망 사고 통계 보여줘
A: 작년 사망 사고 통계

사용자 질문: {question}

제목:"""

def generate_title(user_input: str):
    prompt = PromptTemplate.from_template(TITLE_TEMPLATE)
    chain = prompt | LLM | StrOutputParser()
    try:
        title = chain.invoke({"question": user_input}).strip().replace('"', '')
        return title
    except Exception as e:
        print(f"❌ Title Generation Error: {e}")
        return None
