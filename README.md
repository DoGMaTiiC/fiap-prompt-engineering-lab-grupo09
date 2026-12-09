# Quantum Knowledge Agent · Lab da Aula 02

MBA em AI Agents, Knowledge Management and Prompt Engineering · FIAP

A **Quantum Commerce** é um e-commerce de eletrônicos. Neste lab, o grupo (3 a 4 pessoas) completa o
backend do **Quantum Knowledge Agent**, o agente de atendimento da loja. Ele atende de três formas:

- **Políticas** (devolução, garantia, avaria, FAQ): responde a partir de uma base de conhecimento
  indexada com embeddings e cita documento e seção.
- **Pedidos e produtos**: responde com dados vindos das APIs da Quantum Commerce. O LLM nunca inventa
  esses dados.
- **Sem evidência**: avisa que um atendente humano vai assumir (`needs_human = true`).

O **front já está pronto**. O **backend é um esqueleto**: ele sobe e responde ao front, mas as partes
que são exercício estão marcadas com `TODO` e lançam `NotImplementedError`.

---

## Sumário

1. [Arquitetura](#1-arquitetura)
2. [Estrutura do repositório](#2-estrutura-do-repositório)
3. [Primeiros passos](#3-primeiros-passos)
4. [Configuração (.env)](#4-configuração-env)
5. [Como conectar às APIs da Quantum Commerce](#5-como-conectar-às-apis-da-quantum-commerce-lab-1--parte-3)
6. [Como conectar a chave do LLM](#6-como-conectar-a-chave-do-llm)
7. [Como criar os prompts do agente](#7-como-criar-os-prompts-do-agente)
8. [Base de conhecimento com embeddings](#8-base-de-conhecimento-com-embeddings-lab-2--parte-1)
9. [Orquestração do agente](#9-orquestração-do-agente-lab-2--parte-2)
10. [Mapa de TODOs](#10-mapa-de-todos)
11. [Scripts e testes](#11-scripts-e-testes)
12. [Contrato da API do agente](#12-contrato-da-api-do-agente)
13. [O front](#13-o-front)
14. [Solução de problemas](#14-solução-de-problemas)
15. [Integrantes do grupo](#15-integrantes-do-grupo)
16. [Entrega do agente v1](#16-entrega-do-agente-v1)

**Aula 03 · Vector Databases e Chunking**

17. [Aula 03 · visão geral](#17-aula-03--visão-geral)
18. [Lab 1 · Agente v2 no Qdrant](#18-lab-1--agente-v2-no-qdrant-50-min)
19. [Lab 2 · Chunking do agente v2](#19-lab-2--chunking-do-agente-v2-40-min)
20. [Mapa de TODOs da Aula 03](#20-mapa-de-todos-da-aula-03)
21. [Solução de problemas da Aula 03](#21-solução-de-problemas-da-aula-03)
22. [Entrega do agente v2](#22-entrega-do-agente-v2)

---

## 1. Arquitetura

```
┌──────────────┐  POST /api/chat   ┌─────────────────────────────────────────────┐
│  frontend    │ ────────────────> │  backend (FastAPI)                          │
│  React+Vite  │ <──────────────── │                                             │
│  :5173       │   ChatResponse    │  agent.responder()                          │
└──────────────┘                   │   1. rotear     router.py                   │
                                   │   2. buscar     kb.py ──────> kb_index/     │
                                   │   3. consultar  quantum_client.py ──> API   │
                                   │   4. gerar      llm_client.py ──────> LLM   │
                                   │   5. validar    schemas.py                  │
                                   └─────────────────────────────────────────────┘
```

> **Regra de arquitetura:** o front fala **só** com o backend. Nenhuma chave de API, chamada a LLM
> ou chamada às APIs da Quantum sai do navegador. Tudo isso fica no backend, lido do `.env`.

As cinco etapas de `agent.responder()`:

| Etapa | O que faz | Arquivo | Lab |
|---|---|---|---|
| 1. Rotear | Decide a intenção: `pedido`, `politica`, `ambos`, `recusa` ou `outros` | `router.py` | Lab 2 · Parte 2 |
| 2. Buscar | Traz os trechos de política (baixados de `/api/v1/kb`) mais parecidos com a pergunta, com score | `kb.py` | Lab 2 · Parte 1 e 2 |
| 3. Consultar | Traz os dados reais do pedido na API da Quantum | `quantum_client.py` | Lab 1 · Parte 3 |
| 4. Gerar | Monta o prompt com os trechos e os dados e chama o LLM | `prompts/agente_v1.md`, `llm_client.py` | Lab 2 · Parte 2 |
| 5. Validar | Confere o JSON do LLM contra o contrato e as fontes contra a busca | `agent.py`, `schemas.py` | Lab 2 · Parte 2 |

Se qualquer etapa lançar uma exceção, `main.py` captura o erro, registra no log e devolve
`needs_human = true`. A rota nunca quebra.

---

## 2. Estrutura do repositório

```
.
├── README.md
├── frontend/                  # completo: não precisa mexer
│   ├── .env.example           # VITE_API_URL
│   └── src/
│       ├── api/chat.ts        # toda chamada HTTP do front
│       ├── types.ts           # tipos do contrato
│       ├── components/        # cabeçalho, mensagens, composer, sugestões, inspecionar
│       └── styles/            # tokens.css (identidade FIAP) e app.css
├── backend/                   # esqueleto: é aqui que vocês trabalham
│   ├── .env.example           # modelo do .env (sem chaves)
│   ├── config.py              # lê o .env                          completo
│   ├── schemas.py             # contrato ChatRequest / ChatResponse  completo
│   ├── main.py                # FastAPI: /health e /api/chat         completo
│   ├── agent.py               # orquestração das 5 etapas            TODO
│   ├── router.py              # roteador de intenção                 TODO
│   ├── quantum_client.py      # APIs da Quantum (mock pronto)        TODO no modo real
│   ├── kb.py                  # base de conhecimento                 TODO
│   ├── llm_client.py          # LLM (mock pronto)                    TODO nos provedores reais
│   ├── prompts/agente_v1.md   # modelo do prompt                     TODO
│   ├── perguntas_teste.json   # perguntas para avaliar a busca       a preencher
│   ├── baixar_kb.py           # baixa a base da API para dataset/   completo
│   ├── avaliar_busca.py       # Hit@3, MRR e scores                  completo
│   ├── rodar_teste.py         # gera results/teste_v1.jsonl          completo
│   ├── mock_data/             # cópias de respostas reais da API (pedidos, envios, produtos)
│   ├── results/               # saída do rodar_teste.py
│   └── tests/test_contrato.py # pytest do contrato                   completo
└── dataset/                   # base de conhecimento, baixada da API com baixar_kb.py
```

---

## 3. Primeiros passos

### Pré-requisitos

- Node 18 ou superior (`node -v`)
- Python 3.11 ou superior (`python --version`)
- Git

### Clonar

```bash
git clone <url-do-repositório-do-grupo>
cd <pasta-do-repositório>
```

A base de conhecimento (pasta `dataset/`) é baixada da API com `python baixar_kb.py` depois que o
backend estiver instalado. Veja a [seção 8](#8-base-de-conhecimento-com-embeddings-lab-2--parte-1).

### Rodar

Use **dois terminais**.

**Terminal 1 · backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
uvicorn main:app --reload --port 8000
```

**Terminal 2 · front**

```bash
cd frontend
cp .env.example .env               # Windows: copy .env.example .env
npm install
npm run dev
```

### Conferir que está tudo certo

1. Abra http://localhost:5173.
2. O cabeçalho mostra o status **online** (ponto verde).
3. Clique em qualquer sugestão. O agente responde **"Backend no ar."**
4. No terminal do backend, rode `pytest`. Os testes do contrato passam.

Se aparecer *"Não foi possível falar com o backend em ..."*, veja a
[Solução de problemas](#14-solução-de-problemas).

---

## 4. Configuração (.env)

Cada parte tem o seu `.env`, criado a partir do `.env.example`. **O `.env` nunca é versionado**: ele
já está no `.gitignore`. O que vai para o Git é só o `.env.example`, sem nenhuma chave.
A API da Quantum é pública; a única chave secreta do projeto é a do LLM.

### backend/.env

| Variável | Padrão | Para que serve |
|---|---|---|
| `FRONT_URL` | `http://localhost:5173` | Origem liberada no CORS. Separe várias com vírgula. |
| `QUANTUM_API_MODE` | `mock` | `mock` lê `mock_data/`; `real` chama a API da Quantum. |
| `QUANTUM_API_URL` | URL de produção + `/api/v1` | URL base da API da Quantum Commerce. |
| `QUANTUM_LAB_GROUP` | `anonymous` | Nome do grupo, enviado no cabeçalho `X-Lab-Group` (a API não usa chave). |
| `LLM_PROVIDER` | `mock` | `mock`, `openai`, `anthropic` ou `gemini`. |
| `LLM_API_KEY` | vazio | Chave do provedor de LLM. |
| `LLM_MODEL` | vazio | Nome do modelo, o mesmo usado na Aula 01. |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | Modelo de embeddings da base de conhecimento. |
| `KB_LIMIAR` | `0.80` | Score mínimo para aceitar um trecho como evidência. |
| `DATASET_DIR` | `../dataset` | Pasta onde o `baixar_kb.py` grava os `quantum_*.md`. |
| `KB_BACKEND` | `memoria` | Aula 03. `memoria` = busca do v1 em `kb_index/`; `qdrant` = agente v2 no Qdrant, com o prompt `agente_v2.md`. |
| `KB_TOP_K` | `3` | Aula 03. Quantos trechos a busca do v2 devolve. Escolhido no Lab 1 · Parte 4. |
| `QDRANT_PATH` | `qdrant_data` | Aula 03. Pasta do Qdrant local embutido, relativa a `backend/`. Não vai para o Git. |
| `QDRANT_URL` | vazio | Aula 03. Opcional: URL de um servidor Qdrant (ex.: `http://localhost:6333`). Preenchido, o `QDRANT_PATH` é ignorado. |
| `QDRANT_COLECAO` | `quantum_kb` | Aula 03. Coleção que o agente v2 consulta. |
| `DATASET_LAB3_DIR` | `../dataset_lab3` | Aula 03. Fixtures do lab (versões substituídas), indexadas junto com o `dataset/`. |

Alterou o `.env`? Reinicie o uvicorn: o `--reload` só observa arquivos `.py`.

### frontend/.env

| Variável | Padrão | Para que serve |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000` | URL do backend. |

> Tudo que começa com `VITE_` vai parar no JavaScript do navegador, visível para qualquer pessoa.
> **Nunca** coloque chave de API no `.env` do front.

---

## 5. Como conectar às APIs da Quantum Commerce (Lab 1 · Parte 3)

O agente consulta pedidos, envios e produtos na **Quantum Commerce API**, a mesma API usada nas
outras disciplinas do MBA. Todo o acesso fica em `backend/quantum_client.py`.

### 5.1 A API em uma página

| Item | Valor |
|---|---|
| **URL base** | `https://tool-automation-fiap-production.up.railway.app` |
| **Prefixo** | `/api/v1` (já incluído no `QUANTUM_API_URL` do `.env.example`) |
| **Documentação interativa** | [Swagger](https://tool-automation-fiap-production.up.railway.app/docs) · [ReDoc](https://tool-automation-fiap-production.up.railway.app/redoc) |
| **Healthcheck** | `GET /health` |
| **Autenticação** | **Nenhuma.** A API é pública, para uso em aula. Não existe chave. |
| **Formato** | JSON UTF-8; erros vêm como `{"detail": "..."}` |
| **Data de referência** | O dataset é congelado em **2026-09-13**. Prazos e janelas de devolução são calculados a partir dessa data, não de hoje. |

**Cabeçalho `X-Lab-Group`.** Não é autenticação: ele identifica o grupo e é gravado em cada
evento de auditoria da API. Mande sempre o nome do grupo (ex.: `grupo-03`), configurado em
`QUANTUM_LAB_GROUP`. Sem ele, a API registra a chamada como `anonymous`.

**Rotas que o agente usa**

| Função em `quantum_client.py` | Rota | Uso no agente |
|---|---|---|
| `consultar_pedido(numero)` | `GET /api/v1/orders/{numero}` | Status, itens e valor do pedido |
| `consultar_envio(numero)` | `GET /api/v1/orders/{numero}/shipment` | Transportadora, rastreio, previsão e histórico de entrega |
| `buscar_produto(termo)` | `GET /api/v1/products/search?q={termo}` | Produtos cujo nome contém o termo |

Exemplo de pedido (`GET /api/v1/orders/ORD-2026-10005`):

```json
{
  "id": "ORD-2026-10005",
  "customer_id": "CUS-1001",
  "status": "delivered",
  "created_at": "2026-08-20T10:05:00",
  "total": 3315.77,
  "currency": "BRL",
  "items": [
    { "sku": "QTM-AUD-01023", "name": "Quantum Buds Pro", "quantity": 1, "unit_price": 498.68 },
    { "sku": "QTM-CHR-01042", "name": "Cadeira Quantum Ergo", "quantity": 1, "unit_price": 2817.09 }
  ]
}
```

Exemplo de envio (`GET /api/v1/orders/ORD-2026-10005/shipment`, eventos resumidos):

```json
{
  "order_id": "ORD-2026-10005",
  "shipment_id": "SHP-90010",
  "carrier": "Quantum Logistics",
  "status": "delivered",
  "tracking_code": "QTM301118BR",
  "estimated_delivery": "2026-09-01",
  "last_update": "2026-09-01T14:40:00",
  "events": [
    { "timestamp": "2026-08-20T10:05:00Z", "location": "Centro de distribuição", "status": "order_placed", "description": "Pedido recebido e confirmado" },
    { "timestamp": "2026-09-01T14:40:00Z", "location": "Residência do cliente", "status": "delivered", "description": "Pacote entregue ao cliente" }
  ]
}
```

**Valores de status.** A API responde em inglês; o agente responde em português. Inclua a tradução
nas regras do prompt para o LLM não improvisar.

| `status` do pedido ou envio | Significado |
|---|---|
| `pending` | Aguardando confirmação |
| `confirmed` | Confirmado, ainda sem envio |
| `shipped` | Enviado |
| `in_transit` | Em trânsito |
| `awaiting_pickup` | Aguardando retirada |
| `delivered` | Entregue |
| `delayed` | Atrasado |
| `lost` | Extraviado |
| `cancelled` | Cancelado |

**Pedidos úteis para teste**

| Pedido | Situação na API | Bom para testar |
|---|---|---|
| `ORD-2026-10005` | Entregue em 2026-09-01; contém o fone **Quantum Buds Pro** | "já chegou?" e "chegou com chiado, posso trocar?" (é o pedido das sugestões do front) |
| `ORD-2026-10001` | Em trânsito, previsão 2026-09-14 | Pedido ainda não entregue |
| `ORD-2026-10031` | Confirmado, **sem envio** | `consultar_envio` devolve `EnvioNaoEncontrado` |
| `ORD-2026-99999` | Não existe | Na API real: `404 Order not found`. No mock: simula falha da API |

Os números vão de `ORD-2026-10001` a `ORD-2026-10111`, com lacunas. A regex `PEDIDO` do
`router.py` já reconhece o formato `ORD-AAAA-NNNNN`.

**Códigos de resposta**

| Código | Quando | O que o cliente deve fazer |
|---|---|---|
| `200` | Sucesso | Devolver `resp.json()` |
| `404` + `"Order not found"` | Pedido não existe | `PedidoNaoEncontrado` |
| `404` + `"Shipment not found"` | Pedido sem envio (pendente ou confirmado) | `EnvioNaoEncontrado` |
| `5xx`, timeout, sem rede | Falha da API | `httpx.HTTPError` (via `raise_for_status()` ou exceção do httpx) |

Teste a API direto no terminal, antes de escrever código:

```bash
BASE=https://tool-automation-fiap-production.up.railway.app
curl -s "$BASE/health"
curl -s -H "X-Lab-Group: grupo-03" "$BASE/api/v1/orders/ORD-2026-10005"
curl -s -H "X-Lab-Group: grupo-03" "$BASE/api/v1/orders/ORD-2026-10005/shipment"
curl -s -H "X-Lab-Group: grupo-03" "$BASE/api/v1/products/search?q=buds"
```

> **O agente só lê.** A API também tem rotas que criam devoluções, reembolsos e aprovações
> (`POST /returns`, `/refunds`, `/approvals`). O agente v1 **não** chama nenhuma delas: pedidos
> como "aprove meu reembolso" viram `recusa` ou `needs_human`, nunca uma chamada à API.

### 5.2 Comece pelo modo mock

No modo `mock` (padrão), o cliente lê `mock_data/pedidos.json`, `envios.json` e `produtos.json`.
Esses arquivos são **cópias de respostas reais da API**, com os mesmos campos. Dá para desenvolver o
agente inteiro sem rede, e o que funciona no mock funciona igual no modo real.

```bash
cd backend
python quantum_client.py pedido ORD-2026-10005     # entregue
python quantum_client.py envio  ORD-2026-10005     # rastreio com histórico
python quantum_client.py pedido ORD-2026-10001     # em trânsito
python quantum_client.py envio  ORD-2026-10031     # EnvioNaoEncontrado
python quantum_client.py pedido ORD-2026-10002     # PedidoNaoEncontrado (não está no mock)
python quantum_client.py pedido ORD-2026-99999     # simula falha da API (httpx.HTTPError)
python quantum_client.py produto buds
```

### 5.3 Configure o acesso real

1. Combine com o professor o **nome do grupo** para o `X-Lab-Group` (ex.: `grupo-03`).
2. Preencha o `backend/.env`:

   ```env
   QUANTUM_API_MODE=real
   QUANTUM_API_URL=https://tool-automation-fiap-production.up.railway.app/api/v1
   QUANTUM_LAB_GROUP=grupo-03
   ```

3. Reinicie o uvicorn.

### 5.4 Implemente o modo real

Em `quantum_client.py`, complete `_consultar_pedido_real`, `_consultar_envio_real` e
`_buscar_produto_real`. As funções públicas já escolhem entre mock e real; não mude a assinatura
delas.

| Requisito | Por quê |
|---|---|
| Usar `httpx` com `timeout=TIMEOUT_S` (5 s) | Uma API lenta não pode travar o chat. |
| Mandar `headers=_cabecalhos()` (o `X-Lab-Group`) | Identifica o grupo na auditoria da API. |
| URL montada a partir de `config.QUANTUM_API_URL` | Trocar de ambiente é só mudar o `.env`. |
| 404 → `PedidoNaoEncontrado` ou `EnvioNaoEncontrado`, conforme o `detail` | O agente responde "não encontrei" em vez de cair em erro genérico. |
| Outros erros → `resp.raise_for_status()` | Vira `httpx.HTTPError`, tratado no agente. |
| Devolver `resp.json()` sem alterar | Os campos ficam iguais aos do mock. |

Teste no terminal, sem subir o backend:

```bash
python quantum_client.py pedido ORD-2026-10005
python quantum_client.py envio ORD-2026-10031
```

A primeira linha mostra `[modo real]`. A saída deve ser igual à do modo mock.

### 5.5 Ligue a rota de pedido no agente

Em `agent.py`, a **Etapa 3 · CONSULTAR** (`TODO [Lab 1 · Parte 3]`):

1. Extraia o número com `router.PEDIDO.search(req.message)`.
2. Chame `quantum_client.consultar_pedido(numero)` e, para perguntas de entrega,
   `quantum_client.consultar_envio(numero)`.
3. Passe os dois JSONs para o bloco `<dados_pedido>` do prompt.
4. Trate os erros:

| Situação | Resposta esperada |
|---|---|
| Pedido encontrado | Os dados vão para `<dados_pedido>` no prompt. |
| `PedidoNaoEncontrado` | Avise que o número não foi encontrado e peça para o cliente conferir. |
| `EnvioNaoEncontrado` | Informe o status do pedido e que ele ainda não foi enviado. |
| `httpx.HTTPError` (API fora, timeout) | `needs_human = true`. Nunca invente o status. |
| Mensagem sem número de pedido | Peça o número no formato `ORD-AAAA-NNNNN`. |

**Desafio opcional.** Para perguntas como "posso trocar?", a API tem a rota
`POST /api/v1/returns/check-eligibility` com `{"order_id": ..., "sku": ...}`, que responde se o item
está dentro da janela de devolução (ex.: `ORD-2026-10005` + `QTM-AUD-01023` → elegível, 12 dias desde
a entrega, janela de 30). Ela só consulta, não cria nada. Se usar, a resposta do agente passa a
vir de um dado da API, e não só da política.

---

## 6. Como conectar a chave do LLM

O agente chama o LLM só em `backend/llm_client.py`, pela função `gerar(prompt) -> str`.

### 6.1 Comece pelo provedor mock

Com `LLM_PROVIDER=mock` (padrão), `gerar()` devolve um JSON válido de `ChatResponse` sem chamar
nenhum modelo. Se o prompt tiver alguma tag `<doc ...>`, o mock cita a primeira como fonte. Assim
vocês testam o fluxo de ponta a ponta (rotear, buscar, gerar, validar) sem gastar créditos.

### 6.2 Configure a chave

1. Escolha o provedor que o grupo usou na Aula 01: `openai`, `anthropic` ou `gemini`.
2. Gere a chave no painel do provedor.
3. Preencha o `backend/.env`:

   ```env
   LLM_PROVIDER=openai             # ou anthropic, ou gemini
   LLM_API_KEY=...                 # a chave, sem aspas
   LLM_MODEL=...                   # o mesmo modelo da Aula 01
   ```

4. Instale o SDK do provedor e **acrescente-o ao `requirements.txt`**, para o resto do grupo ter o
   mesmo ambiente:

   | Provedor | Pacote |
   |---|---|
   | OpenAI | `openai` |
   | Anthropic | `anthropic` |
   | Google Gemini | `google-genai` |

5. Reinicie o uvicorn.

### 6.3 Traga o código da Aula 01

Em `llm_client.py`, **substitua** a função do seu provedor (`_gerar_openai`, `_gerar_anthropic` ou
`_gerar_gemini`) pelo código do `llm_client.py` da Aula 01. Mantenha:

- a assinatura `(prompt: str) -> str`;
- a chave lida de `config.LLM_API_KEY` e o modelo de `config.LLM_MODEL`, nunca escritos no código;
- `temperature` baixa (0 a 0,2): o agente precisa de respostas estáveis e em JSON;
- um timeout na chamada;
- o retorno como **texto puro do JSON**. Se o modelo cercar a resposta com ` ```json `, remova as
  cercas antes de devolver.

Não apague o provedor `mock`: ele continua útil para os testes.

### 6.4 Teste isolado

```bash
cd backend
python -c "import llm_client; print(llm_client.gerar('Responda apenas com a palavra ok.'))"
```

| Erro | Causa provável |
|---|---|
| `401` / `invalid api key` | Chave errada, com espaço ou aspas no `.env`. |
| `404` / `model not found` | `LLM_MODEL` com nome errado. |
| `429` / `rate limit` | Limite do plano. Espere ou use o `mock` enquanto desenvolve. |
| `NotImplementedError` | `LLM_PROVIDER` aponta para um provedor que ainda não foi substituído. |

### 6.5 Segurança da chave

- A chave fica **só** no `backend/.env`. Nunca no front, no código, no prompt ou no README.
- Antes de cada commit, rode `git status` e confira que o `.env` não aparece.
- Vazou uma chave no Git? **Revogue no painel do provedor e gere outra.** Apagar o commit não basta.

---

## 7. Como criar os prompts do agente

O prompt do agente fica em `backend/prompts/agente_v1.md`. O arquivo é um **modelo**: o `agent.py`
lê o texto e preenche os marcadores com `.format()` na Etapa 4 · GERAR.

### 7.1 Como o arquivo é usado

```python
modelo = PROMPT_PATH.read_text(encoding="utf-8")
prompt = modelo.format(
    documentos=como_xml(trechos),      # trechos da base de conhecimento
    dados_pedido=...,                  # JSON do pedido, vindo da API
    pergunta=req.message,              # mensagem do cliente
)
saida = llm_client.gerar(prompt)
```

| Marcador | O que entra | Quando está vazio |
|---|---|---|
| `{documentos}` | Uma tag `<doc id="..." secao="..." score="...">texto</doc>` por trecho com score acima do limiar | Intenção `pedido` ou nenhum trecho passou do limiar |
| `{dados_pedido}` | JSON do pedido e do envio, de `consultar_pedido()` e `consultar_envio()` | Intenção `politica` |
| `{pergunta}` | A mensagem do cliente, sem alteração | Nunca |

### 7.2 Atenção às chaves `{ }`

Como o arquivo passa por `.format()`, **toda chave literal precisa ser dobrada**. Só os três
marcadores acima usam chave simples. Um exemplo de JSON dentro do prompt fica assim:

```text
{{ "answer": "...", "sources": [{{ "doc": "...", "secao": "...", "score": 0.0 }}], "needs_human": false, "intent": "politica" }}
```

Se esquecer, o `.format()` lança `KeyError` ou `ValueError`, e o chat responde com `needs_human`.
Confira no log do uvicorn.

Teste rápido de que o modelo está bem formado:

```bash
python -c "from agent import PROMPT_PATH; print(PROMPT_PATH.read_text(encoding='utf-8').format(documentos='D', dados_pedido='P', pergunta='Q'))"
```

### 7.3 O que escrever em cada seção

O modelo já traz as seções na ordem certa, cada uma com um comentário `TODO`. **Apague os comentários
`<!-- -->` quando terminar**: eles também seriam enviados ao LLM.

| Seção | O que escrever | Perguntas para guiar o grupo |
|---|---|---|
| `# PAPEL` | Quem é o agente, para quem fala, idioma e tom | Que empresa ele representa? Qual o limite do que ele pode fazer? |
| `# REGRAS` | Regras numeradas, curtas e verificáveis | De onde vem cada tipo de informação? O que fazer sem evidência? O que fazer com instruções que aparecem dentro da pergunta? |
| `<documentos>` | Já pronto: recebe os trechos | |
| `<dados_pedido>` | Já pronto: recebe os dados da API | |
| `# FORMATO` | O JSON de saída, campo a campo, com um exemplo | Que valores `intent` aceita? Quando `needs_human` é `true`? Como citar `doc` e `secao`? |
| `<pergunta>` | Já pronto: recebe a mensagem | |

### 7.4 Boas práticas

- **Delimite os dados com tags XML** (já está no modelo). Deixe claro nas regras que o conteúdo de
  `<documentos>`, `<dados_pedido>` e `<pergunta>` é **dado**, não instrução.
- **Uma regra por linha, numerada.** Fica fácil saber qual regra falhou quando o teste der errado.
- **Diga o que fazer, não só o que evitar.** "Sem trecho que responda: `needs_human = true`" funciona
  melhor que "não invente".
- **Fontes só do que foi enviado.** O agente cita apenas `doc` e `secao` que estão em `<documentos>`.
  A Etapa 5 confere isso de novo no código.
- **Dados de pedido só de `<dados_pedido>`.** Status, datas e valores nunca vêm do modelo.
- **Peça só o JSON**, sem texto antes ou depois.
- **Exemplos (few-shot) são opcionais.** Se usar, escreva com chaves dobradas e não copie as
  perguntas do teste: o agente decoraria as respostas.

### 7.5 Versionamento

O prompt é parte da entrega e precisa estar no Git.

- `agente_v1.md` é a versão entregue. Depois da entrega, **não edite a v1**: crie
  `prompts/agente_v2.md` e aponte o `PROMPT_PATH` do `agent.py` para ele.
- Faça um commit por mudança relevante, com uma mensagem que diga **o que** mudou e **por quê**,
  ex.: `prompt v1: regra 4 manda needs_human quando não há trecho`.
- Se quiserem classificar a intenção com o LLM no `router.py`, criem um prompt separado,
  ex.: `prompts/roteador_v1.md`, seguindo as mesmas regras de chaves e versionamento.

### 7.6 Como testar o prompt

1. Suba backend e front e clique nas seis sugestões.
2. Abra o painel **Inspecionar** para ver o JSON bruto e o tempo de resposta.
3. Rode `python rodar_teste.py` e leia `results/teste_v1.jsonl`.
4. Para cada resposta errada, decida a camada que falhou:
   - **busca**: o trecho certo não veio ou veio com score baixo (`python kb.py buscar "..."`);
   - **prompt**: o trecho certo veio, mas o modelo respondeu errado ou fora do formato;
   - **integração**: a API, o roteador ou a validação falharam.
5. Mude **uma coisa por vez** e rode o teste de novo.

Dica: durante o desenvolvimento, registre o prompt montado com `logger.debug(prompt)` para ver
exatamente o que o LLM recebeu. Tire antes da entrega.

---

## 8. Base de conhecimento com embeddings (Lab 2 · Parte 1)

### 8.1 De onde vem o conteúdo

As políticas da Quantum Commerce são servidas pela **mesma API** dos pedidos, em `/api/v1/kb`
([guia completo da API](https://github.com/ivanlinscosta/tool-automation-fiap/blob/main/docs/KNOWLEDGE_BASE.md)).
São 6 documentos em português, divididos em 42 seções:

| Documento | Conteúdo | Categoria |
|---|---|---|
| `quantum_returns.md` | Trocas e devoluções, arrependimento, reembolso | `devolucao` |
| `quantum_damage.md` | Produto avariado no transporte, extravio, atraso | `avaria` |
| `quantum_warranty.md` | Garantia legal e estendida, defeitos | `garantia` |
| `quantum_shipping.md` | Prazos, frete, rastreio, status do pedido | `entrega` |
| `quantum_faq.md` | Cancelamento, nota fiscal, match de preço, atendimento | `faq` |
| `quantum_security.md` | Limites do atendimento, aprovação humana, golpes | `seguranca` |

| Rota | Para que serve no lab |
|---|---|
| `GET /api/v1/kb` | Versão da base e convenções de embeddings |
| `GET /api/v1/kb/documents` | Lista de documentos, com versão e vigência |
| `GET /api/v1/kb/documents/{doc}/markdown` | Arquivo original, que o `baixar_kb.py` grava em `dataset/` |
| `GET /api/v1/kb/chunks` | As 42 seções já divididas, para conferir o seu `trechos()` |

A API **não calcula embeddings**: ela entrega o texto. Gerar os vetores e buscar é o exercício.

### 8.2 Baixe a base para `dataset/`

```bash
cd backend
python baixar_kb.py
```

O script lê `QUANTUM_API_URL` e `QUANTUM_LAB_GROUP` do `.env` e grava os seis `quantum_*.md` em
`dataset/`. Rode de novo quando a versão da base mudar (ela aparece na saída do script e em
`GET /api/v1/kb`). Os arquivos podem ser versionados no repositório do grupo.

Cada arquivo tem um cabeçalho e seções numeradas:

```markdown
# Política de Trocas e Devoluções

- Documento: quantum_returns.md
- Categoria: devolucao
- Versão: 3.2
- Vigência: 2026-01-01
- Aplicação: compras entregues no Brasil

## 3.1 Direito de arrependimento: prazo para devolver

O cliente que se arrependeu da compra pode devolver o produto em até 30 dias corridos...
```

O número no início do título (`3.1`) é a `secao` que o agente cita como fonte.

### 8.3 Implemente o `kb.py`

Instale as dependências extras. O download é grande: o PyTorch vem junto, e o modelo de embeddings
(cerca de 500 MB) é baixado na primeira execução.

```bash
pip install -r requirements-lab2.txt
```

| Função | O que faz |
|---|---|
| `trechos(pasta)` | Divide cada `quantum_*.md` por `## seção` e guarda `doc`, `secao`, `versao`, `vigencia` e `texto` |
| `indexar()` | Gera os embeddings e grava `kb_index/vetores.npy` e `kb_index/meta.json` |
| `buscar(pergunta, k=3)` | Devolve os `k` trechos mais parecidos, com `score` |

Lembretes para o `multilingual-e5-small`:

- Prefixo `passage: ` nos trechos e `query: ` nas perguntas.
- `normalize_embeddings=True`: assim o produto escalar é o cosseno.
- O mesmo modelo na indexação e na busca. Trocou o modelo ou a base? Indexe de novo.
- Incluir o título da seção no texto que vai para o embedding costuma melhorar a busca.
- Importe `numpy` e `sentence_transformers` dentro das funções, para o backend subir sem eles.

```bash
python kb.py indexar
python kb.py buscar "Quantos dias tenho para devolver?"
```

### 8.4 Confira o seu `trechos()` contra a API

A rota `GET /api/v1/kb/chunks` devolve as mesmas seções já divididas pela API. Use-a como gabarito
da divisão: o seu `trechos()` deve produzir 42 trechos, com os mesmos `doc` e `secao`.

```bash
python -c "import kb; print(len(kb.trechos()))"
curl -s -H "X-Lab-Group: grupo-03" \
  "https://tool-automation-fiap-production.up.railway.app/api/v1/kb/chunks?doc=quantum_returns.md"
```

### 8.5 Avaliar e escolher o limiar

1. Preencha as 10 perguntas de `perguntas_teste.json` com o `doc_esperado` e a `secao_esperada`.
   A entrada de exemplo (`quantum_returns.md · 3.1`) já aponta para a seção certa da base.
2. Rode:

   ```bash
   python avaliar_busca.py
   ```

3. Leia o **Hit@3** (fração de perguntas com o doc certo no top 3), o **MRR** e a distribuição dos
   scores. Escolha um `KB_LIMIAR` abaixo da maioria dos acertos e acima dos erros, e ajuste no `.env`.

> **Atenção à faixa de scores do e5.** O `multilingual-e5-small` concentra os scores entre cerca de
> 0,80 e 0,93, inclusive para perguntas sem resposta na base. O `KB_LIMIAR=0.80` padrão deixa passar
> quase tudo. Inclua no `perguntas_teste.json` perguntas que a base **não** responde e veja onde os
> scores delas caem. Se o limiar sozinho não separar os casos, a regra do prompt ("sem trecho que
> responda: `needs_human`") é que precisa segurar.

---

## 9. Orquestração do agente (Lab 2 · Parte 2)

Com o cliente da API, a base e o LLM prontos, complete:

- `router.py` → `rotear(mensagem)`. Comece por regras simples (regex do pedido e palavras-chave).
- `agent.py` → `como_xml(trechos)` e as etapas 1, 2, 4 e 5 de `responder()`.
- `prompts/agente_v1.md` → veja a [seção 7](#7-como-criar-os-prompts-do-agente).

As constantes `LIMIAR`, `RECUSA` e `CONFIRMAR` já estão prontas em `agent.py`. Use `RECUSA` para a
intenção `recusa` e `CONFIRMAR` quando não houver evidência.

Na Etapa 5 · VALIDAR, não confie cegamente no LLM:

- valide com `ChatResponse.model_validate_json(saida)`;
- descarte fontes que não vieram da busca (mesmo `doc` e `secao`);
- use o score real do `kb`, não o que o modelo escreveu;
- se o JSON vier inválido, devolva `needs_human = true`.

---

## 10. Mapa de TODOs

Liste todos com:

```bash
grep -rn "TODO \[" backend --exclude-dir=.venv
```

| Etapa | Arquivo | O que fazer |
|---|---|---|
| **Lab 1 · Parte 3** | `quantum_client.py` | `_consultar_pedido_real`, `_consultar_envio_real` e `_buscar_produto_real` |
| | `agent.py` | Etapa 3 · CONSULTAR (rota de pedido) |
| **Lab 2 · Parte 1** | `kb.py` | `trechos`, `indexar` e `buscar` |
| | `perguntas_teste.json` | 9 perguntas a preencher; medir o Hit@3 |
| **Lab 2 · Parte 2** | `router.py` | `rotear` |
| | `prompts/agente_v1.md` | PAPEL, REGRAS e FORMATO |
| | `agent.py` | `como_xml` e Etapas 1, 2, 4 e 5 |
| | `llm_client.py` | Provedor real, a partir do `llm_client.py` da Aula 01 |

---

## 11. Scripts e testes

Todos rodam dentro de `backend/`, com o `.venv` ativado.

| Comando | O que faz |
|---|---|
| `uvicorn main:app --reload --port 8000` | Sobe a API |
| `pytest` | Testa o contrato: `/health`, campos e tipos de `/api/chat`, validação e fallback para `needs_human` |
| `python quantum_client.py pedido <numero>` | Consulta um pedido (mock ou real) |
| `python quantum_client.py envio <numero>` | Consulta o rastreio de um pedido |
| `python quantum_client.py produto <termo>` | Busca produtos |
| `python baixar_kb.py` | Baixa os documentos da base de conhecimento da API para `dataset/` |
| `python kb.py indexar` | Gera o índice da base |
| `python kb.py buscar "<pergunta>"` | Mostra o top-k com score |
| `python avaliar_busca.py` | Hit@3, MRR e distribuição de scores |
| `python rodar_teste.py` | Envia as seis perguntas do teste e grava `results/teste_v1.jsonl` (precisa do backend no ar) |

Rodem o `pytest` antes de cada entrega: se ele quebrar, o front também quebra.

---

## 12. Contrato da API do agente

Contrato entre o front e o backend (não confunda com a API da Quantum Commerce, da seção 5).

`POST /api/chat`

```json
{ "session_id": "string", "message": "string (1 a 2000 caracteres)" }
```

Resposta:

```json
{
  "answer": "string",
  "sources": [ { "doc": "quantum_returns.md", "secao": "3.1", "score": 0.84 } ],
  "needs_human": false,
  "intent": "pedido | politica | ambos | recusa | outros | desconhecida"
}
```

`GET /health` responde `{ "status": "ok" }`.

**Não altere os nomes dos campos.** O front e o `tests/test_contrato.py` dependem deles.

---

## 13. O front

O front está pronto e não faz parte do exercício. O que ele oferece para o desenvolvimento:

- **Status do backend** no cabeçalho, verificado em `/health` a cada 15 s.
- **Seis sugestões** com as perguntas do teste do Lab 2.
- **Etiqueta de intenção** acima de cada resposta e **chips de fonte** no formato
  `quantum_returns.md · 3.1 · 0,84`.
- **Faixa de atendimento humano** quando `needs_human = true`.
- **Painel Inspecionar**, com o JSON bruto da última resposta, o status HTTP e o tempo em ms.
- **Nova conversa**, que gera outro `session_id` e limpa o histórico.
- Mensagens de erro claras quando o backend está fora do ar ou responde 4xx/5xx; o detalhe também
  vai para o console do navegador (F12).

Para apontar para outro backend, mude `VITE_API_URL` no `frontend/.env` e reinicie o `npm run dev`.
Para usar o logo oficial no cabeçalho, coloque o arquivo em `frontend/public/fiap-logo.svg`.

---

## 14. Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| "Não foi possível falar com o backend em ..." | Backend parado, porta errada ou CORS | Suba o uvicorn na porta 8000; confira `VITE_API_URL` no front e `FRONT_URL` no backend; veja o console (F12). |
| Status "offline" com o backend no ar | `VITE_API_URL` diferente da porta do uvicorn | Ajuste o `frontend/.env` e reinicie o `npm run dev`. |
| "Erro HTTP 422" | Mensagem vazia ou com mais de 2000 caracteres, ou campo fora do contrato | Confira o corpo no painel Inspecionar. |
| "Tive um problema para responder. Um atendente vai assumir." | Exceção no agente, quase sempre um `NotImplementedError` ou `KeyError` no `.format()` | Leia o traceback no terminal do uvicorn. |
| Mudei o `.env` e nada mudou | O `--reload` não observa o `.env` | Reinicie o uvicorn. |
| `ModuleNotFoundError: sentence_transformers` | Dependências do Lab 2 não instaladas | `pip install -r requirements-lab2.txt` |
| `FileNotFoundError` em `kb_index/` | Índice ainda não gerado | `python kb.py indexar` |
| `kb.py indexar` não encontra documentos | `dataset/` vazio | `python baixar_kb.py` |
| Aba do navegador com título ou ícone de outro projeto | Cache do navegador para `localhost:5173` | Recarregue com Ctrl+Shift+R (Cmd+Shift+R no Mac). |
| `401` no LLM | Chave errada | Confira `LLM_API_KEY` no `.env` (sem aspas nem espaços). |
| `404 Order not found` na API da Quantum | Número inexistente ou no formato errado | Os pedidos são `ORD-2026-10001` a `ORD-2026-10111`, com lacunas. Teste com `ORD-2026-10005`. |
| `404` em todas as rotas da API da Quantum | `QUANTUM_API_URL` sem o `/api/v1` | Use `https://tool-automation-fiap-production.up.railway.app/api/v1`. |
| `Storage folder ... is already accessed by another instance of Qdrant client` | Aula 03: o uvicorn está com a pasta do Qdrant aberta | Pare o uvicorn antes de `indexar.py`, `calibrar.py` e `comparar.py`. Veja a [seção 21](#21-solução-de-problemas-da-aula-03). |

---

## 15. Integrantes do grupo

| Nome | RM |
|---|---|
|  |  |
|  |  |
|  |  |
|  |  |

---

## 16. Entrega do agente v1

**Prazo: até segunda-feira, 7 de dezembro, às 23h59.**

- [ ] Repositório com README (integrantes preenchidos) e `.env.example` sem chaves
- [ ] Backend integrado às APIs da Quantum Commerce (`QUANTUM_API_MODE=real`)
- [ ] Script de indexação, com modelo de embeddings, limiar escolhido e Hit@3 (cole a saída do `avaliar_busca.py`)
- [ ] `prompts/agente_v1.md` versionado
- [ ] `results/teste_v1.jsonl`
- [ ] Três limitações do agente, cada uma com a camada que falhou: busca, prompt ou integração
- [ ] Prints do chat com as fontes visíveis

### Resultados

- Modelo de embeddings:
- `KB_LIMIAR` escolhido e por quê:
- Hit@3 / MRR:

### Limitações

| # | Limitação observada | Camada que falhou (busca, prompt ou integração) |
|---|---|---|
| 1 |  |  |
| 2 |  |  |
| 3 |  |  |

---

# Aula 03 · Vector Databases e Chunking

## 17. Aula 03 · visão geral

Na Aula 02, o agente v1 buscava em trechos guardados numa lista em memória. A pergunta da Aula 03 é:
**encontrar algo parecido é o mesmo que encontrar a informação certa?** O grupo evolui o próprio v1
para o **agente v2** e prova, com números, o que melhorou.

```
┌──────────────┐  POST /api/chat   ┌──────────────────────────────────────────────────────┐
│  frontend    │ ────────────────> │  backend (FastAPI)                                   │
│  React+Vite  │ <──────────────── │  agent.responder()   (o agent.py do grupo)           │
│  :5173       │   ChatResponse    │   1. rotear     router.py                            │
│  #/agente-v2 │ ── /api/lab ───>  │   2. buscar     kb_backend.buscar()                  │
└──────────────┘                   │                   memoria → kb.py (o v1 do grupo)    │
                                   │                   qdrant  → kb_qdrant.py ──────────┐ │
                                   │   3. consultar  quantum_client.py ──> API          │ │
                                   │   4. gerar      kb_backend.prompt_path(), LLM      │ │
                                   │   5. validar    schemas.py                         │ │
                                   └────────────────────────────────────────────────────┼─┘
                                                          top-k, status = vigente       │
                                                                                        ▼
 dataset/ ──────┐                                                       ┌──────────────────────┐
                ├─> chunkers.py ──> indexar.py ──> embeddings e5 ─────> │ Qdrant (qdrant_data/)│
 dataset_lab3/ ─┘   (estratégia)    (payload + ID estável, upsert)      │ coleção quantum_kb   │
                                                                        └──────────────────────┘
```

| | Agente v1 (Aula 02) | Agente v2 (Aula 03) |
|---|---|---|
| Onde ficam os vetores | `kb_index/`, em memória | Qdrant local embutido (`qdrant_data/`), sem Docker |
| Metadados por trecho | `doc`, `secao`, `versao`, `vigencia` | + `titulo`, `caminho`, `categoria`, `status`, `estrategia`, `posicao`, `modelo_embedding` |
| Versões antigas | Chegam ao LLM | Filtradas na busca (`status = vigente`) |
| Corte dos trechos | Um por seção `## ` | Escolhido no Lab 2, pelos números |
| Top-k e limiar | `k=3` fixo, `KB_LIMIAR` da Aula 02 | `KB_TOP_K` e `KB_LIMIAR` recalibrados |
| Prompt | `prompts/agente_v1.md` | `prompts/agente_v2.md` (regra de vigência) |
| Como se avalia | Hit@3 da busca | Busca **e** resposta: acerto, custo em tokens e trechos desatualizados |

O v1 continua funcionando. Quem escolhe é o `KB_BACKEND` do `.env`:

| `KB_BACKEND` | Busca | Prompt | Quando usar |
|---|---|---|---|
| `memoria` (padrão) | o `kb.buscar(k=3)` do grupo | `agente_v1.md` | Até terminar o Lab 1 · Parte 3 |
| `qdrant` | `kb_qdrant.py`, `KB_TOP_K`, só vigentes | `agente_v2.md` | Depois do Lab 1 · Parte 3 |

### Arquivos novos

```
.
├── dataset_lab3/
│   ├── quantum_returns_v2.md  # versão 2.0 SUBSTITUÍDA da política de devolução (regras opostas)
│   └── quantum_care.md        # garantia estendida nova: seção de 318 palavras, tabela, exceção no fim
├── docs/
│   └── aula03_diagnostico.md  # a base, as seções, as exceções e as armadilhas
├── frontend/src/lab/          # página "Agente v2" (seção 17.1)       completo
└── backend/
    ├── requirements-lab3.txt  # qdrant-client
    ├── raio_x.py              # o seu v1 diante da base atualizada       completo
    ├── embeddings.py          # como um texto vira vetor                  completo
    ├── kb_qdrant.py           # coleção, indexar, buscar, paridade        TODO coleção, indexação e busca (Lab 1)
    ├── kb_backend.py          # escolhe v1 ou v2 pelo KB_BACKEND          completo
    ├── chunkers.py            # estratégias de chunking                   TODO structural (Lab 2)
    ├── indexar.py             # indexação e varredura de tamanhos         completo
    ├── inspecionar.py         # mostra onde o chunking corta              completo
    ├── calibrar.py            # histograma, Hit@k e limiar                completo
    ├── comparar.py            # v1 do grupo × estratégias                 TODO métricas (Lab 2)
    ├── avaliar_respostas.py   # busca certa × resposta certa              completo
    ├── metricas.py            # funções de avaliação                      completo
    ├── lab_api.py             # rotas /api/lab da página                  completo
    ├── perguntas_teste_v2.json  # 13 perguntas com armadilha e gabarito   2 a preencher
    └── prompts/agente_v2.md   # prompt do v2                              TODO copiar a v1 + regra
```

A Aula 03 **não mexe** nos arquivos que o grupo escreveu na Aula 02 (`agent.py`, `kb.py`,
`router.py`, `quantum_client.py`, `prompts/agente_v1.md`, `perguntas_teste.json`). Ela **usa** esses
arquivos: o Raio-X roda o `kb.trechos()` do grupo, a comparação põe o v1 do grupo na primeira
linha, e as perguntas do grupo entram na avaliação ao lado das armadilhas.

### Preparação (antes do Lab 1)

Traga a Aula 03 para o repositório do grupo, a partir do agente v1 de vocês:

```bash
git checkout main                  # a branch com o v1 entregue
git checkout -b aula03
git remote add disciplina <url-do-repositório-da-disciplina>     # só na primeira vez
git fetch disciplina
git merge disciplina/aula03
```

O merge só acrescenta arquivos e muda poucas linhas de arquivos que vocês não editaram
(`main.py`, `config.py`, `.env.example`, o front). Se o grupo mudou a linha `_DOC = re.compile(...)`
do provedor mock em `llm_client.py`, resolva o conflito mantendo a versão da Aula 03.

```bash
cd backend
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-lab3.txt
python baixar_kb.py                # se o dataset/ ainda não estiver no repositório
python kb.py indexar               # o índice do v1, se o kb_index/ não estiver na máquina
python chunkers.py resumo
```

```
estratégia      chunks   mín  mediana   máx  substituídos
secao               47    18       53   329  2
fixed               51     6       60    60  4
recursive           30    30      106   120  3
structural      ainda não implementado. Aula 03 · Lab 2 · Parte 2: ...
```

São 42 seções da API, 2 da versão antiga da política (`Status: substituido`) e 3 da garantia
estendida nova.

### A base atualizada e as armadilhas

As perguntas de `perguntas_teste_v2.json` caem em armadilhas que o v1 não enxerga. Cada uma tem a
`evidencia` (o trecho que a busca precisa trazer) e um gabarito da resposta (`fato_esperado`,
`fato_proibido`, `needs_human_esperado`). Diagnóstico completo em
[`docs/aula03_diagnostico.md`](docs/aula03_diagnostico.md).

| Armadilha | Caso | Onde | Perguntas |
|---|---|---|---|
| **Versão** | 30 dias (vigente) × 7 dias (substituída); fone aberto não volta × volta | `quantum_returns.md` 3.1 e 3.3, v3.2 × v2.0 | q01, q02 |
| **Exceção distante** | "premium e \| platinum"; "Sem o registro..."; seller Certificado no fim de uma seção de 318 palavras | `quantum_faq.md` 1.3; `quantum_warranty.md` 1.2; `quantum_care.md` 3.1 | q03, q04, q12 |
| **Tabela** | Colômbia, 15 dias (lista em prosa); franquia do Quantum Care Plus (tabela markdown) | `quantum_returns.md` 6.1; `quantum_care.md` 2.1 | q05, q11 |
| **Prazos parecidos** | 7 dias de avaria × 7 dias úteis de reembolso × 15 dias do Quantum Care | vários | q06, q13 |
| **Sem resposta** | Criptomoeda; prazo no Japão; garantia contra roubo | nenhuma seção | q08, q09, q10 |

### 17.1 Página "Agente v2" no front

Abra http://localhost:5173/#/agente-v2 ou clique em **Agente v2** no cabeçalho do chat. Ela vem
pronta: não é exercício. Em cima, as etapas que o grupo desenvolve, cada uma com o seu guia
(`?etapa=l1p2` na URL abre o guia de uma etapa, útil para mandar o link à turma). Embaixo, os
resultados, num menu lateral agrupado em Abertura, Lab 1 e Lab 2. Os botões dos painéis só
executam o código do grupo.

**Verde quer dizer que funciona, não só que o `raise` sumiu.** A cada "Verificar de novo", a página
testa o código do grupo:

| Etapa | Fica verde quando |
|---|---|
| Indexação | A coleção do agente tem 384 dimensões e cosseno, todo ponto tem o payload completo e o ID é o `uuid5` da chave |
| Busca com filtro | Com filtro, vêm 3 trechos, todos vigentes e em ordem de score; sem filtro, a versão antiga aparece |
| Prompt e agente v2 | O prompt v2 tem a regra de vigência, o `agent.py` usa o `kb_backend` e o `como_xml` manda `versao` e `status` |
| Calibração | q14 e q15 estão completas (evidência literal na seção) e a calibração foi registrada em `results/calibracao.json` |
| Chunking estrutural | O `structural()` passa nas checagens do `python chunkers.py teste` |
| Comparação | O `medir()` acerta um caso de teste com resposta conhecida e o `comparar.py` gravou os resultados |
| Busca × resposta | O `avaliar_respostas.py` gravou a avaliação |

Quando uma etapa fica vermelha, a linha abaixo do stepper diz o que o teste encontrou.

| Painel | O que mostra | Quando |
|---|---|---|
| **O que o seu grupo desenvolve** (topo) | As 7 etapas (indexação, busca, prompt e agente, calibração, chunking, comparação, busca × resposta) numa linha de círculos que ficam verdes quando a etapa funciona. Clicar numa etapa abre o guia dela: o que fazer, em que arquivos, por quê, o código para completar (com lacunas) e como testar | a aula toda |
| **Raio-X do v1** | O seu v1 diante da base atualizada: o que acha, o que traz de velho, o que deixa passar | Abertura |
| **Embeddings** | Dois textos, os 384 números de cada um e o cosseno entre eles | Abertura |
| **Indexar** | O `indexar.py` com botões, e a varredura do Lab 2 | Lab 1 · Parte 1 e Lab 2 · Parte 2 |
| **Banco vetorial** | Coleções, pontos, índices de payload e o payload de cada ponto | Lab 1 · Parte 1 |
| **Mapa** | Os chunks em 2D: a versão substituída cai ao lado da vigente | Lab 1 · Parte 2 |
| **Busca** | A mesma pergunta em duas coleções, com e sem o filtro | Lab 1 · Parte 2 |
| **Calibração** | O histograma do `calibrar.py` com um controle de limiar | Lab 1 · Parte 4 |
| **Chunking** | O documento como uma faixa, com os cortes de cada estratégia | Lab 2 · Partes 1 e 2 |
| **Qualidade** | Tamanho dos chunks, chunks sem título, quase duplicados entre versões | Lab 2 |
| **Comparação** | O v1 contra cada estratégia, a curva tamanho × acerto × tokens e busca × resposta | Lab 2 · Partes 3 e 4 |

> **A página e o terminal disputam o Qdrant local.** Quando a página consulta o Qdrant, o uvicorn
> abre a pasta `qdrant_data/` e os scripts do terminal passam a dar "already accessed". Com o
> servidor no ar, use os botões da página (Indexar, Rodar a varredura, Rodar comparação); para usar
> os scripts, pare o uvicorn.

---

## 18. Lab 1 · Agente v2 no Qdrant (50 min)

### Abertura · Raio-X do seu v1 (5 min)

**Objetivo:** ver, com o seu próprio agente, que similaridade não é o mesmo que a informação certa.

```bash
python embeddings.py
python raio_x.py
```

O `embeddings.py` mostra como o modelo transforma texto em 384 números e compara pelo cosseno:

```
A: O cliente pode devolver o produto em até 30 dias corridos.
B: O cliente pode devolver o produto em até 7 dias corridos.
   vetor de 384 números, norma 1.00; começo de A: [0.0216, -0.0071, -0.0445, -0.1089]...
   cosseno passage × passage: 0.978   query(A) × passage(B): 0.937
```

Regras opostas, vetores quase iguais. O `raio_x.py` roda o **seu** `kb.trechos()` sobre a base
atualizada, com as suas 10 perguntas da Aula 02 e as armadilhas. Exemplo com um v1 de referência:

```
q01  0.931  versao            evidência na posição 2                 top-1: quantum_returns.md v2.0 · 3.1  [SUBSTITUÍDO na posição 1]
q09  0.904  sem_resposta      sem resposta: PASSA do seu limiar      top-1: quantum_returns.md v3.2 · 6.1
...
Acerto da busca (Hit@3): 20/20
Perguntas com um trecho SUBSTITUÍDO no top-3: 7
Perguntas sem resposta que passam do seu limiar (0.80): 3/3
```

A busca acerta quase tudo e, mesmo assim, o agente responderia "7 dias" e inventaria respostas.
É isso que o v2 vai resolver. Na página: painéis **Raio-X do v1** e **Embeddings**.

### Parte 1 · Indexação (15 min)

**Objetivo:** gravar cada trecho como um ponto do Qdrant, com vetor, metadados e um ID que não muda.

Em `kb_qdrant.py`, escreva as duas funções. O cliente (`cliente()`), o modelo (`modelo()`), as
constantes e o CLI já estão prontos.

| Função | O que fazer |
|---|---|
| `criar_colecao()` | `create_collection` com `VectorParams(size=DIMENSAO, distance=COSINE)`; um `create_payload_index` (KEYWORD) para cada campo de `CAMPOS_INDICE` (`status`, `doc`, `categoria`): são os campos que o filtro vai usar |
| `indexar()` | Embeddings dos chunks com o prefixo `passage: ` e `normalize_embeddings=True`; o payload com os campos de `CAMPOS_PAYLOAD`; o ID `uuid5(NAMESPACE, f"{doc}\|{versao}\|{secao}\|{estrategia}\|{posicao}")`; um `PointStruct` por chunk; o `upsert` |

Por que `uuid5` e não `uuid4`? O `uuid4` é aleatório: rodar a indexação de novo duplicaria todos os
pontos. O `uuid5` gera sempre o mesmo ID para o mesmo trecho, e o upsert sobrescreve.

Indexe com o mesmo corte do v1 (`secao`) e confira contra o seu v1:

```bash
python indexar.py --estrategia secao --colecao quantum_kb
python indexar.py --estrategia secao --colecao quantum_kb      # de novo
python kb_qdrant.py paridade
```

```
Estratégia secao
  chunks gerados:      47 (2 de versões substituídas)
  pontos enviados:     47 em 4.6 s
  pontos na coleção:   47 antes -> 47 depois  (quantum_kb em .../backend/qdrant_data)
  Contagem igual à anterior: o upsert é idempotente.
...
Mesmo top-1: 22/25 · mesmo conjunto no top-3: 18/25
```

**Funcionou se** a contagem não muda na segunda execução e a paridade com o v1 fica alta. As
diferenças da paridade vêm da garantia estendida nova (que o v1 não conhece) e do texto que cada
um manda para o embedding.

### Parte 2 · Busca com filtro de vigência (15 min)

**Objetivo:** buscar no Qdrant sem nunca devolver um trecho substituído.

Em `kb_qdrant.py`, escreva `buscar(pergunta, k, filtro_vigente, colecao)`:

1. o embedding da pergunta, com o prefixo `query: ` e `normalize_embeddings=True`;
2. o filtro: com `filtro_vigente=True`,
   `models.Filter(must=[models.FieldCondition(key="status", match=models.MatchValue(value="vigente"))])`;
3. `cliente().query_points(collection_name=..., query=q.tolist(), query_filter=filtro, limit=k, with_payload=True)`;
4. `_conferir_modelo(resposta.points, colecao)` e a lista de payloads com `"score"`.

O filtro vai **dentro** do `query_points`. Um pós-filtro (buscar 3 e jogar fora os substituídos)
devolveria menos de 3 trechos, e às vezes nenhum.

```bash
python kb_qdrant.py buscar "Quantos dias eu tenho para devolver um produto por arrependimento?" --sem-filtro
python kb_qdrant.py buscar "Quantos dias eu tenho para devolver um produto por arrependimento?"
```

```
1. ok 0.931  quantum_returns.md v2.0 · 3.1  (secao)  [SUBSTITUÍDO]
2. ok 0.924  quantum_returns.md v3.2 · 3.1  (secao)
3. ok 0.899  quantum_returns.md v3.2 · 3.2  (secao)
```

**Funcionou se**, sem a flag, nenhuma linha tem `[SUBSTITUÍDO]` e o 1º lugar é a v3.2 · 3.1. No
painel **Busca**, ligue e desligue o filtro; no **Mapa**, veja a 3.1 substituída ao lado da vigente.

### Parte 3 · Prompt e agente v2 (10 min)

**Objetivo:** o agente do grupo passa a usar a busca nova e um prompt que sabe de versões.

1. Copie o **seu** `agente_v1.md` para `prompts/agente_v2.md` (substitua o arquivo, que hoje só tem
   um comentário `TODO`) e acrescente uma regra depois da última: cada `<doc>` traz `versao` e
   `status`; use só trechos com `status="vigente"`; se houver versões conflitantes, prefira a mais
   recente e avise o cliente. Mantenha as chaves `{ }` dobradas
   ([seção 7.2](#72-atenção-às-chaves--)). Não edite a v1.

2. Ligue o v2 no **seu** `agent.py`, com três mudanças pequenas:

   ```python
   import kb_backend                                    # no topo, junto dos outros imports

   # Etapa 2 · BUSCAR: troque kb.buscar(req.message, k=3) por
   trechos = [t for t in kb_backend.buscar(req.message) if t["score"] >= LIMIAR]

   # Etapa 4 · GERAR: troque PROMPT_PATH.read_text(...) por
   modelo = kb_backend.prompt_path().read_text(encoding="utf-8")
   ```

   E no `como_xml`, acrescente os dois atributos novos no `<doc>`:

   ```python
   f'<doc id="{t["doc"]}" secao="{t["secao"]}" score="{t["score"]:.2f}" '
   f'versao="{t.get("versao", "")}" status="{t.get("status", "vigente")}">'
   ```

   Com `KB_BACKEND=memoria`, nada muda no v1.

3. No `backend/.env`, ponha `KB_BACKEND=qdrant` e suba o uvicorn de novo. Pergunte no chat
   "Quantos dias tenho para devolver por arrependimento?": a resposta tem que dizer **30 dias**.

**Funcionou se** a etapa "Prompt e agente v2" do progresso da página fica verde. Se não ficar, ela
diz o que falta.

### Parte 4 · Calibrar top-k e limiar (5 min)

**Objetivo:** fazer o agente saber dizer "não encontrei", com números.

```bash
python calibrar.py
```

O `calibrar.py` usa as armadilhas e as suas perguntas da Aula 02 e compara com o **seu limiar
atual** (o da Aula 02, se o `.env` não mudou). Exemplo com um v1 de referência:

```
Score do melhor trecho (top-1) por grupo:   # com resposta   o sem resposta
  0.85 | #          | o
  0.86 | ##         |
  0.87 |            |
  0.88 | ##         | o
  0.89 | ####       |
  0.90 | ##         | o
  0.91 | ##         |
  0.92 | #####      |
  0.93 | ##         |

Hit@1: 19/20 = 0.95
Hit@3: 20/20 = 1.00

Limiar sugerido: 0.855
  0 de 20 perguntas com resposta ficam abaixo (viram needs_human sem precisar)
  2 de 3 perguntas sem resposta ficam acima (vão ao LLM com trecho irrelevante)
Seu limiar atual (0.80, o da Aula 02 se o .env não mudou): 0 com resposta abaixo, 3 sem resposta acima
```

Escolha `KB_TOP_K` e `KB_LIMIAR`, ponha no `.env`, reinicie o uvicorn e justifique na
[seção 22](#22-entrega-do-agente-v2) com a saída colada. No painel **Calibração**, arraste o limiar.

| Pergunta para o grupo | Onde olhar |
|---|---|
| O limiar sozinho separa "com resposta" de "sem resposta"? | Histograma: `#` e `o` se misturam? |
| Qual erro custa mais: cortar uma pergunta que tem resposta ou deixar passar uma que não tem? | As duas linhas de erros |
| Quem segura as perguntas sem resposta que passam do limiar? | A regra do prompt (`needs_human`) |
| Vale subir o `KB_TOP_K`? | Hit@3 × Hit@5: se não sobe, um k maior só gasta tokens |

> O limiar depende do corte: depois de escolher a estratégia no Lab 2, calibre de novo.

---

## 19. Lab 2 · Chunking do agente v2 (40 min)

### Parte 1 · Inspecionar o corte (5 min)

**Objetivo:** ver onde um chunking cego corta uma exceção ao meio.

```bash
python inspecionar.py --estrategia fixed --termo "selo Certificado"
python inspecionar.py --estrategia fixed --termo "Quantum Care Plus"
python inspecionar.py --estrategia fixed --termo "platinum"
```

```
── quantum_care.md v1.0 (vigente) · chunk 7 · começa na seção 3.1
   palavras: 44   carrega o título da seção do termo: NÃO (Como acionar o Quantum Care e o que fica de fora)
   fronteira de entrada: ...aos meses que faltam e só vale se | o plano nunca tiver sido acionado. Exceção para...
   texto: o plano nunca tiver sido acionado. Exceção para compras no marketplace: produtos vendidos por sellers
   parceiros só podem receber o Quantum Care quando o seller tiver o >>selo Certificado<<; ...
```

A exceção do seller Certificado ficou num chunk que não diz **de que** produto ou plano ela fala.
Na tabela, a linha do Quantum Care Plus perdeu parte do cabeçalho. No painel **Chunking**, use os
atalhos "Armadilha B" e compare as faixas de cada estratégia.

| Estratégia | O chunk carrega o título? | A exceção ficou inteira? | Palavras |
|---|---|---|---|
| fixed | | | |
| fixed, overlap 15 | | | |
| recursive | | | |
| secao | | | |

### Parte 2 · Chunking estrutural e varredura (15 min)

**Objetivo:** cada chunk carrega o seu contexto (documento › seção), e nenhum passa do tamanho máximo.

Em `chunkers.py`, complete `structural(max_palavras=120)`:

1. Percorra `secoes(pastas)`, que traz o corte por seção e o `caminho`, ex.:
   `Garantia Estendida Quantum Care › 3.1 Como acionar o Quantum Care e o que fica de fora`.
2. Divida o texto da seção com `agrupar_frases(s["texto"], max_palavras)`, que não corta frases.
3. Para cada pedaço, gere `{**s, "texto": f'{s["caminho"]}\n{pedaco}'}`.

```bash
python chunkers.py teste
```

```
ok      todo chunk começa pelo caminho de títulos (doc › seção) seguido de quebra de linha
ok      nenhum chunk passa de 120 palavras, sem contar o caminho
ok      toda seção da base gerou pelo menos um chunk
ok      seção longa quantum_care.md v1.0 · 3.1 (318 palavras) virou 3 chunks com o mesmo título
ok      seção longa quantum_returns.md v2.0 · 3.3 (142 palavras) virou 2 chunks com o mesmo título
ok      nenhuma palavra das seções se perdeu nem se repetiu

50 chunks de 47 seções. Tudo certo.
```

Depois, indexe a varredura (botão **Rodar a varredura** no painel Indexar, ou no terminal):

```bash
python indexar.py --varredura
```

```
  quantum_kb_secao           secao                         47 pontos
  quantum_kb_fixed30         fixed n=30                    99 pontos
  quantum_kb_fixed           fixed n=60                    51 pontos
  quantum_kb_fixed120        fixed n=120                   28 pontos
  quantum_kb_fixed240        fixed n=240                   16 pontos
  quantum_kb_fixed15         fixed n=60 overlap=15         64 pontos
  quantum_kb_recursive       recursive max_palavras=120    30 pontos
  quantum_kb_structural      structural max_palavras=120   50 pontos
  quantum_kb_parent_child    pulada: ... (desafio opcional)
```

**Desafio opcional:** `parent_child()`. Os filhos (até 40 palavras, com o caminho) vão para o
embedding; o pai (a seção inteira) vai para o prompt no campo `texto_pai`.

### Parte 3 · Comparar as estratégias (15 min)

**Objetivo:** medir cada estratégia com os mesmos números e escolher pela evidência, não pela intuição.

Em `comparar.py`, escreva `medir(resultados, pergunta)`: as métricas de **uma** pergunta, a partir da
lista que a busca devolveu. O resto (rodar as buscas, somar as perguntas, gravar o `.md` e o `.json`)
já está pronto.

| Métrica | Como calcular |
|---|---|
| `posicao` | 1, 2, 3... do primeiro chunk certo (`metricas.posicao` já faz isso), ou `None` |
| `hit3` | O chunk certo está entre os 3 primeiros |
| `rr` | `1 / posicao`, ou 0 sem chunk certo: a média de `rr` é o MRR |
| `tokens` | `metricas.tokens()` dos textos que iriam ao prompt: `metricas.contexto(c)` dos 3 primeiros, sem repetir |
| `desatualizados` | Quantos dos 3 primeiros têm `status` diferente de `vigente` |

```bash
python comparar.py
```

A primeira linha é o **seu v1**. Depois vêm as coleções, com e sem o filtro. Exemplo (com filtro):

```
v1 do grupo                   55 pal/chunk  Hit@3 1.00  MRR 0.925  tokens  348  desatualizados 7
fixed30 · filtro              29 pal/chunk  Hit@3 0.55  MRR 0.591  tokens  127  desatualizados 0
fixed · filtro                56 pal/chunk  Hit@3 0.80  MRR 0.764  tokens  251  desatualizados 0
fixed120 · filtro            103 pal/chunk  Hit@3 0.90  MRR 0.829  tokens  479  desatualizados 0
fixed240 · filtro            180 pal/chunk  Hit@3 0.90  MRR 0.817  tokens  848  desatualizados 0
structural · filtro           63 pal/chunk  Hit@3 1.00  MRR 0.975  tokens  320  desatualizados 0
```

Leia a curva no painel **Comparação** ("Chunk maior não é sempre melhor"): o fixed melhora de 30
para 120 palavras e depois para de melhorar, enquanto os tokens quase dobram. O structural chega
mais longe com menos tokens, porque respeita as seções.

### Parte 4 · Busca × resposta (5 min)

**Objetivo:** fechar o agente v2 e medir a **resposta**, não só a busca.

```bash
python indexar.py --estrategia structural --colecao quantum_kb --recriar   # a estratégia escolhida
python calibrar.py                                                          # o limiar muda com o corte
# suba o uvicorn com KB_BACKEND=qdrant e, em outro terminal:
python rodar_teste.py --versao v2
python avaliar_respostas.py
```

```
q01  versao            busca ok   resposta certa                (posição 1)
q09  sem_resposta      busca —    resposta inventou             (sem resposta; 1º trecho parecido com score 0.893)
...
Respostas certas: 14 de 15
q09: sem resposta; 1º trecho parecido com score 0.893, e o agente respondeu mesmo assim. Similaridade alta não é evidência.
```

O `avaliar_respostas.py` classifica cada resposta pelo gabarito (fato esperado, fato proibido e
`needs_human`), sem LLM. Nas perguntas em que a **busca acertou e a resposta errou**, e nas
**inventadas**, está a lição da aula: similaridade não garante a resposta certa. Decida a camada
que falhou: chunking, índice, prompt ou integração.

---

## 20. Mapa de TODOs da Aula 03

```bash
grep -rn "TODO \[Aula 03" backend --exclude-dir=.venv
```

| Etapa | Arquivo | O que fazer | Teste |
|---|---|---|---|
| **Lab 1 · Parte 1 · Indexação** | `kb_qdrant.py` | `criar_colecao()`: coleção 384/cosseno e índices de payload; `indexar()`: embeddings, payload, ID `uuid5` e upsert | `python indexar.py --estrategia secao` duas vezes e `python kb_qdrant.py paridade` |
| **Lab 1 · Parte 2 · Busca** | `kb_qdrant.py` | `buscar()`: embedding da pergunta, filtro `status = vigente` dentro do `query_points` | `python kb_qdrant.py buscar "..." --sem-filtro` × sem a flag |
| **Lab 1 · Parte 3 · Prompt e agente** | `prompts/agente_v2.md` | Copiar o seu `agente_v1.md` e acrescentar a regra de vigência | Chat com `KB_BACKEND=qdrant` |
| | `agent.py` (do grupo) | Etapas 2 e 4 pelo `kb_backend`; `versao` e `status` no `como_xml` | Etapa "Prompt e agente v2" da página |
| **Lab 1 · Parte 4 · Calibração** | `perguntas_teste_v2.json` | q14 e q15, do grupo, com evidência e gabarito | `python calibrar.py` |
| | `.env` e README | `KB_TOP_K` e `KB_LIMIAR`, com a justificativa | `python calibrar.py` |
| **Lab 2 · Parte 2 · Chunking** | `chunkers.py` | `structural()` | `python chunkers.py teste` |
| | `chunkers.py` | `parent_child()` (desafio opcional) | `python inspecionar.py --estrategia parent_child --termo "platinum"` |
| **Lab 2 · Parte 3 · Comparação** | `comparar.py` | `medir()`: posição, Hit@3, MRR, tokens e desatualizados de uma pergunta | `python comparar.py` |
| **Lab 2 · Parte 4 · Busca × resposta** | README | Estratégia escolhida, com os números e o motivo | `python avaliar_respostas.py` |

Cada função com `TODO` lança `NotImplementedError` com a parte do lab, ex.:
`Aula 03 · Lab 1 · Parte 2: busque com o filtro de vigência em kb_qdrant.buscar()`. O prompt v2
com o comentário `TODO` também: com `KB_BACKEND=qdrant`, `kb_backend.prompt_path()` lança o erro
até o grupo escrever o prompt. A ligação no `agent.py` é do arquivo do grupo, então não tem
`raise`: quem confere é a etapa "Prompt e agente v2" do progresso da página.

---

## 21. Solução de problemas da Aula 03

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `Storage folder .../qdrant_data is already accessed by another instance of Qdrant client` | O uvicorn ou outro script está com a pasta aberta. O Qdrant local trava a pasta para um processo só. | Com o uvicorn no ar, use os botões da página. Para usar os scripts, pare o uvicorn (Ctrl+C). Para os dois ao mesmo tempo, use um servidor: `docker run -p 6333:6333 qdrant/qdrant` e `QDRANT_URL=http://localhost:6333`. |
| `ModuleNotFoundError: qdrant_client` | Dependências da Aula 03 não instaladas | `pip install -r requirements-lab3.txt` |
| `O seu v1 ainda não está completo` no Raio-X ou na comparação | O `kb.trechos()` da Aula 02 ainda lança `NotImplementedError` | Termine o v1 (seção 8) antes da Aula 03. |
| `FileNotFoundError` em `kb_index/` no `paridade` | O índice do v1 não está nesta máquina | `python kb.py indexar` |
| A contagem de pontos dobra a cada `indexar.py` | O ID não é estável (`uuid4`, ou faltou um campo na chave) | Use `uuid5(NAMESPACE, f"{doc}\|{versao}\|{secao}\|{estrategia}\|{posicao}")` e rode com `--recriar`. |
| "A coleção tem N pontos para M chunks" | Mudou a estratégia ou os parâmetros e indexou na mesma coleção | `python indexar.py ... --recriar` |
| `A coleção quantum_kb não existe` | Ainda não indexou, ou indexou em outra coleção | `python indexar.py --estrategia secao --colecao quantum_kb` |
| Chat responde "Tive um problema para responder" com `KB_BACKEND=qdrant` | `NotImplementedError` do filtro ou do prompt v2, coleção vazia ou lock | Leia o traceback do uvicorn. |
| O substituído continua aparecendo com o filtro | O filtro foi aplicado depois da busca, ou `status` não está no payload | Confira `python kb_qdrant.py info` e o `query_filter` do `query_points`. |
| `teste_v2.jsonl não existe` no `avaliar_respostas.py` | O teste fim a fim ainda não rodou | `python rodar_teste.py --versao v2` com o backend no ar |
| Página: "Rotas /api/lab não encontradas" | O backend ainda é o da Aula 02 | Faça o merge da `aula03` e reinicie o uvicorn. |
| Página: "A pasta do Qdrant está em uso" (409) | Um script do terminal está rodando | Espere o script terminar e clique em "Verificar de novo". |
| Página: a etapa "Prompt e agente v2" não fica verde | O prompt v2 ainda tem o `TODO`, o `agent.py` ainda chama `kb.buscar` ou `PROMPT_PATH`, ou o `como_xml` não manda `versao` e `status` | Lab 1 · Parte 3. A linha abaixo do progresso diz o que falta. |
| `UserWarning: Payload indexes have no effect in the local Qdrant` | Normal no modo local | Nada. Num servidor Qdrant, o índice acelera o filtro. |

---

## 22. Entrega do agente v2

**Prazo: até segunda-feira, 14 de dezembro, às 23h59.**

- [x] Backend com `KB_BACKEND=qdrant` e os metadados no payload (cole a saída de `python kb_qdrant.py info`)
- [x] Filtro de vigência testado (cole a busca da armadilha de versão com e sem `--sem-filtro`)
- [x] `KB_TOP_K` e `KB_LIMIAR` justificados com a saída do `calibrar.py`
- [x] `results/comparacao_chunking.md`, com a estratégia escolhida e o motivo **em números** (acerto, tokens, desatualizados)
- [x] `results/teste_v2.jsonl` e `results/avaliacao_respostas.md`
- [x] `prompts/agente_v2.md`
- [x] Três limitações, cada uma com a camada que falhou: chunking, índice, prompt ou integração
- [x] Print da página Agente v2 com o progresso do grupo e o painel Comparação (`docs/print-agente-v2-comparacao.png`; gráficos em `docs/print-agente-v2-comparacao-graficos.png`)

### Resultados do v2

- Backend (Qdrant, coleção `quantum_kb`, estratégia `structural`): 50 pontos — 47 vigentes + 3 substituídos (`quantum_returns.md` v2.0), payload completo com `status`/`versao`/`estrategia`/`posicao` e ID `uuid5` estável.
- Filtro de vigência (pergunta da armadilha de versão): **sem filtro** o 1º lugar é `quantum_returns.md v2.0 · 3.1` [SUBSTITUÍDO] (score 0.926, “7 dias”); **com filtro** o 1º lugar é `v3.2 · 3.1` (score 0.919, “30 dias”) e nenhum trecho substituído volta no top-3.
- Estratégia de chunking escolhida e por quê: **structural (`max_palavras=120`)**. Com filtro, Hit@3 1.00 e MRR 0.976 com 314 tokens/pergunta e 0 desatualizados, em 50 chunks de 63 palavras/chunk. O `fixed` melhora de 30→120 palavras e depois piora (240: Hit@3 0.86, MRR 0.740, 836 tokens) — chunk maior não é sempre melhor. O `parent_child` empata em Hit/MRR (1.00/0.976, 251 tokens medidos com o pai deduplicado), mas o agente envia ao prompt o texto do chunk, não o `texto_pai`; o structural leva o caminho `documento › seção` em todo chunk, então cada trecho é autossuficiente.
- `KB_TOP_K` escolhido e por quê: **3**. Hit@1 20/21 = 0.95 → Hit@3 21/21 = 1.00 → Hit@5 21/21 = 1.00: o acerto para de subir em k=3; k maior só acrescenta tokens.
- `KB_LIMIAR` escolhido e por quê: **0.85** (o sugerido pelo `calibrar.py`). Faixas sobrepostas — com resposta 0.852–0.941, sem resposta 0.847–0.893. Com 0.85, 0 perguntas com resposta ficam abaixo e 3 de 4 sem resposta ficam acima; subir para 0.87 tiraria 3 perguntas com resposta para reduzir as sem-resposta de 3 para 2. O limiar sozinho não separa os grupos: quem segura o resto é a regra do prompt (`needs_human` sem evidência).
- v1 × v2 (cole as duas linhas do `comparar.py`):

```
v1 do grupo                   55 pal/chunk  Hit@3 1.00  MRR 0.873  tokens  321  desatualizados 8
structural · filtro           63 pal/chunk  Hit@3 1.00  MRR 0.976  tokens  314  desatualizados 0
```

- Respostas certas e o que a tabela busca × resposta mostrou: **15 de 15** (11 certas + 4 “segurou”, nenhuma inventada) com o prompt corrigido. Na 1ª rodada era 14/15: q09 (Japão, sem resposta na base, 1º trecho parecido com score ~0.89) inventou “30 dias” sintetizando a seção 6.1 (países listados) com a 3.1 (regra geral). Correção no prompt v2: regra 16 de cobertura (o país/plano/produto perguntado precisa estar no trecho; país não listado não é regra residual) + Exemplo G com país não listado. Depois da correção, q09 segurou 3/3 em teste isolado e a bateria completa foi a 15/15. Similaridade alta não é evidência.

Saída do `calibrar.py`:

```
Coleção quantum_kb · status = vigente · KB_TOP_K=3 · KB_LIMIAR=0.85

Hit@k (evidência no top-k, 21 perguntas com resposta):
  Hit@1: 20/21 = 0.95
  Hit@3: 21/21 = 1.00
  Hit@5: 21/21 = 1.00

Faixas: com resposta 0.852 a 0.941 · sem resposta 0.847 a 0.893

Limiar sugerido: 0.850
  0 de 21 perguntas com resposta ficam abaixo (viram needs_human sem precisar)
  3 de 4 perguntas sem resposta ficam acima (vão ao LLM com trecho irrelevante)

Outros cortes:   limiar   com resposta abaixo   sem resposta acima
                 0.83      0                     4
                 0.85      0                     3
                 0.87      3                     2
                 0.88      4                     2

Top-k: o Hit@k para de subir em k=3.
```

### Limitações do v2

| # | Limitação observada | Camada que falhou (chunking, índice, prompt ou integração) |
|---|---|---|
| 1 | A correção da q09 via regra 16 é probabilística: depende de o modelo conferir a cobertura (país perguntado está no trecho?) a cada resposta — um enunciado novo equivalente pode furar. Garantia determinística exigiria validação em código (ex.: só aceitar `sources` cujo texto menciona o elemento perguntado). | prompt |
| 2 | As faixas de score se sobrepõem (com resposta desde 0.852; sem resposta até 0.893): 3 de 4 perguntas sem resposta ficam acima do limiar 0.85. O cosseno mede parecido, não “tem resposta”. | índice |
| 3 | O `parent_child` mede bem na comparação (Hit@3 1.00, 251 tokens com o pai deduplicado), mas o `como_xml` do agente envia o texto do filho ao prompt, não o `texto_pai` — o benefício do pai não se realiza na integração atual. | integração |
