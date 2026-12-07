# -*- coding: utf-8 -*-
"""Interface web (Streamlit):  streamlit run app_web.py"""
import io
import tempfile
from pathlib import Path

import streamlit as st

from livro_caixa.pipeline import carregar_config, processar, resumo_texto
from livro_caixa.regras import carregar_regras
from livro_caixa.saida import escrever_saida
from livro_caixa.xml_fiscal import itens_de_zip

st.set_page_config(page_title="Livro Caixa Rural", page_icon="🌾", layout="centered")
st.title("🌾 Livro Caixa Rural – Triagem do Monitor Fiscal")
st.caption("Os arquivos são processados em memória e não ficam gravados no servidor.")


def lista(s: str) -> list[str]:
    return [x.strip() for x in s.split(",") if x.strip()]


planilha = st.file_uploader("1. Planilha do Monitor Fiscal (.xlsx)", type=["xlsx"])
xmls = st.file_uploader("2. XMLs das notas (.zip ou .xml) – opcional", type=["zip", "xml"], accept_multiple_files=True)

with st.expander("3. Dados do cliente", expanded=True):
    c1, c2 = st.columns(2)
    nome = c1.text_input("Nome do produtor")
    doc = c2.text_input("CPF/CNPJ do produtor")
    fazenda = st.text_input("Termos do endereço da propriedade (separe por vírgula)", placeholder="FAZENDA PRIMAVERA, ZONA RURAL")
    pessoal = st.text_input("Termos do endereço residencial (separe por vírgula)", placeholder="RUA TAL, CONDOMINIO X")
    ceps_f = st.text_input("CEPs da propriedade (opcional)")
    ceps_p = st.text_input("CEPs residenciais (opcional)")
    debug = st.checkbox("Incluir colunas de endereço do XML (conferência)")

if st.button("Analisar", type="primary", disabled=planilha is None):
    try:
        itens = []
        for f in xmls or []:
            itens += itens_de_zip(io.BytesIO(f.getvalue())) if f.name.lower().endswith(".zip") else [(f.name, f.getvalue())]
        cfg = carregar_config(None, produtor_nome=nome, produtor_doc=doc, fazenda=lista(fazenda), pessoal=lista(pessoal),
                              ceps_fazenda=lista(ceps_f), ceps_pessoal=lista(ceps_p))
        grupos, rel = processar(io.BytesIO(planilha.getvalue()), itens or None, cfg, carregar_regras())
        buf = io.BytesIO()
        escrever_saida(grupos, buf, debug)
    except (ValueError, OSError) as e:
        st.error(str(e))
    else:
        cols = st.columns(5)
        for col, (k, v) in zip(cols, rel["por_classificacao"].items()):
            col.metric(k.title(), v)
        st.download_button("⬇️ Baixar Excel", buf.getvalue(), file_name="livro_caixa_analise.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.code(resumo_texto(rel))
