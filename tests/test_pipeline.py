import io
from datetime import date

from openpyxl import load_workbook

from livro_caixa.pipeline import processar
from livro_caixa.saida import ABAS, escrever_saida
from livro_caixa.xml_fiscal import indexar
from tests.conftest import (CAB, CH1, CH2, CH3, cte_xml, evento_cancelamento, nfe_xml, nota, planilha_bytes)


def rodar(linhas, xmls, cfg, **kw):
    return processar(planilha_bytes(linhas, **kw), xmls, cfg)


def test_verde_com_endereco_residencial_vira_vermelho(cfg):
    g, rel = rodar([nota("SEMENTE DE SOJA")], [("a.xml", nfe_xml(CH1, rua="RUA DAS FLORES"))], cfg)
    assert len(g["VERMELHO"]) == 1 and not g.get("VERDE")
    assert "RESIDENCIAL" in g["VERMELHO"][0]["motivo"] and rel["rebaixadas_para_pessoal"] == 1


def test_entrega_na_fazenda_tem_prioridade_sobre_destinatario_residencial(cfg):
    g, _ = rodar([nota("SEMENTE DE SOJA")], [("a.xml", nfe_xml(CH1, rua="RUA DAS FLORES", entrega="FAZENDA PRIMAVERA"))], cfg)
    assert len(g["VERDE"]) == 1 and "propriedade rural" in g["VERDE"][0]["motivo"]


def test_uso_misto_entregue_na_fazenda_vira_verde(cfg):
    xml = nfe_xml(CH1, rua="RUA X", entrega="FAZENDA PRIMAVERA")
    g, rel = rodar([nota("GASOLINA COMUM")], [("a.xml", xml)], cfg)
    assert len(g["VERDE"]) == 1 and rel["promovidas_para_rural"] == 1
    g, _ = rodar([nota("GASOLINA COMUM")], None, cfg)  # sem XML: continua dúvida
    assert len(g["LARANJA"]) == 1


def test_laranja_com_endereco_pessoal_nao_vira_vermelho(cfg):
    g, _ = rodar([nota("GASOLINA COMUM")], [("a.xml", nfe_xml(CH1, rua="RUA DAS FLORES"))], cfg)
    assert len(g["LARANJA"]) == 1 and "residencial" in g["LARANJA"][0]["motivo"]


def test_cep_pessoal(cfg):
    g, _ = rodar([nota("SEMENTE")], [("a.xml", nfe_xml(CH1, rua="RUA ZETA", cep="38415468"))], cfg)
    assert len(g["VERMELHO"]) == 1


def test_data_vem_do_xml_e_ordena_desc(cfg):
    xmls = [("1.xml", nfe_xml(CH1, dh="2026-01-05T10:00:00-03:00", entrega="FAZENDA")),
            ("2.xml", nfe_xml(CH2, dh="2026-03-20T10:00:00-03:00", entrega="FAZENDA"))]
    g, _ = rodar([nota("SEMENTE", chave=CH1), nota("SEMENTE", chave=CH2), nota("SEMENTE", chave=CH3)], xmls, cfg)
    datas = [r["data"] for r in g["VERDE"]]
    assert datas[:2] == [date(2026, 3, 20), date(2026, 1, 5)] and datas[2] is None


def test_cancelamento_por_evento_xml(cfg):
    xmls = [("a.xml", nfe_xml(CH1, entrega="FAZENDA")), ("ev.xml", evento_cancelamento(CH1))]
    g, rel = rodar([nota("SEMENTE")], xmls, cfg)
    assert g["VERDE"][0]["solicitar"] == "NÃO" and "CANCELADA" in g["VERDE"][0]["motivo"]
    assert "ev.xml" not in rel["xml_ignorados"] and rel["xml_indexados"] == 1


def test_evento_nao_sobrescreve_nota_e_duplicados_sao_listados():
    idx = indexar([("a.xml", nfe_xml(CH1)), ("b.xml", nfe_xml(CH1)), ("ev.xml", evento_cancelamento(CH1)), ("x.xml", b"<nao-xml")])
    assert len(idx.docs) == 1 and idx.duplicados == ["b.xml"] and idx.erros == ["x.xml"]


