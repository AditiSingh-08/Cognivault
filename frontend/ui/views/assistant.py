"""AI Research Assistant."""
import streamlit as st

from .. import api
from .. import components as ui
from .. import state

SUGGESTIONS = [
    "Give me a quick summary of this document.",
    "What are the most important points?",
    "Find specific information for me.",
    "Explain this document in simple words.",
]


def _threads():
    with st.container(key="panel_threads"):
        ui.document_selector()
        st.button("＋ New chat", type="primary", width="stretch", on_click=state.new_chat)
        st.markdown("**Recent chats**")
        used = [(c, v) for c, v in st.session_state.chats.items() if v["messages"]]
        if not used:
            st.caption("Your conversations will appear here.")
        for cid, chat in reversed(used):
            active = cid == st.session_state.current
            st.button(f"{'▸ ' if active else ''}{chat['title']}", key=f"chat_{cid}", width="stretch",
                      on_click=state.switch_chat, args=(cid,))
        if state.current_chat()["messages"]:
            st.button("Clear this chat", width="stretch", on_click=state.clear_chat)
    with st.expander("Add another PDF"):
        ui.uploader()
    with st.expander("Settings & about"):
        st.write("Cognivault answers questions using the PDFs stored in your backend "
                 "and shows the pages it used.")
        st.caption(f"API: {api.API_URL} · Powered by Gemini")


def _answer(chat):
    """The chat ends with an unanswered question: ask the backend."""
    question = chat["messages"][-1]
    question["document"] = st.session_state.selected_document
    with st.spinner("Reading your documents and gathering evidence…"):
        data, err = api.ask_question(question["content"], question["document"])
    if err:
        chat["messages"].append({"role": "assistant", "content": err, "error": True})
    else:
        chat["messages"].append({"role": "assistant", "content": data["answer"],
                                 "sources": data["sources"]})
    st.rerun()


def _conversation():
    chat = state.current_chat()
    messages = chat["messages"]
    if not messages:
        st.markdown("## What would you like to find out?")
        ui.html_block('<div class="muted">Type a question below, or start with one of these.</div>')
        for i, prompt in enumerate(SUGGESTIONS):
            st.button(prompt, key=f"suggest_{i}", width="stretch",
                      on_click=state.ask_from_anywhere, args=(prompt,))
        return
    last_question = ""
    for index, msg in enumerate(messages):
        if msg["role"] == "user":
            last_question = msg["content"]
            scope = msg.get("document") or "all stored documents"
            ui.html_block(f'<div class="question"><small>Asked about {ui.esc(scope)}</small>'
                          f'{ui.esc(last_question)}</div>')
        elif msg.get("error"):
            st.error(msg["content"])
        else:
            with st.container(key=f"answer_{st.session_state.current}_{index}"):
                st.markdown(msg["content"])
            ui.evidence(msg.get("sources"), last_question, chat)
    if messages[-1]["role"] == "user":
        _answer(chat)
    elif messages[-1].get("error") and st.button("Retry last question"):
        messages.pop()  # drop the error; the question is answered again
        st.rerun()


def render():
    typed = st.chat_input("Ask a question about your documents…")
    question = st.session_state.pending or typed
    st.session_state.pending = None
    state.sync_selection()
    if question and question.strip():
        state.add_question(question.strip())
        st.rerun()

    with st.container(key="assistant"):
        side, main = st.columns([3, 8], gap="large")
        with side:
            _threads()
        with main:
            _conversation()
