"""Session state: navigation, conversations, documents."""
import uuid

import streamlit as st


def init():
    ss = st.session_state
    defaults = {"section": "home", "chats": {}, "docs": [], "hashes": {}, "pending": None,
                "last_upload": None, "backend": None, "selected_document": None,
                "graph_node": None}
    for key, value in defaults.items():
        ss.setdefault(key, value)
    if ss.get("current") not in ss.chats:
        new_chat()


def go(section):
    st.session_state.section = section


def _prune_empty(keep=None):
    chats = st.session_state.chats
    for cid in [c for c, v in chats.items() if not v["messages"] and c != keep]:
        del chats[cid]


def new_chat():
    _prune_empty()
    cid = uuid.uuid4().hex[:8]
    st.session_state.chats[cid] = {"title": "New chat", "messages": []}
    st.session_state.current = cid
    st.session_state.pending = None


def switch_chat(cid):
    if cid in st.session_state.chats:
        _prune_empty(keep=cid)
        st.session_state.current = cid
        st.session_state.pending = None


def current_chat():
    return st.session_state.chats[st.session_state.current]


def clear_chat():
    chat = current_chat()
    chat["messages"] = []
    chat["title"] = "New chat"
    st.session_state.pending = None


def add_question(text):
    chat = current_chat()
    if not chat["messages"]:
        chat["title"] = text[:28] + ("…" if len(text) > 28 else "")
    chat["messages"].append({"role": "user", "content": text,
                             "document": st.session_state.selected_document})


def ask_from_anywhere(prompt):
    """Quick action: open the assistant and send this prompt."""
    st.session_state.pending = prompt
    go("assistant")


def document_names():
    return list(dict.fromkeys(d["filename"] for d in st.session_state.docs))


def add_document(digest, data):
    ss = st.session_state
    ss.hashes[digest] = data["filename"]
    ss.last_upload = data
    ss.docs.append(data)


def sync_selection():
    """Keep the chosen document valid; default to the latest upload."""
    names = document_names()
    if st.session_state.selected_document not in names:
        st.session_state.selected_document = names[-1] if names else None


def totals():
    """Sums over this session's uploads. None when the backend sent no such figure."""
    out = {}
    for key in ("total_pages", "total_chunks", "total_vectors"):
        values = [d[key] for d in st.session_state.docs if isinstance(d.get(key), (int, float))]
        out[key] = sum(values) if values else None
    return out
