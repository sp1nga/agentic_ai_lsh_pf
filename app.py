import streamlit as st
import uuid
import os
from dotenv import load_dotenv
from datetime import datetime

# Load environment variables
load_dotenv()

# Import Agent Graph
from agent_graph import agent_graph

from database import (
    load_chat_history,
    save_chat,
    create_user,
    authenticate_user,
    create_task,
    get_user_tasks,
    update_task_title,
    delete_task
)

# -------------------------------------------------------------------
# Streamlit Config
# -------------------------------------------------------------------
st.set_page_config(page_title="건설사고 통합 챗봇", page_icon="👷", layout="wide")

# -------------------------------------------------------------------
# Session State Initialization
# -------------------------------------------------------------------
if "user" not in st.session_state:
    st.session_state.user = None
if "current_tid" not in st.session_state:
    st.session_state.current_tid = None
if "messages" not in st.session_state:
    st.session_state.messages = []

# -------------------------------------------------------------------
# Authentication UI
# -------------------------------------------------------------------
if not st.session_state.user:
    st.title("👷 건설사고 통합 챗봇 - 로그인")
    
    tab1, tab2 = st.tabs(["로그인", "회원가입"])
    
    with tab1:
        with st.form("login_form"):
            uid = st.text_input("아이디")
            password = st.text_input("비밀번호", type="password")
            submit = st.form_submit_button("로그인")
            
            if submit:
                user = authenticate_user(uid, password)
                if user:
                    st.session_state.user = user
                    st.success("로그인 성공!")
                    st.rerun()
                else:
                    st.error("아이디 또는 비밀번호가 잘못되었습니다.")
    
    with tab2:
        with st.form("signup_form"):
            new_uid = st.text_input("아이디")
            new_email = st.text_input("이메일")
            new_password = st.text_input("비밀번호", type="password")
            submit = st.form_submit_button("회원가입")
            
            if submit:
                if create_user(new_uid, new_email, new_password):
                    st.success("회원가입 성공! 로그인해주세요.")
                else:
                    st.error("회원가입 실패 (이미 존재하는 아이디일 수 있습니다).")
    
    st.stop() # Stop execution if not logged in

# -------------------------------------------------------------------
# Main App (Logged In)
# -------------------------------------------------------------------
# -------------------------------------------------------------------
# Main App (Logged In)
# -------------------------------------------------------------------
st.title("👷 건설사고 통합 RAG/SQL 챗봇 (LangGraph Agent)")

# Sidebar
with st.sidebar:
    st.write(f"환영합니다, **{st.session_state.user['uid']}**님!")
    if st.button("로그아웃"):
        st.session_state.user = None
        st.session_state.current_tid = None
        st.session_state.messages = []
        st.rerun()
        
    st.markdown("---")
    
    # New Chat Button
    if st.button("+ 새 채팅 시작", use_container_width=True):
        tid, title = create_task(st.session_state.user['uid'])
        if tid:
            st.session_state.current_tid = tid
            st.session_state.messages = [] # Clear local messages for new chat
            st.rerun()
            
    st.markdown("### 🗂️ 채팅 목록")
    
    # Load User Tasks
    tasks = get_user_tasks(st.session_state.user['uid'])
    # Sort by created_at desc
    tasks.sort(key=lambda x: x.get('created_at', ''), reverse=True)
    
    for task in tasks:
        col1, col2 = st.columns([0.8, 0.2])
        with col1:
            if st.button(f"{task.get('title', 'No Title')}", key=f"load_{task['tid']}", use_container_width=True):
                st.session_state.current_tid = task['tid']
                # Load history for this task
                history = load_chat_history(task['tid'], max_turns=100) # Load all history
                st.session_state.messages = history
                st.rerun()
        with col2:
            if st.button("🗑️", key=f"del_{task['tid']}", help="채팅 삭제"):
                if delete_task(task['tid']):
                    if st.session_state.current_tid == task['tid']:
                        st.session_state.current_tid = None
                        st.session_state.messages = []
                    st.success("삭제됨")
                    st.rerun()

    st.markdown("---")
    
    # Schema Guideline
    with st.expander("📊 통계 검색 가이드 (Schema)"):
        from utils import SCHEMA_DESCRIPTIONS
        st.caption("다음 항목들을 포함하여 질문하면 더 정확한 통계를 얻을 수 있습니다.")
        
        for field, desc in SCHEMA_DESCRIPTIONS.items():
            st.markdown(f"**📌 {desc['korean_main']}**")
            if desc.get('korean_synonyms'):
                st.caption(f"동의어: {', '.join(desc['korean_synonyms'][:3])} 등")
            st.markdown("---")

