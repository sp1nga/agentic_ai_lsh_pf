from typing import TypedDict, Annotated, List, Union
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage
import operator

from llm import (
    router_llm,
    rewrite_query,
    generate_rag_answer,
    natural_language_to_sql,
    summarize_sql_results,
    embed_query
)
from database import (
    run_sif_vector_search,
    run_hybrid_vector_search,
    run_site_vector_search,
    execute_sql_query,
    get_inspector
)
from utils import generate_schema_for_llm, SCHEMA_DESCRIPTIONS, SITE_SQL_SCHEMA

# -------------------------------------------------------------------
# State Definition
# -------------------------------------------------------------------
class AgentState(TypedDict):
    question: str
    history: List[dict]
    mode: str # "auto", "search_sql", "search_injury", "search_fatal"
    action: str
    rewritten_query: str
    search_results: List[dict]
    sql_query: str
    sql_results: Union[List[dict], str] # List of rows or error string
    answer: str

# -------------------------------------------------------------------
# Nodes
# -------------------------------------------------------------------
def router_node(state: AgentState):
    """Decides the next action based on user input and mode scope."""
    from datetime import datetime
    print(f"--- ROUTER NODE [{datetime.now().strftime('%H:%M:%S')}] ---")
    question = state["question"]
    history = state.get("history", [])
    mode = state.get("mode", "auto")
    
    # 1. Always check with LLM first to see if it's just conversation
    result = router_llm(question, history)
    llm_action = result.get("action", "search_injury")
    print(f"LLM Suggested Action: {llm_action}")

    # 2. If LLM says 'nosearch' (conversation), respect it regardless of mode
    if llm_action == "nosearch":
        print("Action: nosearch (Conversation)")
        return {"action": "nosearch"}

    # 3. If search is needed, check Mode
    if mode == "auto":
        print(f"Action: {llm_action} (Auto)")
        return {"action": llm_action}
    
    # 4. If Manual Mode is set, override the search type
    elif mode == "search_sql":
        print("Action: search_sql (Manual Override)")
        return {"action": "search_sql"}
    elif mode == "search_injury":
        print("Action: search_injury (Manual Override)")
        return {"action": "search_injury"}
    elif mode == "search_fatal":
        print("Action: search_fatal (Manual Override)")
        return {"action": "search_fatal"}
    elif mode == "search_site_sql":
        print("Action: search_site_sql (Manual Override)")
        return {"action": "search_site_sql"}
    elif mode == "search_site_issue":
        print("Action: search_site_issue (Manual Override)")
        return {"action": "search_site_issue"}
    
    # Fallback
    return {"action": llm_action}

def sql_generator_node(state: AgentState):
    """Generates SQL query from natural language."""
    print("--- SQL GENERATOR NODE ---")
    question = state["question"]
    
    inspector = get_inspector()
    
    # Select Schema based on Action
    action = state.get("action", "search_sql")
    if action == "search_site_sql":
        schema_info = generate_schema_for_llm("site_sql", inspector, SITE_SQL_SCHEMA)
    else:
        schema_info = generate_schema_for_llm("accident_sql", inspector, SCHEMA_DESCRIPTIONS)
    
    sql = natural_language_to_sql(question, schema_info)
    print(f"Generated SQL: {sql}")
    return {"sql_query": sql}

def sql_executor_node(state: AgentState):
    """Executes the generated SQL query."""
    print("--- SQL EXECUTOR NODE ---")
    sql = state["sql_query"]
    
    if not sql:
        return {"sql_results": "SQL generation failed."}
        
    results = execute_sql_query(sql)
    if results is None:
        return {"sql_results": "SQL execution failed."}
        
    return {"sql_results": results}

def rag_search_node(state: AgentState):
    """Performs vector search (SIF or Hybrid)."""
    print("--- RAG SEARCH NODE ---")
    question = state["question"]
    action = state["action"]
    history = state.get("history", [])
    
    rewrite_result = rewrite_query(question, history, mode=action)
    
    if isinstance(rewrite_result, dict):
        rewritten = rewrite_result.get("rewritten_query", question)
        filters = rewrite_result.get("filters", {})
    else:
        rewritten = rewrite_result
        filters = {}
        
    print(f"Rewritten Query: {rewritten}")
    print(f"Extracted Filters: {filters}")
    
    query_vec = embed_query(rewritten)
    
    results = []
    if action == "search_fatal":
        results = run_sif_vector_search(query_vec, top_k=5, filters=filters)
    elif action == "search_site_issue":
        results = run_site_vector_search(query_vec, top_k=5, filters=filters)
    else:
        results = run_hybrid_vector_search(rewritten, query_vec, top_k=5, filters=filters)
    
    print(f"🔍 Search Results Found: {len(results)}")
    if results:
        print(f"🔍 First Result: {str(results[0])[:200]}...")
        
    return {"rewritten_query": rewritten, "search_results": results}

def answer_generator_node(state: AgentState):
    """Generates the final answer."""
    print("--- ANSWER GENERATOR NODE ---")
    question = state["question"]
    action = state["action"]
    history = state.get("history", [])
    
    
    if action == "search_sql" or action == "search_site_sql":
        sql = state.get("sql_query")
        results = state.get("sql_results")
        
        if isinstance(results, str) and ("failed" in results or "Error" in results):
             return {"answer": f"죄송합니다. 데이터 조회 중 오류가 발생했습니다. ({results})"}
             
        summary = summarize_sql_results(sql, results, question)
        return {"answer": summary.get("answer", "결과를 요약할 수 없습니다.")}
        
    elif action == "nosearch":
        rag_response = generate_rag_answer(question, None, history)
        return {"answer": rag_response.get("answer", "죄송합니다. 답변을 생성할 수 없습니다.")}
        
    else: # search_fatal or search_injury
        results = state.get("search_results", [])
        rag_response = generate_rag_answer(question, results, history)
        return {"answer": rag_response.get("answer", "관련된 사고 사례를 찾을 수 없습니다.")}

# -------------------------------------------------------------------
# Graph Definition
# -------------------------------------------------------------------
workflow = StateGraph(AgentState)

# Add Nodes
workflow.add_node("router", router_node)
workflow.add_node("sql_generator", sql_generator_node)
workflow.add_node("sql_executor", sql_executor_node)
workflow.add_node("rag_search", rag_search_node)
workflow.add_node("answer_generator", answer_generator_node)

# Set Entry Point
workflow.set_entry_point("router")

# Add Edges
def route_decision(state: AgentState):
    action = state["action"]
    if action == "search_sql" or action == "search_site_sql":
        return "sql_generator"
    elif action == "nosearch":
        return "answer_generator"
    else: # search_fatal, search_injury
        return "rag_search"

workflow.add_conditional_edges(
    "router",
    route_decision,
    {
        "sql_generator": "sql_generator",
        "rag_search": "rag_search",
        "answer_generator": "answer_generator"
    }
)

workflow.add_edge("sql_generator", "sql_executor")
workflow.add_edge("sql_executor", "answer_generator")
workflow.add_edge("rag_search", "answer_generator")
workflow.add_edge("answer_generator", END)

# Compile
agent_graph = workflow.compile()
