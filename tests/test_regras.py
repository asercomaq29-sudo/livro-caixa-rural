import pytest

from livro_caixa.planilha import detectar_colunas
from livro_caixa.regras import Produtor, carregar_regras, classificar_nota
from tests.conftest import CAB

R = carregar_regras()
P = Produtor("JOAO DA SILVA", "11122233344")


def cls(produto="", natureza="VENDA", cfop="5102", tipo="nfe", **kw):
    row = {"produto": produto, "natureza": natureza, "cfop": cfop, "tipo": tipo, "destinatario": "JOAO DA SILVA",
           "cpf": "11122233344", **kw}
    r = classificar_nota(row, R, P)
    return r.classif, r.solicitar


def test_colunas_emitente_nao_confunde_com_ie():
    cols = detectar_colunas(CAB)
    assert CAB[cols["emitente"]] == "Emitente"
    assert CAB[cols["ie_emit"]] == "IE Emitente"
    assert CAB[cols["ie_dest"]] == "IE Destinatário"
    assert CAB[cols["destinatario"]] == "Destinatário"
    assert cols["emissao"] is None


@pytest.mark.parametrize("produto,esperado", [
    ("SEMENTE DE SOJA", "VERDE"),
    ("HERBICIDA GLIFOSATO 20L", "VERDE"),
    ("VACINA ANTIAFTOSA BOVINA", "VERDE"),
    ("BATERIA PARA TRATOR", "VERDE"),
    ("MEDICAMENTO HUMANO DIPIRONA", "VERMELHO"),
    ("GASOLINA COMUM", "LARANJA"),
    ("BATERIA CELULAR", "VERMELHO"),
    ("CONDENSADORA AR CONDICIONADO", "VERMELHO"),
    ("RELOGIO MEDIDOR AGUA", "LARANJA"),
    ("CALCADA PORCELANATO", "LARANJA"),
    ("OLEO DE COZINHA", "VERMELHO"),
    ("VESTIDO FLORIDO", "VERMELHO"),
    ("CALÇA JEANS", "VERMELHO"),
    ("SOFÁ 3 LUGARES", "VERMELHO"),
])
def test_produtos(produto, esperado):
    assert cls(produto)[0] == esperado


def test_solicitar_valores_padronizados():
    assert cls("SEMENTE")[1] == "SIM"
    assert cls("VESTIDO")[1] == "NÃO"
    assert cls("GASOLINA")[1] == "VERIFICAR"


def test_frete_na_natureza_de_nfe_nao_vira_azul():
    assert cls("SEMENTE DE MILHO", natureza="VENDA C/ FRETE")[0] == "VERDE"


def test_remessa_por_natureza_e_cfop():
    assert cls("SEMENTE", natureza="REMESSA PARA DEPOSITO")[0] == "AMARELO"
    assert cls("SEMENTE", natureza="OUTRAS ENTRADAS", cfop="5.923")[0] == "AMARELO"
    assert cls("SEMENTE", natureza="VENDA DE MERCADORIA", cfop="5923")[0] == "LARANJA"  # divergência


def test_graos():
    assert cls("SOJA EM GRAOS", natureza="COMPRA DE SOJA")[0] == "VERDE"
    assert cls("SOJA EM GRAOS", natureza="VENDA")[0] == "LARANJA"


def test_conflito_pessoal_e_rural():
    assert cls("CAMISETA DEFENSIVO PROMO")[0] == "LARANJA"


def test_nfse():
    assert cls("", natureza="SERVICO DE PSICOLOGIA", tipo="nfse")[0] == "VERMELHO"
    assert cls("", natureza="ANALISE DE SOLO E FOLIAR", tipo="nfse")[0] == "VERDE"
    assert cls("", natureza="MANUTENCAO RESIDENCIAL", tipo="nfse")[0] == "VERMELHO"
    assert cls("", natureza="MANUTENÇÃO GERAL", tipo="nfse")[0] == "LARANJA"
    assert cls("", natureza="SERVICO NAO DESCRITO", tipo="nfse")[0] == "LARANJA"


@pytest.mark.parametrize("produto,emitente,esperado", [
    ("REFERENTE A PROCEDIMENTO ESTETICO", "", "VERMELHO"),
    ("REFERENTE A PROCEDIMENTO DERMATOLOGICO", "", "VERMELHO"),
    ("ASSINATURA DE CLUBE", "CLUBE MAIS", "VERMELHO"),
    ("ADMINISTRACAO DE IMOVEIS", "IMOBILIARIA CENTRAL", "VERMELHO"),
    ("LICENCA DE USO DE SOFTWARE", "SANKHYA", "VERMELHO"),
    ("CREATINA MONOHIDRATADA", "SUPLEMENTOS", "VERMELHO"),
    ("CABELEREIRO", "SALAO BELEZA", "VERMELHO"),
    ("UREIA 45", "MERCADO LIVRE", "VERDE"),
])
def test_regras_nunca_rural(produto, emitente, esperado):
    row = {"produto": produto, "natureza": "COMPRA", "cfop": "5102", "tipo": "nfe",
           "destinatario": "JOAO DA SILVA", "cpf": "11122233344", "emitente": emitente}
    r = classificar_nota(row, R, P)
    assert r.classif == ("VERDE" if esperado == "VERDE" else "VERMELHO")


