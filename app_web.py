# -*- coding: utf-8 -*-
"""Interface web — streamlit run app_web.py"""
from __future__ import annotations

import io
import time
from datetime import datetime

import streamlit as st

from livro_caixa.pipeline import carregar_config, processar, resumo_texto
from livro_caixa.regras import carregar_regras
from livro_caixa.saida import escrever_saida
from livro_caixa.xml_fiscal import itens_de_zip

st.set_page_config(
    page_title="Livro Caixa Rural",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

ORDEM = ["VERDE", "AMARELO", "VERMELHO", "AZUL", "LARANJA"]
LABELS = {
    "VERDE": ("Solicitar", "🟢"),
    "AMARELO": ("Remessa", "🟡"),
    "VERMELHO": ("Pessoal", "🔴"),
    "AZUL": ("Frete", "🔵"),
    "LARANJA": ("Dúvida", "🟠"),
}


@st.cache_resource(show_spinner=False)
def _regras():
    """Carrega regras uma vez por processo (não a cada clique)."""
    return carregar_regras()


def lista(s: str) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def _fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 ** 2:
        return f"{n / 1024:.1f} KB"
    return f"{n / 1024 ** 2:.1f} MB"


def _carregar_xmls(arquivos) -> list[tuple[str, bytes]]:
    itens: list[tuple[str, bytes]] = []
    if not arquivos:
        return itens
    for f in arquivos:
        data = f.getvalue()
        nome = f.name or "arquivo"
        if nome.lower().endswith(".zip"):
            itens.extend(itens_de_zip(io.BytesIO(data)))
        else:
            itens.append((nome, data))
    return itens


with st.sidebar:
    st.markdown("### Livro Caixa Rural")
    st.caption("Triagem do Monitor Fiscal → o que solicitar ao cliente.")
    st.divider()
    st.markdown(
        """
**Passos**
1. Planilha do Monitor (`.xlsx`)
2. XMLs das notas (opcional)
3. Dados do produtor / endereços
4. **Analisar** → baixar Excel

**Cores**
| | |
|---|---|
| 🟢 | Solicitar (rural) |
| 🟡 | Remessa — não pedir |
| 🔴 | Pessoal — não pedir |
| 🔵 | Frete — ver tomador |
| 🟠 | Dúvida — conferir |
"""
    )
    st.divider()
    st.caption("Processamento só em memória. Não grava arquivos no servidor.")
    st.caption("Ferramenta de triagem — não substitui análise fiscal.")

st.title("🌾 Livro Caixa Rural")
st.caption("Classifique notas do Monitor Fiscal e cruze com XMLs para separar o que pedir ao cliente.")

with st.form("analise", clear_on_submit=False):
    col_a, col_b = st.columns(2)

    with col_a:
        st.subheader("Arquivos")
        planilha = st.file_uploader(
            "Planilha do Monitor Fiscal",
            type=["xlsx"],
            help="Notas ainda não escrituradas no Livro Caixa.",
        )
        xmls = st.file_uploader(
            "XMLs das notas (ZIP ou XML)",
            type=["zip", "xml"],
            accept_multiple_files=True,
            help="Melhora a classificação pelo endereço de entrega (fazenda × residência).",
        )

    with col_b:
        st.subheader("Cliente")
        nome = st.text_input("Nome do produtor", placeholder="Como aparece nas notas / fretes")
        doc = st.text_input("CPF ou CNPJ do produtor", placeholder="000.000.000-00")
        fazenda = st.text_input(
            "Endereço da propriedade (termos)",
            placeholder="FAZENDA PRIMAVERA, ZONA RURAL, BR 365",
            help="Separe por vírgula. Usado no cruzamento com o XML.",
        )
        pessoal = st.text_input(
            "Endereço residencial (termos)",
            placeholder="TIPUANA, MORADA DO SOL, CONDOMÍNIO",
            help="Separe por vírgula.",
        )
        c1, c2 = st.columns(2)
        ceps_f = c1.text_input("CEPs da fazenda", placeholder="opcional")
        ceps_p = c2.text_input("CEPs residenciais", placeholder="opcional")
        debug = st.checkbox("Incluir colunas de endereço do XML no Excel", value=False)

    enviado = st.form_submit_button("Analisar", type="primary", use_container_width=True)

if enviado:
    if planilha is None:
        st.error("Envie a planilha do Monitor Fiscal (.xlsx).")
        st.stop()

    t0 = time.perf_counter()
    status = st.status("Processando…", expanded=True)

    try:
        status.write("Lendo XMLs…")
        itens = _carregar_xmls(xmls)
        if itens:
            status.write(f"{len(itens)} arquivo(s) XML indexáveis.")
        else:
            status.write("Sem XML — classificação só pela planilha.")

        status.write("Classificando notas…")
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
            _regras(),
        )

        status.write("Gerando Excel…")
        buf = io.BytesIO()
        escrever_saida(grupos, buf, debug_endereco=debug)
        buf.seek(0)
        elapsed = time.perf_counter() - t0
        status.update(label=f"Concluído em {elapsed:.1f}s", state="complete", expanded=False)

        st.session_state["resultado"] = {
            "grupos": grupos,
            "rel": rel,
            "excel": buf.getvalue(),
            "nome_saida": f"livro_caixa_{datetime.now():%Y%m%d_%H%M}.xlsx",
            "planilha_nome": planilha.name,
            "n_xml": len(itens),
            "elapsed": elapsed,
        }
    except (ValueError, OSError, KeyError) as e:
        status.update(label="Falha na análise", state="error")
        st.error(str(e))
        st.stop()
    except Exception as e:  # noqa: BLE001
        status.update(label="Erro inesperado", state="error")
        st.error(f"Erro inesperado: {e}")
        with st.expander("Detalhes técnicos"):
            st.exception(e)
        st.stop()

