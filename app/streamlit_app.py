"""
Streamlit chat UI — a thin client over core.agent.run_agent_turn().
Run with: streamlit run app/streamlit_app.py
"""

import sys
import uuid
from pathlib import Path

# Streamlit always runs this file directly, so the project root needs to
# be added to sys.path manually for `core`, `persistence`, etc. to resolve.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st

from core.agent import run_agent_turn
from persistence.database import init_db

st.set_page_config(page_title="Support Agent", page_icon="💬")
init_db()

if "user_id" not in st.session_state:
    st.session_state.user_id = f"user-{uuid.uuid4().hex[:8]}"
if "messages" not in st.session_state:
    st.session_state.messages = []

st.title("💬 Support Agent")
st.caption(f"Signed in as `{st.session_state.user_id}`")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("How can we help you today?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            reply = run_agent_turn(user_id=st.session_state.user_id, message=prompt)
        st.markdown(reply)

    st.session_state.messages.append({"role": "assistant", "content": reply})
