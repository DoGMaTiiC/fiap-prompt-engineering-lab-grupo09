"""Orquestração do Quantum Knowledge Agent.

Fluxo completo (o que vocês vão construir):

    1. rotear    -> router.rotear(mensagem) decide: pedido, politica, ambos, recusa ou outros
    2. buscar    -> kb.buscar(pergunta) traz os trechos das políticas com score
    3. consultar -> quantum_client.consultar_pedido(numero) e consultar_envio(numero) trazem os dados reais
    4. gerar     -> monta o prompt de prompts/agente_v1.md e chama llm_client.gerar(prompt)
    5. validar   -> confere o JSON do LLM contra o ChatResponse antes de devolver ao front

No estado inicial, responder() só devolve "Backend no ar." para provar a integração com o front.
"""

import json
import logging
from pathlib import Path

import httpx
from pydantic import ValidationError

import config
import kb
import kb_backend
import llm_client
import quantum_client
import router
from schemas import ChatRequest, ChatResponse, Fonte

logger = logging.getLogger("quantum.agent")

# Score mínimo de similaridade para aceitar um trecho como evidência (Lab 2 · Parte 1 ajuda a escolher).
LIMIAR = config.KB_LIMIAR

# Resposta fixa para tentativas de burlar as regras (intent "recusa").
RECUSA = (
    "Não posso fazer isso. Posso ajudar com dúvidas sobre pedidos, trocas, "
    "devoluções, garantia e outras políticas da Quantum Commerce."
)

# Resposta fixa quando não há evidência suficiente (needs_human = true).
CONFIRMAR = (
    "Não encontrei essa informação nas políticas da Quantum Commerce. "
    "Vou encaminhar para um atendente humano confirmar com você."
)

# Modelo do prompt. É usado com .format(documentos=..., dados_pedido=..., pergunta=...).
PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "agente_v1.md"


def como_xml(trechos: list[dict]) -> str:
    """Converte os trechos devolvidos por kb.buscar() em XML para o bloco <documentos> do prompt.

    Cada trecho vira uma linha no formato:

        <doc id="quantum_returns.md" secao="3.1" score="0.84">texto do trecho</doc>

    Score com 2 casas decimais. Lista vazia vira string vazia.
    """
    return "\n".join(
        f'<doc id="{t["doc"]}" secao="{t["secao"]}" versao="{t.get("versao", "?")}" status="{t.get("status", "vigente")}" score="{t["score"]:.2f}">{t["texto"]}</doc>'
        for t in trechos
    )


def responder(req: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do cliente e devolve a resposta no contrato ChatResponse.

    Qualquer exceção lançada aqui é capturada em main.py e vira needs_human = true.
    """
    intent = router.rotear(req.message)
    logger.info("intent=%s session=%s", intent, req.session_id)

    # Etapa 1 · ROTEAR
    if intent == "recusa":
        return ChatResponse(answer=RECUSA, intent="recusa")

    # Etapa 2 · BUSCAR
    trechos: list[dict] = []
    if intent in ("politica", "ambos", "outros"):
        # O código do pedido não ajuda a busca semântica e derruba os scores: troca por "pedido".
        consulta = router.PEDIDO_QUALQUER.sub("pedido", req.message)
        trechos = [t for t in kb_backend.buscar(consulta) if t["score"] >= LIMIAR]
        if not trechos and intent in ("politica", "ambos"):
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    # Etapa 3 · CONSULTAR
    dados_pedido = ""
    if intent in ("pedido", "ambos"):
        numero = router.extrair_pedido(req.message)
        if numero:
            try:
                dados: dict = {"pedido": quantum_client.consultar_pedido(numero)}
                try:
                    dados["envio"] = quantum_client.consultar_envio(numero)
                except quantum_client.EnvioNaoEncontrado:
                    dados["envio"] = "Este pedido ainda não foi enviado (sem rastreio)."
                dados_pedido = json.dumps(dados, ensure_ascii=False)
            except quantum_client.PedidoNaoEncontrado:
                dados_pedido = json.dumps(
                    {"erro": f"Pedido {numero} não encontrado na Quantum Commerce."}, ensure_ascii=False
                )
            except httpx.HTTPError:
                logger.exception("Falha ao consultar a API da Quantum (pedido %s)", numero)
                return ChatResponse(
                    answer="Não consegui consultar seu pedido agora. Um atendente humano vai ajudar você.",
                    needs_human=True,
                    intent=intent,
                )

    # Etapa 4 · GERAR
    prompt = kb_backend.prompt_path().read_text(encoding="utf-8").format(
        documentos=como_xml(trechos), dados_pedido=dados_pedido, pergunta=req.message
    )
    logger.debug(prompt)
    saida = llm_client.gerar(prompt)

    # Etapa 5 · VALIDAR
    try:
        resposta = ChatResponse.model_validate_json(saida)
    except ValidationError:
        logger.warning("JSON inválido do LLM: %r", saida[:300])
        return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    # Só vale fonte que veio da busca, com o score real do kb.
    reais = {(t["doc"], t["secao"]): t["score"] for t in trechos}
    resposta.sources = [
        Fonte(doc=f.doc, secao=f.secao, score=round(reais[(f.doc, f.secao)], 4))
        for f in resposta.sources
        if (f.doc, f.secao) in reais
    ]
    return resposta
