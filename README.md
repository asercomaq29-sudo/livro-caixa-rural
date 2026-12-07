# Livro Caixa Rural – Triagem do Monitor Fiscal

Lê a planilha do Monitor Fiscal (notas ainda não escrituradas), cruza com os XMLs (opcional) e gera um Excel com
5 abas para o setor de Livro Caixa saber **o que solicitar ao cliente**.

> É uma ferramenta de **triagem**, não decisão fiscal. A dedutibilidade depende de a despesa ser necessária à atividade rural;
> tudo que cai em LARANJA exige revisão humana.

## Instalação

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                        # CLI
pip install -r requirements-web.txt                    # + interface web (opcional)
```

## Uso

```bash
# 1. copie e edite o cadastro do cliente
cp config/cliente_exemplo.json config/cliente_fulano.json

# 2. rode
python app_livro_caixa.py -p monitor.xlsx -x xmls.zip -c config/cliente_fulano.json -o resultado.xlsx

# só planilha (sem XML)
python app_livro_caixa.py -p monitor.xlsx -c config/cliente_fulano.json

# interface web
streamlit run app_web.py
```

Opções: `--produtor-nome`, `--produtor-doc`, `--fazenda`, `--pessoal`, `--cep-fazenda`, `--cep-pessoal` (sobrescrevem o JSON),
`--regras arquivo.json`, `--aba`, `--debug-endereco` (acrescenta colunas de conferência).
`-x` aceita ZIP, pasta ou XML.

### Cadastro do cliente (`config/*.json`)

| Campo | Para quê |
|---|---|
| `produtor.documento` / `produtor.nome` | Identificar se o produtor é destinatário/**tomador** do frete |
| `enderecos.fazenda` | Termos do endereço da propriedade (palavra inteira; `TERMO*` aceita sufixo) |
| `enderecos.pessoal` | Termos do endereço residencial |
| `enderecos.ceps_fazenda` / `ceps_pessoal` | Alternativa/reforço por CEP |

Os arquivos `config/*.json` (exceto o exemplo) estão no `.gitignore`: **não suba dados de clientes para o repositório.**

## Como classifica

Ordem das regras (a primeira que casa vence): **Frete → Remessa → Pessoal/Rural → Grãos → Uso misto → Dúvida**.

| Cor | Aba | Solicitar |
|---|---|---|
| Verde | 1_Solicitar_Cliente | SIM |
| Amarelo | 2_Remessa | NÃO |
| Vermelho | 3_Despesa_Pessoal | NÃO |
| Azul | 4_Frete | NÃO (destinatário/tomador terceiro) ou VERIFICAR (produtor é destinatário/tomador) |
| Laranja | 5_Duvida | VERIFICAR |

- **Termos claros** (semente, defensivo, ração…) → VERDE. **Termos de uso misto** (combustível, óleo, bateria, cimento, medicamento…)
  → LARANJA, e só viram VERDE com indício rural no texto (ex.: "vacina **bovina**", "bateria **trator**") ou se o XML provar
  **entrega na propriedade**.
- **Identificação pelo documento:** além da planilha, o XML da NF-e fornece descrição, código comercial, NCM e GTIN dos itens.
  Produtos identificados como pessoais (por exemplo, pão de mel proteico e cápsulas Fortado VL) vão direto para VERMELHO.
  Serviços/obras expressamente destinados à fazenda ou a uma instalação produtiva podem ir para VERDE, mesmo com descrição
  genérica como manutenção ou modificação.
- **Dúvidas específicas:** quando a natureza é conhecida mas falta destinação, a observação pergunta pelo dado necessário
  (equipamento, veículo, local de instalação ou finalidade). Código/NCM/GTIN sem descrição suficiente são informados na pergunta
  para permitir conferência do nome comercial no catálogo ou ficha do fabricante.
- **Pessoal identificado:** conteúdo digital de leitura, fórmula manipulada, exame toxicológico para CNH, utensílios domésticos
  e produtos/serviços expressamente ligados a piscinas são classificados como pessoais. Peças e serviços identificados com o
  mesmo veículo, mas sem indicação de uso particular ou rural, permanecem em VERIFICAR com uma confirmação compartilhada sobre
  a utilização desse veículo.
- **Endereço (XML):** usa `<entrega>` quando existir, senão o endereço do destinatário. VERDE com endereço residencial → VERMELHO,
  exceto quando o produto for essencialmente rural ou o documento declarar expressamente a destinação rural. LARANJA com endereço
  residencial **não** é rebaixada (não se presume): só recebe observação. Endereço residencial e ausência de IE, isoladamente,
  não definem a finalidade.
- **Dedutibilidade:** VERDE indica finalidade rural, mas não conclui que o valor seja dedutível; benfeitorias, investimentos e bens
  duráveis exigem análise contábil e fiscal separada.
- **Frete:** detectado por tipo `cte`, CFOP 5.351–5.359/6.351–6.359 ou NFSe de transporte. O tomador é lido do XML do CTe
  (`toma3`/`toma4`) quando disponível.
- **Cancelada/denegada** (coluna Status ou evento de cancelamento no XML): a linha é mantida, `Solicitar = NÃO` e o motivo avisa.
- Divergências (CFOP de remessa com natureza de venda; termos pessoais e rurais na mesma nota) → LARANJA.

Ajustes por cliente sem mexer no código: `--regras minhas_regras.json` com as mesmas chaves de
`livro_caixa/regras_padrao.json` (substitui a lista) ou `chave_extra` (acrescenta). Exemplo: `{"rural_produto_extra": ["SAL MINERAL"]}`.

## Saída

Abas na ordem acima, sem aba de resumo. Colunas: **Data de Emissão** (data real, `DD/MM/AAAA`) + colunas originais + **Classificação,
Solicitar, Motivo / Observação**. Linha inteira colorida, ordenada da mais recente para a mais antiga, filtro e cabeçalho congelado.
Chave, CNPJ, CPF, IE, NCM e CFOP são gravados como texto; Valor como número.

A data de emissão vem da planilha; se ela não tiver essa coluna, vem do XML (notas sem XML ficam sem data e vão para o fim).
O resumo no terminal lista notas sem XML, XMLs ilegíveis/duplicados/não usados e avisos.

## Testes

```bash
pip install -r requirements-dev.txt && pytest -q
```

## Publicação

**Código (GitHub):** `git init && git add . && git commit -m "v1.0.0"`, depois crie o repositório **privado** e dê push.
O workflow `.github/workflows/tests.yml` roda os testes a cada push.

**Interface web:** `streamlit run app_web.py` (rede interna do escritório) ou Streamlit Community Cloud
(*New app → repositório → `app_web.py`*; usa `requirements-web.txt` – renomeie para `requirements.txt` ou configure no deploy).
Notas fiscais contêm dados pessoais (LGPD): publique **privado**, com login (Streamlit Cloud: *Share → só convidados*) e HTTPS.
O app processa tudo em memória e não grava arquivos, mas o hospedeiro continua recebendo os dados.

## Limitações conhecidas

- A classificação é por palavras-chave: ajuste as listas conforme a realidade de cada carteira de clientes.
- NFSe não tem chave de acesso padrão, então não há cruzamento de endereço com XML para elas.
- Se o Monitor trouxer uma linha por item, uma mesma nota pode aparecer em abas diferentes.