res = st.session_state.get("resultado")
if not res:
    st.info("Preencha o formulário e clique em **Analisar**.")
    st.stop()

rel = res["rel"]
por = rel.get("por_classificacao") or {}

st.success(
    f"**{rel.get('total', 0)}** notas em `{res['planilha_nome']}`"
    + (f" · **{res['n_xml']}** XMLs" if res["n_xml"] else " · sem XML")
    + f" · {res['elapsed']:.1f}s"
)

mcols = st.columns(5)
for col, k in zip(mcols, ORDEM):
    label, emoji = LABELS[k]
    col.metric(f"{emoji} {label}", por.get(k, 0))

st.download_button(
    "⬇️ Baixar Excel classificado",
    data=res["excel"],
    file_name=res["nome_saida"],
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    type="primary",
    use_container_width=True,
)

with st.expander("Prévia das classificações", expanded=False):
    abas = st.tabs([f"{LABELS[k][1]} {LABELS[k][0]} ({por.get(k, 0)})" for k in ORDEM])
    for tab, k in zip(abas, ORDEM):
        with tab:
            regs = res["grupos"].get(k) or []
            if not regs:
                st.caption("Nenhuma nota nesta categoria.")
                continue
            amostra = []
            for r in regs[:30]:
                amostra.append(
                    {
                        "Data": r.get("data"),
                        "Número": r.get("numero"),
                        "Produto": (r.get("produto") or "")[:50],
                        "Natureza": (r.get("natureza") or "")[:40],
                        "Solicitar": r.get("solicitar"),
                        "Motivo": (r.get("motivo") or "")[:80],
                    }
                )
            st.dataframe(amostra, use_container_width=True, hide_index=True)
            if len(regs) > 30:
                st.caption(f"Mostrando 30 de {len(regs)}. O Excel traz todas.")

with st.expander("Log do processamento"):
    st.code(resumo_texto(rel), language=None)

if rel.get("notas_sem_xml"):
    st.warning(
        f"{len(rel['notas_sem_xml'])} nota(s) da planilha sem XML correspondente "
        "(endereço não cruzado)."
    )
