# -*- coding: utf-8 -*-
"""Regras de classificação das notas (VERDE/AMARELO/VERMELHO/AZUL/LARANJA)."""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

REGRAS_PADRAO = Path(__file__).with_name("regras_padrao.json")

SOLICITAR = {"VERDE": "SIM", "AMARELO": "NÃO", "VERMELHO": "NÃO", "AZUL": "NÃO", "LARANJA": "VERIFICAR"}


def normalizar(txt) -> str:
    """Maiúsculas, sem acento, espaços colapsados."""
    s = unicodedata.normalize("NFKD", str(txt or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).upper()
    return re.sub(r"\s+", " ", s).strip()


def so_digitos(txt) -> str:
    return re.sub(r"\D", "", str(txt or ""))


def _compilar(termos: list[str]):
    partes = []
    for t in termos:
        n = normalizar(t)
        prefixo = n.endswith("*")
        n = n.rstrip("*").strip()
        if not n:
            continue
        partes.append(r"(?<![A-Z0-9])" + re.escape(n) + ("" if prefixo else r"(?![A-Z0-9])"))
    return re.compile("|".join(partes)) if partes else None


def _expandir_cfop(itens: list[str]) -> set[str]:
    out = set()
    for it in itens:
        if "-" in it:
            a, b = it.split("-")
            out.update(str(n) for n in range(int(a), int(b) + 1))
        else:
            out.add(it.strip())
    return out


class Regras:
    """Listas de termos compiladas. `achar(lista, texto)` devolve o termo encontrado (ou None)."""

    def __init__(self, dados: dict):
        self.dados = dados
        self._re = {k: _compilar(v) for k, v in dados.items() if isinstance(v, list) and not k.endswith("_cfop")}
        self.remessa_cfop = _expandir_cfop(dados.get("remessa_cfop", []))
        self.frete_cfop = _expandir_cfop(dados.get("frete_cfop", []))

    def achar(self, lista: str, texto: str):
        rx = self._re.get(lista)
        if not rx or not texto:
            return None
        m = rx.search(normalizar(texto))
        return m.group(0) if m else None


def carregar_regras(extra: Path | None = None) -> Regras:
    dados = json.loads(REGRAS_PADRAO.read_text(encoding="utf-8"))
    if extra:
        for k, v in json.loads(Path(extra).read_text(encoding="utf-8")).items():
            if k.endswith("_extra"):
                dados[k[:-6]] = list(dados.get(k[:-6], [])) + list(v)
            else:
                dados[k] = v
    return Regras(dados)


# ---------------------------------------------------------------------------
# Produtor e endereço
# ---------------------------------------------------------------------------

@dataclass
class Produtor:
    nome: str = ""
    documento: str = ""

    def eh(self, nome, documento) -> bool | None:
        """True/False se for possível comparar; None se não houver dado suficiente."""
        doc_p, doc = so_digitos(self.documento), so_digitos(documento)
        if doc_p and doc:
            return doc_p == doc
        n_p, n = normalizar(self.nome), normalizar(nome)
        if len(n_p) >= 5 and n:
            return n_p == n or n_p in n or n in n_p
        return None


@dataclass
class Enderecos:
    fazenda: list[str] = field(default_factory=lambda: ["FAZENDA", "SITIO", "CHACARA", "ZONA RURAL", "AREA RURAL"])
    pessoal: list[str] = field(default_factory=lambda: ["APARTAMENTO", "APTO", "CONDOMINIO", "EDIFICIO", "RESIDENCIAL"])
    ceps_fazenda: list[str] = field(default_factory=list)
    ceps_pessoal: list[str] = field(default_factory=list)

    def __post_init__(self):
        self._rx_f, self._rx_p = _compilar(self.fazenda), _compilar(self.pessoal)

    def classificar(self, end: dict | None) -> str:
        """FAZENDA | PESSOAL | OUTRO | CONFLITO | SEM_ENDERECO | SEM_INFO."""
        if end is None:
            return "SEM_INFO"
        blob = normalizar(" ".join(str(end.get(k, "")) for k in ("logradouro", "numero", "complemento", "bairro", "municipio")))
        cep = so_digitos(end.get("cep"))
        if not blob and not cep:
            return "SEM_ENDERECO"
        eh_p = bool(self._rx_p and self._rx_p.search(blob)) or (cep and cep in {so_digitos(c) for c in self.ceps_pessoal})
        eh_f = bool(self._rx_f and self._rx_f.search(blob)) or (cep and cep in {so_digitos(c) for c in self.ceps_fazenda})
        if eh_p and eh_f:
            return "CONFLITO"
        return "PESSOAL" if eh_p else "FAZENDA" if eh_f else "OUTRO"


@dataclass
class Resultado:
    classif: str
    solicitar: str
    motivo: str
    confirmavel: bool = False  # LARANJA que vira VERDE se o XML provar entrega na propriedade
    rural_essencial: bool = False


def _r(classif, motivo, solicitar=None, confirmavel=False, rural_essencial=False) -> Resultado:
    return Resultado(classif, solicitar or SOLICITAR[classif], motivo, confirmavel, rural_essencial)


# ---------------------------------------------------------------------------
# Classificação
# ---------------------------------------------------------------------------

def classificar_nota(row: dict, regras: Regras, produtor: Produtor, xml: dict | None = None,
                     cancelada_xml: bool = False) -> Resultado:
    tipo = normalizar(row.get("tipo")).lower()
    natureza = str(row.get("natureza") or "")
    produto = str(row.get("produto") or "")
    cfop = so_digitos(row.get("cfop"))[:4]
    res = _classificar(tipo, natureza, produto, cfop, row, regras, produtor, xml)

    status = str(row.get("status") or "")
    t_canc = regras.achar("cancelado", status)
    if t_canc or cancelada_xml:
        origem = f"Status '{status}'" if t_canc else "evento de cancelamento no XML"
        res.solicitar = "NÃO"
        res.confirmavel = False
        res.motivo = f"NOTA CANCELADA/DENEGADA ({origem}) – não escriturar. {res.motivo}"
    return res


def _classificar(tipo, natureza, produto, cfop, row, regras, produtor, xml) -> Resultado:
    # ---- Frete -----------------------------------------------------------
    eh_frete = (tipo == "cte" or cfop in regras.frete_cfop
                or (tipo == "nfse" and regras.achar("frete_natureza_nfse", natureza)))
    if eh_frete:
        return _frete(row, produtor, xml)

    # ---- Remessa / retorno / demonstração / bonificação ------------------
    t = regras.achar("remessa_natureza", natureza)
    if t:
        return _r("AMARELO", f"Operação de remessa/retorno/similar (natureza: {natureza[:70]}; termo: {t}).")
    if cfop in regras.remessa_cfop:
        if re.search(r"(?<![A-Z0-9])VENDA", normalizar(natureza)):
            return _r("LARANJA", f"Divergência: CFOP {cfop} é de remessa, mas a natureza indica venda ({natureza[:50]}).")
        return _r("AMARELO", f"CFOP de remessa/retorno ({cfop}); natureza: {natureza[:60]}.")

    # ---- Sinais por termos ------------------------------------------------
    emitente = str(row.get("emitente") or "")
    texto_serv = f"{produto} | {natureza}"
    texto_total = f"{produto} | {natureza} | {emitente}"
    pessoal = (regras.achar("pessoal_produto", produto) or regras.achar("pessoal_servico", texto_serv))
    if pessoal and regras.achar("pessoal_excecoes", texto_serv):
        pessoal = None
    rural = regras.achar("rural_produto", produto) or regras.achar("rural_servico", texto_serv)

    # Leilões são atividades rurais; marcas de máquinas tornam banco/tapete peça de maquinário.
    marca_maquina = re.search(
        r"(?<![A-Z0-9])(NEW HOLLAND|JOHN DEERE|CASE IH|MASSEY FERGUSON|VALTRA|CATERPILLAR|JCB|KOMATSU|CLAAS|JACTO|VOLVO)(?![A-Z0-9])",
        normalizar(texto_total),
    )
    tapete_banco_maquina = marca_maquina and re.search(r"(?<![A-Z0-9])(TAPETE|BANCO)(?![A-Z0-9])", normalizar(texto_total))
    rural_leilao = regras.achar("rural_servico", texto_serv)
    if tapete_banco_maquina:
        rural = rural or "PEÇA DE MAQUINÁRIO"

    jardim_domestico = re.search(r"(?<![A-Z0-9])(ADUBO|FERTILIZANTE).*(ORQUIDEA|VASO|JARDIM DOMESTICO)|(ORQUIDEA|VASO).*(ADUBO|FERTILIZANTE)",
                                 normalizar(texto_total))
    if jardim_domestico:
        return _r("VERMELHO", "Adubo em quantidade doméstica para vaso/orquídea (uso pessoal).")

    # Exceções: vínculo agro explícito ou produto rural prevalece sobre regras pessoais/e-commerce.
    agro_emitente = regras.achar("pessoal_excecoes", emitente)
    rural_explicitamente = (bool(rural) or bool(regras.achar("marcadores_rurais", texto_total))
                            or bool(regras.achar("emitente_rural", emitente)))
    nunca_rural = regras.achar("pessoal_nunca_rural", texto_total)
    ecommerce = regras.achar("pessoal_ecommerce_emitente", emitente)
    pessoal_direto = regras.achar("pessoal_direto", texto_total)

    nitrato_humano = re.search(
        r"(?<![A-Z0-9])(NITRATO.*SABORIZADO|NITRATO.*(LARANJA|MORANGO)|SABORIZADO.*NITRATO)"
        r"|(SUPLEMENTO|ALIMENTO|BEBIDA).*(NITRATO)|(NITRATO).*(SUPLEMENTO|ALIMENTO|BEBIDA)",
        normalizar(texto_total),
    )
    if nitrato_humano:
        return _r("VERMELHO", "Nitrato saborizado para consumo/suplementação humana (não insumo agrícola).")

    if pessoal and rural and not tapete_banco_maquina:
        return _r("LARANJA", f"Divergência: termos pessoais ('{pessoal}') e rurais ('{rural}') na mesma nota.")

    if pessoal_direto and not agro_emitente and not rural_explicitamente:
        return _r("VERMELHO", f"Despesa pessoal direta (termo: {pessoal_direto}).")

    if rural_explicitamente and not (nunca_rural and not rural):
        essencial = bool(regras.achar("rural_produto", produto) or tapete_banco_maquina)
        essencial = essencial and bool(re.search(
            r"(?<![A-Z0-9])(FERTILIZ|UREIA|ADUBO|DEFENSIVO|HERBICIDA|INSETICIDA|FUNGICIDA|GADO|BOVIN|BOI|VACA|NOVILHA|BEZERRO|TOURO|TRATOR|PECA DE TRATOR|PNEU AGRICOLA|OLEO HIDRAULICO)",
            normalizar(texto_total),
        ))
        extra = " Confirmar vínculo com a atividade." if tipo == "nfse" else ""
        return _r("VERDE", f"Relacionado à atividade rural (termo: {rural or 'vínculo agropecuário'}). {(produto or natureza)[:60]}.{extra}",
                  rural_essencial=essencial)

    if nunca_rural and not agro_emitente:
        return _r("VERMELHO", f"Despesa pessoal ou de uso não rural (termo: {nunca_rural}).")
    if ecommerce and not rural_explicitamente and not agro_emitente:
        return _r("VERMELHO", f"Compra em e-commerce ou plataforma pessoal (emitente: {emitente[:70]}).")

    if pessoal and rural:
        return _r("LARANJA", f"Divergência: termos pessoais ('{pessoal}') e rurais ('{rural}') na mesma nota.")
    if pessoal:
        return _r("VERMELHO", f"Produto/serviço de uso pessoal ou doméstico (termo: {pessoal}).")
    if rural:
        extra = " Confirmar vínculo com a atividade." if tipo == "nfse" else ""
        return _r("VERDE", f"Relacionado à atividade rural (termo: {rural}). {(produto or natureza)[:60]}.{extra}")

    # ---- Grãos ------------------------------------------------------------
    t = regras.achar("graos", produto)
    if t:
        if "COMPRA" in normalizar(natureza):
            return _r("VERDE", f"Compra de {t.lower()} – verificar integração ao custo da atividade.")
        return _r("LARANJA", f"Movimentação de {t.lower()} (natureza: {natureza[:60]}) – verificar se é compra, remessa ou simples faturamento.")

    # ---- Uso misto --------------------------------------------------------
    amb = regras.achar("ambiguo_produto", produto) or regras.achar("ambiguo_servico", texto_serv)
    if amb:
        marc = regras.achar("marcadores_rurais", f"{produto} {natureza}")
        if marc:
            return _r("VERDE", f"Item de uso misto ('{amb}') com indício rural ('{marc}'). {produto[:60]}.")
        return _r("LARANJA", f"Uso misto ('{amb}') sem indício claro de finalidade rural: {(produto or natureza)[:70]}.",
                  confirmavel=(tipo != "nfse"))

    if tipo == "nfse":
        return _r("LARANJA", f"Serviço NFSe – finalidade não clara. {natureza[:80]}")
    if produto and len(produto) > 3:
        return _r("LARANJA", f"Descrição insuficiente ou uso misto: {produto[:70]}")
    return _r("LARANJA", f"Informações insuficientes. Natureza: {natureza[:70]}")


def _frete(row, produtor: Produtor, xml: dict | None) -> Resultado:
    tom = (xml or {}).get("tomador") or {}
    tom_e = produtor.eh(tom.get("nome"), tom.get("documento")) if tom else None
    dest_e = produtor.eh(row.get("destinatario"), row.get("cpf"))
    if tom_e:
        return _r("AZUL", "Frete: o produtor é o TOMADOR (XML do CTe) – verificar tomador/pagamento.", "VERIFICAR")
    if dest_e:
        info = f" Tomador no XML: {tom.get('nome')}." if tom else " XML do CTe não disponível para ver o tomador."
        return _r("AZUL", f"Frete: destinatário é o produtor – verificar tomador.{info}", "VERIFICAR")
    if dest_e is False or tom_e is False:
        quem = "destinatário e tomador são terceiros" if tom_e is False else "destinatário é terceiro"
        return _r("AZUL", f"Frete: {quem}. Em regra não solicitar.", "NÃO")
    return _r("AZUL", "Frete: produtor não configurado (--produtor-doc/--produtor-nome) – verificar tomador.", "VERIFICAR")


def aplicar_endereco(res: Resultado, tipo_end: str, origem: str, addr: str) -> Resultado:
    """Ajusta a classificação pelo endereço de entrega/destinatário do XML."""
    ref = f" Endereço ({origem}): {addr[:80]}" if addr else ""
    if res.classif == "VERDE":
        if tipo_end == "PESSOAL":
            if res.rural_essencial:
                res.motivo += f" Endereço do {origem} é residencial, mas o produto é essencialmente rural e foi mantido como verde.{ref}"
                return res
            return _r("VERMELHO", f"Endereço do {origem} é RESIDENCIAL – não é despesa da propriedade (era rural: {res.motivo}).{ref}")
        if tipo_end == "FAZENDA":
            res.motivo += f" Endereço do {origem} é a propriedade rural.{ref}"
        elif tipo_end != "SEM_INFO":
            res.motivo += f" Sem confirmação de endereço da propriedade no XML ({tipo_end}); mantido pelo produto.{ref}"
        return res
    if res.classif == "LARANJA":
        if res.confirmavel and tipo_end == "FAZENDA":
            return _r("VERDE", f"Item de uso misto entregue na propriedade rural – {res.motivo}{ref}")
        if tipo_end == "PESSOAL":
            res.motivo += f" Atenção: endereço do {origem} é residencial.{ref}"
        elif tipo_end == "FAZENDA":
            res.motivo += f" Endereço do {origem} é a propriedade rural.{ref}"
    return res
