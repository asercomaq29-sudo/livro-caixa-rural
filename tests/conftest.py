import io

import pytest
from openpyxl import Workbook

CAB = ["NCM", "CFOP", "Produto", "Chave", "Escrituração", "Número", "Tipo", "Status", "CNPJ", "IE Emitente",
       "Emitente", "Valor", "Destinatário", "CPF", "Natureza", "IE Destinatário"]

CH1 = "35" + "1" * 42   # 44 dígitos
CH2 = "35" + "2" * 42
CH3 = "35" + "3" * 42


def nota(produto="", natureza="VENDA", cfop="5102", tipo="nfe", chave=CH1, status="Autorizada",
         dest="JOAO DA SILVA", cpf="11122233344", valor="1.234,56", ncm="", numero="1"):
    return [ncm, cfop, produto, chave, "", numero, tipo, status, "12345678000199", "ISENTO", "FORNECEDOR LTDA",
            valor, dest, cpf, natureza, "123"]


def planilha_bytes(linhas, cab=CAB, linhas_antes=0):
    wb = Workbook()
    ws = wb.active
    for _ in range(linhas_antes):
        ws.append(["Monitor Fiscal – relatório"])
    ws.append(cab)
    for l in linhas:
        ws.append(l)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def nfe_xml(chave, rua="RUA DAS FLORES", bairro="CENTRO", entrega=None, dh="2026-03-10T10:00:00-03:00",
            cep="38400000", xml_item=None):
    ent = ""
    if entrega:
        ent = f"<entrega><CPF>11122233344</CPF><xLgr>{entrega}</xLgr><nro>S/N</nro><xBairro>ZONA RURAL</xBairro><xMun>X</xMun><UF>MG</UF></entrega>"
    det = ""
    if xml_item:
        det = (f"<det nItem=\"1\"><prod><cProd>{xml_item.get('codigo', '')}</cProd>"
               f"<xProd>{xml_item.get('descricao', '')}</xProd><NCM>{xml_item.get('ncm', '')}</NCM>"
               f"<cEAN>{xml_item.get('gtin', 'SEM GTIN')}</cEAN></prod></det>")
    return f"""<?xml version="1.0"?><nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe Id="NFe{chave}">
<ide><dhEmi>{dh}</dhEmi></ide><emit><xNome>FORNECEDOR</xNome></emit>
<dest><CPF>11122233344</CPF><xNome>JOAO DA SILVA</xNome><enderDest><xLgr>{rua}</xLgr><nro>10</nro><xBairro>{bairro}</xBairro><xMun>UBERLANDIA</xMun><UF>MG</UF><CEP>{cep}</CEP></enderDest></dest>
{ent}{det}</infNFe></NFe></nfeProc>""".encode()


def cte_xml(chave, toma="3", dest_doc="99988877766", rem_doc="11122233344"):
    return f"""<?xml version="1.0"?><cteProc xmlns="http://www.portalfiscal.inf.br/cte"><CTe><infCte Id="CTe{chave}">
<ide><dhEmi>2026-03-11T08:00:00-03:00</dhEmi><toma3><toma>{toma}</toma></toma3></ide>
<rem><CPF>{rem_doc}</CPF><xNome>JOAO DA SILVA</xNome><enderReme><xLgr>FAZENDA X</xLgr></enderReme></rem>
<dest><CPF>{dest_doc}</CPF><xNome>TERCEIRO</xNome><enderDest><xLgr>RUA Y</xLgr></enderDest></dest>
</infCte></CTe></cteProc>""".encode()


def evento_cancelamento(chave):
    return f"""<?xml version="1.0"?><procEventoNFe xmlns="http://www.portalfiscal.inf.br/nfe"><evento><infEvento>
<chNFe>{chave}</chNFe><tpEvento>110111</tpEvento></infEvento></evento></procEventoNFe>""".encode()


@pytest.fixture
def cfg():
    from livro_caixa.pipeline import Config
    from livro_caixa.regras import Enderecos, Produtor
    return Config(Produtor("JOAO DA SILVA", "111.222.333-44"),
                  Enderecos(fazenda=["ZONA RURAL", "FAZENDA"], pessoal=["TIPUANA", "FLORES"], ceps_pessoal=["38415-468"]))
