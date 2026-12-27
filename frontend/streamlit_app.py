"""Cognivault - Your knowledge, connected.  Run: streamlit run streamlit_app.py"""
import streamlit as st

from ui import components, state, styles
from ui.views import assistant, explorer, home

st.set_page_config(page_title="Cognivault", page_icon="💠", layout="wide",
                   initial_sidebar_state="collapsed")

state.init()
styles.inject()
components.header()

VIEWS = {"home": home, "explorer": explorer, "assistant": assistant}
VIEWS[st.session_state.section].render()