def test_fertilizante_pode_ser_comprado_em_ecommerce():
    row = {"produto": "UREIA 45", "natureza": "COMPRA", "cfop": "5102", "tipo": "nfe",
           "destinatario": "JOAO DA SILVA", "cpf": "11122233344", "emitente": "MERCADO LIVRE"}
    assert classificar_nota(row, R, P).classif == "VERDE"


def test_leilao_e_peca_maquina():
    assert cls("", natureza="SERVICO DE LEILAO", tipo="nfse")[0] == "VERDE"
    row = {"produto": "BANCO PARA TRATOR NEW HOLLAND", "natureza": "COMPRA", "cfop": "5102",
           "tipo": "nfe", "destinatario": "JOAO DA SILVA", "cpf": "11122233344",
           "emitente": "AGRO PECAS"}
    assert classificar_nota(row, R, P).classif == "VERDE"


@pytest.mark.parametrize("produto,emitente,esperado", [
    ("TOMOGRAFIA COMPUTADORIZADA", "", "VERMELHO"),
    ("STREAMING", "STREAMING LTDA", "VERMELHO"),
    ("BICICLETA", "", "VERMELHO"),
    ("PIZZA GRANDE", "PIZZARIA CENTRAL", "VERMELHO"),
    ("INSULFILM AUTOMOTIVO", "VITRIFICACAO", "VERMELHO"),
    ("CURRAL PARA BOVINOS", "", "VERDE"),
    ("CAMARA DE AR AGRICOLA TR15", "", "VERDE"),
    ("CALC AGRICOLA", "", "VERDE"),
])
def test_novas_regras_v13(produto, emitente, esperado):
    row = {"produto": produto, "natureza": "COMPRA", "cfop": "5102", "tipo": "nfe",
           "destinatario": "JOAO DA SILVA", "cpf": "11122233344", "emitente": emitente}
    assert classificar_nota(row, R, P).classif == esperado


def test_emitente_laboratorio_rural():
    row = {"produto": "ANALISE LABORATORIAL", "natureza": "SERVICO", "cfop": "5102", "tipo": "nfse",
           "destinatario": "JOAO DA SILVA", "cpf": "11122233344", "emitente": "CLINICA DO LEITE"}
    assert classificar_nota(row, R, P).classif == "VERDE"


@pytest.mark.parametrize("produto,emitente,esperado", [
    ("CONSULTA MEDICA", "CLINICA PARTICULAR", "VERMELHO"),
    ("EXAME DE RESSONANCIA", "HOSPITAL SAO JOAO", "VERMELHO"),
    ("SUPLEMENTO ALIMENTAR PROTEINA", "LOJA DE SUPLEMENTOS", "VERMELHO"),
    ("PIZZA GRANDE", "PIZZARIA", "VERMELHO"),
    ("STREAMING PREMIUM", "NETFLIX", "VERMELHO"),
    ("CAMISETA ESPORTIVA", "LOJA DE ESPORTES", "VERMELHO"),
    ("BICICLETA DE PASSEIO", "", "VERMELHO"),
    ("FILME PPF PARA VEICULO", "ESTETICA AUTOMOTIVA", "VERMELHO"),
    ("SOFA PARA SALA", "", "VERMELHO"),
    ("TELEVISAO 55 POLEGADAS", "", "VERMELHO"),
])
def test_categorias_pessoais_refinadas(produto, emitente, esperado):
    row = {"produto": produto, "natureza": "COMPRA", "cfop": "5102", "tipo": "nfe",
           "destinatario": "JOAO DA SILVA", "cpf": "11122233344", "emitente": emitente}
    assert classificar_nota(row, R, P).classif == esperado


@pytest.mark.parametrize("produto", [
    "SUPLEMENTO MINERAL BOVINO",
    "VACINA BOVINA",
    "MEDICAMENTO VETERINARIO",
])
def test_suplemento_e_medicamento_rural(produto):
    row = {"produto": produto, "natureza": "COMPRA", "cfop": "5102", "tipo": "nfe",
           "destinatario": "JOAO DA SILVA", "cpf": "11122233344", "emitente": "DISTRIBUIDORA AGROPECUARIA"}
    assert classificar_nota(row, R, P).classif != "VERMELHO"


