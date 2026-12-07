# -*- coding: utf-8 -*-
"""Interface web principal."""
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="Análise - Monitor de Consulta",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stSidebar"], [data-testid="stAppHeader"], [data-testid="stAppToolbar"],
header, .stAppHeader, .stAppToolbar, footer { display: none !important; height: 0 !important; min-height: 0 !important; }
html, body, [data-testid="stAppViewContainer"] { margin: 0 !important; padding: 0 !important; background: #f2f5f2; }
[data-testid="stMain"], [data-testid="stMainBlockContainer"] {
  padding: 0 !important;
  max-width: none !important;
}
[data-testid="block-container"], .block-container, [data-testid="stVerticalBlock"] {
  padding: 0 !important;
  margin: 0 !important;
  gap: 0 !important;
}
.main, [data-testid="stMain"] { height: 100vh; }
iframe { display: block; border: 0; }
</style>
""",
    unsafe_allow_html=True,
)

html_path = Path(__file__).with_name("index.html")
html = html_path.read_text(encoding="utf-8")
components.html(html, height=1500, scrolling=True)
