# -*- coding: utf-8 -*-
"""Linha de comando: python app_livro_caixa.py --planilha monitor.xlsx --xmls lote.zip --config config/cliente.json"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from .pipeline import carregar_config, processar, resumo_texto
from .regras import carregar_regras
from .saida import escrever_saida
from .xml_fiscal import itens_de_origem


def _lista(s: str) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Analisador de Monitor Fiscal + XMLs para Livro Caixa Rural")
    ap.add_argument("--planilha", "-p", required=True, help="Planilha do Monitor Fiscal (.xlsx)")
    ap.add_argument("--xmls", "-x", help="ZIP, pasta ou XML com as notas (opcional)")
    ap.add_argument("--config", "-c", help="JSON do cliente (produtor e endereços). Ver config/cliente_exemplo.json")
    ap.add_argument("--regras", help="JSON com regras extras/substitutas (ver livro_caixa/regras_padrao.json)")
    ap.add_argument("--produtor-nome", default="", help="Nome do produtor (para identificar tomador de frete)")
    ap.add_argument("--produtor-doc", default="", help="CPF/CNPJ do produtor")
    ap.add_argument("--fazenda", default="", help="Termos do endereço da propriedade (vírgula)")
    ap.add_argument("--pessoal", default="", help="Termos do endereço residencial (vírgula)")
    ap.add_argument("--cep-fazenda", default="", help="CEPs da propriedade (vírgula)")
    ap.add_argument("--cep-pessoal", default="", help="CEPs residenciais (vírgula)")
    ap.add_argument("--aba", help="Nome da aba da planilha (padrão: detecta automaticamente)")
    ap.add_argument("--saida", "-o", help="Arquivo .xlsx de saída")
    ap.add_argument("--debug-endereco", action="store_true", help="Acrescenta colunas Tipo_Endereco e Endereco_XML")
    a = ap.parse_args(argv)

    planilha = Path(a.planilha)
    if not planilha.exists():
        print(f"Planilha não encontrada: {planilha}", file=sys.stderr)
        return 2
    try:
        itens = itens_de_origem(Path(a.xmls)) if a.xmls else None
        cfg = carregar_config(Path(a.config) if a.config else None, produtor_nome=a.produtor_nome,
                              produtor_doc=a.produtor_doc, fazenda=_lista(a.fazenda), pessoal=_lista(a.pessoal),
                              ceps_fazenda=_lista(a.cep_fazenda), ceps_pessoal=_lista(a.cep_pessoal))
        grupos, rel = processar(planilha, itens, cfg, carregar_regras(Path(a.regras) if a.regras else None), a.aba)
    except (ValueError, OSError) as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 2

    saida = Path(a.saida) if a.saida else Path.cwd() / f"livro_caixa_analise_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    escrever_saida(grupos, saida, a.debug_endereco)
    print(resumo_texto(rel))
    print(f"\nArquivo gerado: {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