@pytest.mark.parametrize("emitente,produto", [
    ("AMAZON SERVICOS DE VAREJO DO BRASIL LTDA", "DISPONIBILIZACAO, SEM CESSSAO"),
    ("MERCADO LIVRE", "PRODUTO SEM DESCRICAO CLARA"),
    ("SHOPEE BRASIL", "VENDA DE MERCADORIA"),
    ("NETFLIX ENTRETAINMENT", "STREAMING PREMIUM"),
])
def test_ecommerce_sem_descricao_pessoal(emitente, produto):
    row = {"produto": produto, "natureza": "VENDA", "cfop": "5102", "tipo": "nfe",
           "destinatario": "JOAO DA SILVA", "cpf": "11122233344", "emitente": emitente}
    assert classificar_nota(row, R, P).classif == "VERMELHO"


@pytest.mark.parametrize("produto,emitente", [
    ("CONSULTA MEDICA", "CLINICA PARTICULAR"),
    ("EXAME LABORATORIAL", "LABORATORIO CLINICO"),
    ("PROCEDIMENTO DERMATOLOGICO", "CLINICA DE ESTETICA"),
    ("ESCLEROTERAPIA", "CLINICA DE VEIAS"),
    ("FILME PPF PARA VEICULO", "ESTETICA AUTOMOTIVA"),
    ("INSTALACAO DE INSULFILM", "OFICINA DE PELICULAS"),
    ("BICICLETA DE PASSEIO", "LOJA ESPORTIVA"),
    ("TENIS ESPORTIVO", "LOJA ESPORTIVA"),
    ("CAMISETA E CALCA", "LOJA DE ROUPAS"),
    ("SUPLEMENTO ALIMENTAR PARA SER HUMANO", "LOJA DE SUPLEMENTOS"),
    ("PIZZA GRANDE", "PIZZARIA"),
    ("STREAMING PREMIUM", "NETFLIX"),
])
def test_classificacao_direta_pessoal(produto, emitente):
    row = {"produto": produto, "natureza": "COMPRA", "cfop": "5102", "tipo": "nfe",
           "destinatario": "JOAO DA SILVA", "cpf": "11122233344", "emitente": emitente}
    r = classificar_nota(row, R, P)
    assert r.classif == "VERMELHO"
    assert r.solicitar == "NÃO"


@pytest.mark.parametrize("produto,emitente,esperado", [
    ("ASICS MAGIC SPEED", "ASICS", "VERMELHO"),
    ("TENIS ESPORTIVO ASICS MAGIC SPEED", "LOJA DE ESPORTES", "VERMELHO"),
    ("VISTORIA VEICULAR", "ISO INSPECOES", "VERMELHO"),
    ("PORSCHE 911 CARRERA GTS", "MRH", "VERMELHO"),
    ("G4 VALET SERVICO AUTOMOTIVO", "G4 VALET", "VERMELHO"),
    ("APLICACAO DE PELICULA", "ESTETICA AUTOMOTIVA", "VERMELHO"),
    ("OBRA NA FAZENDA OLHOS D AGUA", "BARRA PROJETOS", "VERDE"),
])
def test_casos_reais_v17(produto, emitente, esperado):
    row = {"produto": produto, "natureza": "SERVICO" if "OBRA" in produto or "VISTORIA" in produto else "COMPRA",
           "cfop": "5102", "tipo": "nfse" if "OBRA" in produto or "VISTORIA" in produto else "nfe",
           "destinatario": "JOAO DA SILVA", "cpf": "11122233344", "emitente": emitente}
    assert classificar_nota(row, R, P).classif == esperado


@pytest.mark.parametrize("produto,emitente", [
    ("NITRATO SABORIZADO LARANJA E MORANGO 450G", "EMPRESA DE ALIMENTOS E BEBIDAS LTDA"),
    ("NITRATO SABORIZADO MORANGO", "SUPLEMENTOS LTDA"),
])
def test_nitrato_humano_saborizado(produto, emitente):
    row = {"produto": produto, "natureza": "VENDA", "cfop": "5102", "tipo": "nfe",
           "destinatario": "JOAO DA SILVA", "cpf": "11122233344", "emitente": emitente}
    r = classificar_nota(row, R, P)
    assert r.classif == "VERMELHO"
    assert r.solicitar == "NÃO"


def test_cancelada_mantem_linha_e_nao_solicita():
    r = classificar_nota({"produto": "SEMENTE", "natureza": "VENDA", "cfop": "5102", "tipo": "nfe", "status": "Cancelada"}, R, P)
    assert (r.classif, r.solicitar) == ("VERDE", "NÃO") and "CANCELADA" in r.motivo


def test_frete_tomador():
    base = {"tipo": "cte", "natureza": "", "produto": "", "cfop": "5353"}
    assert classificar_nota({**base, "destinatario": "TERCEIRO", "cpf": "99988877766"}, R, P).solicitar == "NÃO"
    assert classificar_nota({**base, "destinatario": "JOAO DA SILVA", "cpf": "11122233344"}, R, P).solicitar == "VERIFICAR"
    sem_produtor = classificar_nota({**base, "destinatario": "X", "cpf": "1"}, R, Produtor())
    assert sem_produtor.solicitar == "VERIFICAR"
