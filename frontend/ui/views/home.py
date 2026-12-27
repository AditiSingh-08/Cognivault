"""Knowledge Home."""
import streamlit as st

from .. import components as ui
from .. import state

ACTIONS = [
    ("Summarise", "Give me a quick summary of this document."),
    ("Key points", "What are the most important points?"),
    ("Plain English", "Explain this document in simple words."),
]


def render():
    left, right = st.columns([6, 5], gap="large")
    with left:
        ui.html_block(
            '<div class="hero"><div class="eyebrow">Document intelligence</div>'
            '<h1>Your knowledge,<br><span>connected.</span></h1>'
            '<p>Add your PDFs, question them in plain language, and trace every answer back to '
            'the file and page it came from.</p></div>')
        a, b = st.columns(2)
        a.button("Ask the Assistant", type="primary", width="stretch",
                 on_click=state.go, args=("assistant",))
        b.button("Open the Explorer", width="stretch", on_click=state.go, args=("explorer",))
    with right, st.container(key="panel_upload"):
        st.markdown("#### Add to your vault")
        ui.html_block('<div class="muted">Drop in a PDF, then process it.</div>')
        ui.uploader()

    totals = state.totals()
    ui.stat_strip([("Documents this session", len(st.session_state.docs)),
                   ("Pages", totals["total_pages"]), ("Chunks", totals["total_chunks"]),
                   ("Stored vectors", totals["total_vectors"])])

    docs, actions = st.columns([6, 5], gap="large")
    with docs:
        st.markdown("#### Recently uploaded")
        if st.session_state.docs:
            ui.document_list()
        else:
            ui.empty("Your vault is quiet", "Uploads from this session appear here with their "
                     "processing figures. PDFs from earlier sessions may still be searchable.")
    with actions:
        st.markdown("#### Start exploring")
        ui.document_selector()
        for i, (label, prompt) in enumerate(ACTIONS):
            st.button(f"{label} →", key=f"action_{i}", width="stretch",
                      on_click=state.ask_from_anywhere, args=(prompt,),
                      disabled=not st.session_state.docs, help=prompt)
        if not st.session_state.docs:
            st.caption("Quick actions unlock after your first upload.")
