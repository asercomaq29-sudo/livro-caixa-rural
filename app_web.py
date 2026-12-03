# -*- coding: utf-8 -*-
"""Interface web — publicação: streamlit run app_web.py"""
from __future__ import annotations

import io
from datetime import datetime

import streamlit as st

from livro_caixa.pipeline import carregar_config, processar, resumo_texto
from livro_caixa.regras import carregar_regras
from livro_caixa.saida import escrever_saida
from livro_caixa.xml_fiscal import itens_de_zip

st.set_page_config(
    page_title="Livro Caixa Rural",
    page_icon="🌾",
    layout="centered",
    initial_sidebar_state="expanded",
)

st.title("Livro Caixa Rural")
st.caption(
    "Triagem do Monitor Fiscal para saber o que solicitar ao cliente. "
    "Arquivos processados só em memória — nada é gravado no servidor."
)

with st.sidebar:
    st.header("Como usar")
    st.markdown(
        """
1. Envie a **planilha** do Monitor Fiscal  
2. (Opcional) envie o(s) **ZIP/XML** das notas  
3. Preencha os dados do **produtor** e endereços  
4. Clique em **Analisar** e baixe o Excel  

**Cores na saída**
- 🟢 Solicitar ao cliente (rural)
- 🟡 Remessa — não solicitar
- 🔴 Despesa pessoal — não solicitar
- 🔵 Frete — verificar tomador
- 🟠 Dúvida — conferência humana
"""
    )
    st.divider()
    st.caption("Ferramenta de triagem, não substitui análise fiscal.")


def lista(s: str) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


st.subheader("1. Arquivos")
planilha = st.file_uploader(
    "Planilha do Monitor Fiscal (.xlsx)",
    type=["xlsx"],
    help="Exportação do Monitor Fiscal com as notas ainda não escrituradas.",
)
xmls = st.file_uploader(
    "XMLs das notas (.zip ou .xml) — opcional, pode enviar vários",
    type=["zip", "xml"],
    accept_multiple_files=True,
    help="Cruzamento de endereço do destinatário (fazenda × residência).",
)

st.subheader("2. Dados do cliente")
c1, c2 = st.columns(2)
nome = c1.text_input("Nome do produtor", placeholder="Como aparece nas notas")
doc = c2.text_input("CPF/CNPJ do produtor", placeholder="Somente números ou formatado")

fazenda = st.text_input(
    "Termos do endereço da propriedade",
    placeholder="FAZENDA PRIMAVERA, ZONA RURAL, BR 365",
    help="Palavras que identificam a fazenda no XML (separe por vírgula).",
)
pessoal = st.text_input(
    "Termos do endereço residencial",
    placeholder="TIPUANA, MORADA DO SOL, CONDOMINIO",
    help="Palavras do endereço pessoal/cidade.",
)
c3, c4 = st.columns(2)
ceps_f = c3.text_input("CEPs da propriedade (opcional)", placeholder="38407180, 38400000")
ceps_p = c4.text_input("CEPs residenciais (opcional)", placeholder="38415468")

debug = st.checkbox("Incluir colunas de endereço do XML no Excel (para conferência)")

analisar = st.button("Analisar", type="primary", use_container_width=True, disabled=planilha is None)

if analisar:
    if planilha is None:
        st.warning("Envie a planilha do Monitor Fiscal.")
        st.stop()

    with st.spinner("Processando notas e XMLs…"):
        try:
            itens: list[tuple[str, bytes]] = []
            for f in xmls or []:
                data = f.getvalue()
                if f.name.lower().endswith(".zip"):
                    itens.extend(itens_de_zip(io.BytesIO(data)))
                else:
                    itens.append((f.name, data))

            cfg = carregar_config(
                None,
                produtor_nome=nome,
                produtor_doc=doc,
                fazenda=lista(fazenda),
                pessoal=lista(pessoal),
                ceps_fazenda=lista(ceps_f),
                ceps_pessoal=lista(ceps_p),
            )
            grupos, rel = processar(
                io.BytesIO(planilha.getvalue()),
                itens or None,
                cfg,
                carregar_regras(),
            )
            buf = io.BytesIO()
            escrever_saida(grupos, buf, debug_endereco=debug)
            buf.seek(0)
        except (ValueError, OSError, KeyError) as e:
            st.error(f"Falha na análise: {e}")
            st.stop()

    st.success("Análise concluída.")
    st.subheader("Resumo")
    cols = st.columns(5)
    ordem = ["VERDE", "AMARELO", "VERMELHO", "AZUL", "LARANJA"]
    labels = {
        "VERDE": "Solicitar",
        "AMARELO": "Remessa",
        "VERMELHO": "Pessoal",
        "AZUL": "Frete",
        "LARANJA": "Dúvida",
    }
    por = rel.get("por_classificacao") or {}
    for col, k in zip(cols, ordem):
        col.metric(labels[k], por.get(k, 0))

    nome_saida = f"livro_caixa_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    st.download_button(
        "Baixar Excel classificado",
        data=buf.getvalue(),
        file_name=nome_saida,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
        use_container_width=True,
    )

    with st.expander("Detalhes do processamento"):
        st.code(resumo_texto(rel), language=None)
