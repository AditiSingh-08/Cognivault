"""Design tokens and CSS."""
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;700&display=swap');
:root{--bg:#0A0E1A;--panel:#121828;--panel2:#182036;--line:rgba(148,163,220,.15);
--violet:#8B7CF6;--blue:#4DA3FF;--text:#E8EBF4;--muted:#8E97B2;--ok:#5FD3A6;--bad:#F27F8D;}
html,body,.stApp{font-family:'Inter',sans-serif;color:var(--text);}
.stApp{background:radial-gradient(900px 420px at 12% -8%,rgba(77,163,255,.10),transparent 70%),
 radial-gradient(800px 420px at 92% 0%,rgba(139,124,246,.10),transparent 70%),var(--bg);}
header[data-testid="stHeader"]{background:transparent;height:0;}
#MainMenu,footer,[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"]{display:none;}
.block-container{max-width:1180px;padding:1.4rem 1.6rem 7rem;}
h1,h2,h3,h4{font-family:'Space Grotesk',sans-serif!important;letter-spacing:-.02em;}
.brand{font-family:'Space Grotesk',sans-serif;font-weight:700;font-size:1.35rem;white-space:nowrap;}
.brand em{font-style:normal;color:var(--blue);}
.brand small{display:block;font-family:'Inter',sans-serif;font-weight:400;font-size:.72rem;color:var(--muted);}
.status{display:flex;justify-content:flex-end;align-items:center;gap:8px;font-size:.78rem;color:var(--muted);}
.status i{width:7px;height:7px;border-radius:50%;background:var(--ok);}
.status.off i{background:var(--bad);}
.rule{height:1px;background:linear-gradient(90deg,transparent,var(--line),transparent);margin:.2rem 0 1.4rem;}
.st-key-nav [data-testid="stHorizontalBlock"]{flex-wrap:nowrap;gap:.3rem;background:var(--panel);
 border:1px solid var(--line);border-radius:14px;padding:4px;}
.st-key-nav [data-testid="stColumn"]{min-width:0!important;}
.st-key-nav button{border:none!important;background:transparent;}
.st-key-nav button[kind="primary"]{background:var(--panel2)!important;color:var(--text)!important;
 box-shadow:inset 0 -2px 0 var(--blue);}
.stButton>button{border-radius:11px;border:1px solid var(--line);background:var(--panel);
 color:var(--text);transition:border-color .2s,transform .2s,background .2s;}
.stButton>button:hover:not(:disabled){border-color:var(--blue);color:var(--text);transform:translateY(-1px);}
.stButton>button[kind="primary"]{background:linear-gradient(120deg,#7466E8,#3D8BE8);color:#fff;border:none;font-weight:600;}
.hero h1{font-size:clamp(2.1rem,5vw,3.5rem);line-height:1.06;margin:0 0 .9rem;padding:0;}
.hero h1 span{background:linear-gradient(100deg,var(--blue),var(--violet));-webkit-background-clip:text;
 -webkit-text-fill-color:transparent;}
.hero p{color:var(--muted);font-size:1.05rem;max-width:34rem;line-height:1.6;}
.eyebrow{color:var(--blue);font-size:.82rem;font-weight:600;margin-bottom:.7rem;}
.muted{color:var(--muted);font-size:.86rem;line-height:1.55;}
[class*="st-key-panel_"]{background:rgba(18,24,40,.82);border:1px solid var(--line);border-radius:18px;padding:1.2rem 1.3rem;}
[class*="st-key-panel_"] .empty{margin-bottom:1rem;}
.strip{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));border-top:1px solid var(--line);
 border-bottom:1px solid var(--line);margin:1.6rem 0;}
.strip div{padding:1rem 1.1rem;}
.strip b{display:block;font:700 1.7rem 'Space Grotesk',sans-serif;}
.strip span{color:var(--muted);font-size:.78rem;}
.doc{display:grid;grid-template-columns:1fr auto;gap:2px 12px;padding:.75rem 0;border-bottom:1px solid var(--line);}
.doc b{font-weight:500;overflow-wrap:anywhere;}
.doc em{font-style:normal;color:var(--ok);font-size:.78rem;}
.doc span{grid-column:1/-1;color:var(--muted);font-size:.78rem;}
.empty{border:1px dashed var(--line);border-radius:16px;padding:1.6rem;text-align:center;color:var(--muted);}
.empty b{display:block;color:var(--text);font-family:'Space Grotesk',sans-serif;font-size:1.1rem;margin-bottom:.3rem;}
.banner{border:1px solid rgba(242,190,92,.5);background:rgba(242,190,92,.09);color:#F2CE86;
 border-radius:12px;padding:.65rem .9rem;font-size:.86rem;margin-bottom:.8rem;}
.question{border-left:2px solid var(--blue);padding:.1rem 0 .1rem .9rem;margin:1.5rem 0 .7rem;
 font:500 1.12rem 'Space Grotesk',sans-serif;overflow-wrap:anywhere;white-space:pre-wrap;}
.question small{display:block;font:400 .74rem 'Inter',sans-serif;color:var(--muted);}
[class*="st-key-answer_"]{background:var(--panel);border:1px solid var(--line);border-radius:16px;
 padding:1.1rem 1.3rem;overflow-wrap:anywhere;}
[class*="st-key-answer_"] pre,[class*="st-key-answer_"] table{max-width:100%;overflow-x:auto;}
.evidence-label{color:var(--muted);font-size:.78rem;margin:.8rem 0 .1rem;}
[data-testid="stExpander"] details{border:1px solid var(--line);border-radius:12px;background:transparent;}
[data-testid="stFileUploader"] section{border:1px dashed rgba(77,163,255,.55);border-radius:14px;background:var(--panel2);}
[data-testid="stPlotlyChart"]{border:1px solid var(--line);border-radius:18px;overflow:hidden;
 background:radial-gradient(circle at 50% 50%,rgba(77,163,255,.07),transparent 65%),var(--panel);}
[data-testid="stBottomBlockContainer"]{background:var(--bg);max-width:1180px;}
[data-testid="stChatInput"] textarea:focus-visible{outline:none!important;}
:focus-visible:not(textarea){outline:2px solid var(--blue)!important;outline-offset:2px;}
@media (max-width:640px){
 .block-container{padding:1rem .8rem 7rem;}
 .status{justify-content:flex-start;}
 .st-key-assistant>[data-testid="stLayoutWrapper"]>[data-testid="stHorizontalBlock"]>[data-testid="stColumn"]:first-child{order:2;}
 .st-key-nav button p{font-size:.8rem;}
 .stButton>button{min-height:44px;}
 [class*="st-key-panel_"],[class*="st-key-answer_"]{padding:.9rem;}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important;}}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)