# Ensure a task is selected or create one if none exists (optional, or force user to click new chat)
if not st.session_state.current_tid:
    st.info("👈 왼쪽 사이드바에서 '새 채팅 시작'을 클릭하거나 이전 채팅을 선택해주세요.")
    st.stop()

st.caption(f"Current Session: `{st.session_state.current_tid}`")


# -------------------------------------------------------------------
# Chat Interface
# -------------------------------------------------------------------
# Display chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# User Input
# Mode Selection
# Mode Selection
# CSS to fix the radio button below the chat input
st.markdown("""
    <style>
    /* Shift the chat input container up to make space for the radio buttons */
    [data-testid="stChatInput"] {
        transform: translateY(-50px) !important;
    }
    
    /* Position the radio buttons at the very bottom */
    .stRadio {
        position: fixed;
        bottom: 10px;
        left: 50%;
        transform: translateX(-50%);
        z-index: 1000;
        background-color: rgba(14, 17, 23, 0.95); /* Dark theme background */
        padding: 5px 15px;
        border-radius: 15px;
        border: 1px solid #4F4F4F;
        box-shadow: 0 4px 6px rgba(0,0,0,0.3);
    }
    </style>
    """, unsafe_allow_html=True)

mode_options = ["자동(Auto)", "건설안전사고-통계", "건설안전사고-사례", "고위험군사망사고-사례", "현장점검-통계", "현장점검-이슈"]
selected_mode_display = st.radio(
    "모드 선택", 
    mode_options, 
    horizontal=True, 
    label_visibility="collapsed"
)

# Map display name to internal mode
mode_map = {
    "자동(Auto)": "auto",
    "건설안전사고-통계": "search_sql",
    "건설안전사고-사례": "search_injury",
    "고위험군사망사고-사례": "search_fatal",
    "현장점검-통계": "search_site_sql",
    "현장점검-이슈": "search_site_issue"
}
selected_mode = mode_map[selected_mode_display]

if prompt := st.chat_input("질문을 입력하세요..."):
    # 1. Display User Message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 2. Process with Agent Graph
    with st.chat_message("assistant"):
        with st.spinner("Agent가 생각 중입니다..."):
            # Load History for Context
            history = load_chat_history(st.session_state.current_tid)
            
            # Invoke Graph
            inputs = {"question": prompt, "history": history, "mode": selected_mode}
            try:
                result = agent_graph.invoke(inputs)
                
                response_text = result.get("answer", "죄송합니다. 답변을 생성할 수 없습니다.")
                action = result.get("action", "unknown")
                
                # Display Answer
                st.markdown(response_text)
                
                # Optional: Show details based on action
                if action == "search_sql":
                    with st.expander("🔍 실행된 SQL 쿼리"):
                        st.code(result.get("sql_query"), language="sql")
                        st.write("결과:", result.get("sql_results"))
                        
                elif action in ["search_fatal", "search_injury", "search_site_issue"]:
                    with st.expander("🔍 참고한 검색 결과"):
                        search_results = result.get("search_results", [])
                        for r in search_results:
                            if "accident_detail" in r: # SIF
                                st.markdown(f"- **{r['year']}년 {r['month']}월**: {r['accident_detail'][:100]}...")
                            elif "issue_text" in r: # Site Issue
                                st.markdown(f"- **[현장: {r.get('site_name', 'Unknown')}]** {r['issue_text'][:100]}...")
                            elif "content" in r: # Injury
                                st.markdown(f"- {r['content'][:100]}...")
                                
                # Save to Session State & DB
                st.session_state.messages.append({"role": "assistant", "content": response_text})
                save_chat(st.session_state.current_tid, "user", prompt)
                save_chat(st.session_state.current_tid, "assistant", response_text)

                # Auto-generate title for new chats (if only 2 messages exist: user + assistant)
                if len(st.session_state.messages) == 2:
                    # Use first 20 chars of user prompt as title
                    new_title = prompt[:20] + "..." if len(prompt) > 20 else prompt
                    update_task_title(st.session_state.current_tid, new_title)
                    st.toast(f"채팅방 제목이 '{new_title}'(으)로 변경되었습니다.")
                    st.rerun()
                    
            except Exception as e:
                import traceback
                st.error(f"Agent Error: {repr(e)}")
                with st.expander("Error Details"):
                    st.code(traceback.format_exc())