def test_xml_identifica_item_com_codigo_comercial_sem_descricao_na_planilha(cfg):
    xml = nfe_xml(CH1, xml_item={
        "codigo": "FORTADO-VL-NEW-SKU",
        "descricao": "Capsula de cafe Nespresso Fortado Gran Lungo",
        "ncm": "21069090",
        "gtin": "7890000000000",
    })
    g, _ = rodar([nota("PRODUTO SEM DESCRICAO")], [("produto.xml", xml)], cfg)
    assert len(g["VERMELHO"]) == 1
    assert "pessoal" in g["VERMELHO"][0]["motivo"].lower()


def test_itens_pessoais_do_teste_e_notas_da_s10_no_pipeline(cfg):
    rows = []
    for chave, produto in zip(
        (CH1, CH2, CH3),
        ("OLEO LUBRIFICANTE, PECAS, ROLAMENTO E JUNTA GM/S10",
         "REVISAO GM/S10 40.000 KM", "ALINHAMENTO DIANTEIRO GM/S10"),
    ):
        row = nota(produto, chave=chave, natureza="MANUTENCAO")
        row[10] = "AUTUS / AUTO EIXO"
        rows.append(row)

    grupos, _ = rodar(rows, None, cfg)
    motivos = [r["motivo"] for r in grupos["LARANJA"]]
    assert len(motivos) == 3
    assert len(set(motivos)) == 1
    assert "Confirmação única sobre o GM/S10" in motivos[0]
    assert not grupos["VERDE"] and not grupos["VERMELHO"]


def test_ncm_do_item_xml_pode_identificar_insumo_rural(cfg):
    xml = nfe_xml(CH1, xml_item={
        "codigo": "FERT-01",
        "descricao": "Produto",
        "ncm": "31010000",
    })
    g, _ = rodar([nota("ITEM SEM DESCRICAO")], [("insumo.xml", xml)], cfg)
    assert len(g["VERDE"]) == 1
    assert "dedutibilidade" in g["VERDE"][0]["motivo"].lower()


def test_cte_tomador_via_xml(cfg):
    linha = nota("", natureza="PRESTACAO DE SERVICO DE TRANSPORTE", tipo="cte", chave=CH2, dest="TERCEIRO", cpf="99988877766")
    g, _ = rodar([linha], [("c.xml", cte_xml(CH2, toma="0"))], cfg)       # toma = remetente = produtor
    assert g["AZUL"][0]["solicitar"] == "VERIFICAR" and "TOMADOR" in g["AZUL"][0]["motivo"]
    g, _ = rodar([linha], [("c.xml", cte_xml(CH2, toma="3"))], cfg)       # toma = destinatário (terceiro)
    assert g["AZUL"][0]["solicitar"] == "NÃO"


def test_cabecalho_fora_da_linha_1_e_valor_numerico(cfg):
    g, _ = rodar([nota("SEMENTE", valor="1.234,56")], None, cfg, linhas_antes=2)
    assert g["VERDE"][0]["valor"] == 1234.56


def test_planilha_sem_data_gera_aviso(cfg):
    _, rel = rodar([nota("SEMENTE")], None, cfg)
    assert any("data de emissão" in a for a in rel["avisos"])


def test_saida_formato_exigido(cfg):
    g, _ = rodar([nota("SEMENTE", chave=CH1), nota("VESTIDO", chave=CH2), nota("", natureza="REMESSA", chave=CH3)],
                 [("a.xml", nfe_xml(CH1, entrega="FAZENDA"))], cfg)
    buf = io.BytesIO()
    escrever_saida(g, buf)
    wb = load_workbook(buf)
    assert wb.sheetnames == [n for n, _ in ABAS]                    # 5 abas, na ordem, sem resumo
    ws = wb["1_Solicitar_Cliente"]
    cab = [c.value for c in ws[1]]
    assert cab[0] == "Data de Emissão" and cab[-3:] == ["Motivo / Observação", "Classificação", "Solicitar"]
    assert "NCM" not in cab and "Status" not in cab and "Escrituração" not in cab and "IE Destinatário" not in cab
    assert ws.freeze_panes == "A2" and ws.auto_filter.ref.startswith("A1:")
    assert ws["A2"].value.date() == date(2026, 3, 10) and ws["A2"].number_format == "DD/MM/YYYY"
    assert ws["D2"].value == CH1 and ws["B2"].fill.fgColor.rgb.endswith("C6EFCE")
    assert ws.max_row == 2 and wb["2_Remessa"].max_row == 2
