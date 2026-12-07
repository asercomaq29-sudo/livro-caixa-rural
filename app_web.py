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

if "tema" not in st.session_state:
    st.session_state["tema"] = "Claro"

ORDEM = ["VERDE", "AMARELO", "VERMELHO", "AZUL", "LARANJA"]
LABELS = {
    "VERDE": ("Solicitar", "🟢"),
    "AMARELO": ("Remessa", "🟡"),
    "VERMELHO": ("Pessoal", "🔴"),
    "AZUL": ("Frete", "🔵"),
    "LARANJA": ("Dúvida", "🟠"),
}

tema_topo = st.session_state["tema"] == "Escuro"
st.session_state["tema"] = "Escuro" if tema_topo else "Claro"
escuro = tema_topo

cores = """
:root {
  --bg: #f7f8f6;
  --surface: #ffffff;
  --surface2: #eef3ef;
  --ink: #202a23;
  --muted: #657268;
  --line: #dfe5df;
  --accent: #b8d0b8;
  --accent-ink: #26352b;
}
"""
if escuro:
    cores = """
:root {
  --bg: #0f1511;
  --surface: #171f19;
  --surface2: #1d2820;
  --ink: #e8eee9;
  --muted: #9aab9e;
  --line: #2c3a30;
  --accent: #7fc596;
  --accent-ink: #0b1a10;
}
"""

st.markdown(
    f"""
<style>
{cores}
.stApp {{
  background: var(--bg);
  color: var(--ink);
}}
[data-testid="stSidebar"] {{ display: none; }}
[data-testid="stMainBlockContainer"] {{
  max-width: 980px;
  padding-top: 1.2rem;
  padding-bottom: 3rem;
}}
.hero {{
  height: 150px;
  border-radius: 16px;
  overflow: hidden;
  margin-bottom: 18px;
  background:
    linear-gradient(135deg, rgba(176,210,188,.16), rgba(255,255,255,.08)),
    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 980 150'%3E%3Crect width='980' height='150' fill='%23b8c9b8'/%3E%3Ccircle cx='820' cx='820' cy='45' r='28' fill='%23e8c875'/%3E%3Cpath d='M0 95 Q190 55 390 95 T980 82 V150 H0Z' fill='%23a3bda5'/%3E%3Cpath d='M0 112 Q250 78 500 112 T980 94 V150 H0Z' fill='%237f9f83'/%3E%3Crect x='390' y='64' width='80' height='54' fill='%23a46750'/%3E%3Cpolygon points='378,66 430,34 482,66' fill='%236b4135'/%3E%3Crect x='422' y='88' width='16' height='30' fill='%237b4c3d'/%3E%3C/svg%3E");
  background-size: cover;
  background-position: center;
}}
h1 {{ color: var(--ink) !important; margin-bottom: 0.15rem !important; }}
.subtitulo {{ color: var(--muted); margin-bottom: 1.5rem; }}
.painel {{
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 18px 20px;
  margin-bottom: 14px;
  box-shadow: 0 3px 14px rgba(20,35,24,.05);
}}
.painel h3 {{ margin: 0 0 12px 0; color: var(--ink); }}
.painel .numero {{
  display: inline-flex;
  width: 28px;
  height: 28px;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: #1f5e48;
  color: white;
  margin-right: 10px;
}}
[data-testid="stFileUploader"] section {{
  background: var(--surface2) !important;
  border: 1px solid var(--line) !important;
  border-radius: 10px !important;
}}
[data-testid="stForm"] {{
  border: 0;
}}
div.stButton > button,
div[data-testid="stFormSubmitButton"] > button {{
  background: var(--accent) !important;
  color: var(--accent-ink) !important;
  border: 0 !important;
  border-radius: 7px !important;
  min-height: 46px;
  font-weight: 700;
}}
.privacidade {{
  border: 1px solid var(--line);
  background: var(--surface2);
  color: var(--muted);
  border-radius: 10px;
  padding: 10px 14px;
  margin: 10px 0 18px;
}}
</style>
""",
    unsafe_allow_html=True,
)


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

st.markdown('<div class="hero"></div>', unsafe_allow_html=True)
cabecalho = st.columns([8, 1.5])
with cabecalho[0]:
    st.markdown("# Livro Caixa Rural <span style='font-size:12px;color:var(--muted);font-weight:600'>v13</span>", unsafe_allow_html=True)
    st.markdown(
        '<div class="subtitulo">Triagem do Monitor Fiscal. Classifica cada nota e gera o Excel com as 5 abas.</div>',
        unsafe_allow_html=True,
    )
with cabecalho[1]:
    if st.button("☀ Modo claro" if tema_topo else "🌙 Modo escuro", use_container_width=True):
        st.session_state["tema"] = "Claro" if tema_topo else "Escuro"
        st.rerun()

st.markdown(
    '<div class="privacidade">Tudo roda no servidor desta aplicação em memória. '
    'Os arquivos não são gravados em disco. Ao sair da tela ou limpar os dados, o resultado é descartado.</div>',
    unsafe_allow_html=True,
)

with st.form("analise", clear_on_submit=False):
    col_a, col_b = st.columns(2)

    with col_a:
        with st.container(border=True):
            st.markdown("### <span class='numero'>1</span> Planilha do Monitor Fiscal", unsafe_allow_html=True)
            planilha = st.file_uploader(
                "Escolha ou arraste a planilha",
                type=["xlsx"],
                help="Notas ainda não escrituradas no Livro Caixa.",
                key="planilha_monitor",
            )
        with st.container(border=True):
            st.markdown("### <span class='numero'>2</span> XMLs das notas", unsafe_allow_html=True)
            xmls = st.file_uploader(
                "Escolha ou arraste os ZIPs ou XMLs",
                type=["zip", "xml"],
                accept_multiple_files=True,
                help="Melhora a classificação pelo endereço de entrega (fazenda × residência).",
                key="xmls_notas",
            )
            st.caption(
                "Com os XMLs a aplicação confere endereço de entrega, IE do destinatário e tomador do frete. "
                "Sem eles, mais notas ficam em dúvida."
            )

    with col_b:
        with st.container(border=True):
            st.markdown("### <span class='numero'>3</span> Produtor e endereços", unsafe_allow_html=True)
            nome = st.text_input("Nome do produtor", placeholder="Como aparece nas notas / fretes")
            doc = st.text_input("CPF ou CNPJ do produtor", placeholder="000.000.000-00")
            fazenda, pessoal, ceps_f, ceps_p = "", "", "", ""
            debug = False
            with st.expander("Ajustar dados do cliente", expanded=False):
                fazenda = st.text_input(
                    "Endereço da propriedade (termos)",
                    placeholder="FAZENDA PRIMAVERA, ZONA RURAL, BR 365",
                )
                pessoal = st.text_input(
                    "Endereço residencial (termos)",
                    placeholder="TIPUANA, MORADA DO SOL, CONDOMÍNIO",
                )
                c1, c2 = st.columns(2)
                ceps_f = c1.text_input("CEPs da fazenda", placeholder="opcional")
                ceps_p = c2.text_input("CEPs residenciais", placeholder="opcional")
                debug = st.checkbox("Incluir colunas de endereço do XML no Excel", value=False)

    enviado = st.form_submit_button("Analisar notas", type="primary", use_container_width=True)

col_limpar, _ = st.columns([1, 3])
with col_limpar:
    if st.button("Limpar dados da tela", use_container_width=True):
        st.session_state.pop("resultado", None)
        for chave in ("planilha_monitor", "xmls_notas"):
            st.session_state.pop(chave, None)
        st.rerun()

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
