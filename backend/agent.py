"""Orquestração do Quantum Knowledge Agent com ferramentas. Pronto: não precisa mexer.

Loop do agente (a cada mensagem do cliente):

    1. monta a conversa: histórico da sessão + mensagem nova
    2. chama o LLM com o prompt de sistema (prompts/agente_v1.md) e as ferramentas (tools.FERRAMENTAS)
    3. se o LLM pediu ferramentas: executa cada uma (tools.executar), devolve o resultado e volta ao 2
    4. se o LLM respondeu texto: é a resposta final, um JSON no formato ChatResponse
    5. valida: só aceita fontes que vieram de buscar_base_conhecimento, com o score real da busca

O que é de vocês: o prompt (prompts/agente_v1.md) e as regras dentro de tools.py.
Enquanto faltar algum dos dois, o chat não atende: responder() devolve a lista do que falta.
"""

import ast
import json
import logging
import re
from pathlib import Path

from pydantic import ValidationError

import config
import llm_client
import tools
from schemas import Chamada, ChatRequest, ChatResponse, Fonte

logger = logging.getLogger("quantum.agent")

PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "agente_v1.md"

# Resposta quando o LLM não chega a uma resposta final dentro de AGENTE_MAX_PASSOS rodadas.
SEM_RESPOSTA = "Não consegui concluir o seu atendimento agora. Um atendente humano vai assumir."

# Resposta enquanto o grupo não termina o prompt e as regras (ver pendencias()).
NAO_CONFIGURADO = "O agente ainda não está pronto para atender. Falta:"
SECOES_PROMPT = ("PAPEL", "FERRAMENTAS", "REGRAS", "FORMATO")

# Conversa de cada sessão, em memória (zera quando o backend reinicia ou em "Nova conversa").
_SESSOES: dict[str, list[dict]] = {}
_HISTORICO_MAX = 20  # mensagens guardadas por sessão

_COMENTARIO = re.compile(r"<!--.*?-->", re.DOTALL)
_CERCA = re.compile(r"^```(?:json)?\s*|\s*```$")


def prompt_sistema() -> str:
    """O prompt de sistema, sem os comentários <!-- --> (eles são instruções para vocês, não para o LLM)."""
    return _COMENTARIO.sub("", PROMPT_PATH.read_text(encoding="utf-8")).strip()


def pendencias_prompt(texto: str) -> list[str]:
    """Seções do prompt que estão faltando ou vazias (sem nada além de comentários)."""
    conteudo: dict[str, str] = {}
    atual = None
    for linha in _COMENTARIO.sub("", texto).splitlines():
        if linha.startswith("# "):
            atual = linha[2:].strip().upper()
            conteudo[atual] = ""
        elif atual is not None:
            conteudo[atual] += linha.strip()
    return [f"prompt: seção # {s} vazia" for s in SECOES_PROMPT if not conteudo.get(s)]


def pendencias_regras(fonte: str) -> list[str]:
    """Ferramentas de tools.REGRAS_OBRIGATORIAS que ainda têm raise NotImplementedError."""
    faltando = []
    for no in ast.walk(ast.parse(fonte)):
        if isinstance(no, ast.FunctionDef) and no.name in tools.REGRAS_OBRIGATORIAS:
            for filho in ast.walk(no):
                exc = filho.exc if isinstance(filho, ast.Raise) else None
                alvo = exc.func if isinstance(exc, ast.Call) else exc
                if isinstance(alvo, ast.Name) and alvo.id == "NotImplementedError":
                    faltando.append(f"regras: tools.{no.name}")
                    break
    return faltando


def pendencias() -> list[str]:
    """O que o grupo ainda precisa fazer antes de o chat atender. Lista vazia = pronto."""
    return pendencias_prompt(PROMPT_PATH.read_text(encoding="utf-8")) + pendencias_regras(
        Path(tools.__file__).read_text(encoding="utf-8")
    )


def _historico(session_id: str) -> list[dict]:
    """Histórico enxuto: começa sempre numa mensagem do cliente, para não cortar uma rodada de ferramenta."""
    historico = _SESSOES.get(session_id, [])[-_HISTORICO_MAX:]
    while historico and historico[0]["papel"] != "usuario":
        historico = historico[1:]
    return historico


def _interpretar(texto: str, intent_padrao: str) -> ChatResponse:
    """Lê o JSON final do LLM. Se o modelo respondeu texto solto, usa o texto como answer."""
    bruto = _CERCA.sub("", texto.strip())
    inicio, fim = bruto.find("{"), bruto.rfind("}")
    if inicio != -1 and fim > inicio:
        try:
            return ChatResponse.model_validate_json(bruto[inicio : fim + 1])
        except ValidationError:
            logger.warning("JSON final fora do contrato: %s", bruto[:300])
    return ChatResponse(answer=texto.strip() or SEM_RESPOSTA, intent=intent_padrao)


def _validar_fontes(resposta: ChatResponse, trechos_vistos: dict[tuple[str, str], float]) -> ChatResponse:
    """Descarta fontes que a busca não devolveu e troca o score pelo valor real da busca."""
    fontes = []
    for f in resposta.sources:
        chave = (f.doc, f.secao)
        if chave in trechos_vistos and chave not in {(x.doc, x.secao) for x in fontes}:
            fontes.append(Fonte(doc=f.doc, secao=f.secao, score=trechos_vistos[chave]))
        else:
            logger.warning("Fonte citada pelo LLM e não devolvida pela busca: %s · %s", f.doc, f.secao)
    resposta.sources = fontes
    return resposta


def _intent_pelas_ferramentas(chamadas: list[Chamada]) -> str:
    nomes = {c.nome for c in chamadas}
    if "criar_cupom" in nomes:
        return "cupom"
    consultou_pedido = "consultar_pedido" in nomes
    consultou_kb = bool(nomes & {"buscar_base_conhecimento", "consultar_politicas"})
    if consultou_pedido and consultou_kb:
        return "ambos"
    if consultou_pedido:
        return "pedido"
    if consultou_kb:
        return "politica"
    return "outros"


def responder(req: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do cliente e devolve a resposta no contrato ChatResponse.

    Qualquer exceção lançada aqui é capturada em main.py e vira needs_human = true.
    """
    faltando = pendencias()
    if faltando:
        logger.warning("Chat bloqueado até o grupo terminar: %s", "; ".join(faltando))
        return ChatResponse(answer="\n".join([NAO_CONFIGURADO, *(f"- {f}" for f in faltando)]))

    sistema = prompt_sistema()
    conversa = _historico(req.session_id) + [{"papel": "usuario", "texto": req.message}]
    executadas: list[Chamada] = []
    trechos_vistos: dict[tuple[str, str], float] = {}

    for passo in range(config.AGENTE_MAX_PASSOS):
        r = llm_client.conversar(sistema, conversa, tools.FERRAMENTAS)
        conversa.append({"papel": "assistente", "texto": r.texto, "chamadas": r.chamadas, "bruto": r.bruto})

        if not r.chamadas:
            resposta = _interpretar(r.texto, _intent_pelas_ferramentas(executadas))
            resposta = _validar_fontes(resposta, trechos_vistos)
            if resposta.intent == "desconhecida":
                resposta.intent = _intent_pelas_ferramentas(executadas)
            resposta.ferramentas = executadas
            _SESSOES[req.session_id] = conversa
            return resposta

        for c in r.chamadas:
            resultado, endpoints = tools.executar_registrando(c["nome"], c["argumentos"])
            logger.info("passo %d · %s(%s) -> %s", passo + 1, c["nome"], c["argumentos"], "erro" if "erro" in resultado else "ok")
            executadas.append(
                Chamada(nome=c["nome"], argumentos=c["argumentos"], ok="erro" not in resultado, endpoints=endpoints)
            )
            for t in resultado.get("trechos", []):
                trechos_vistos[(t["doc"], t["secao"])] = t["score"]
            conversa.append(
                {"papel": "ferramenta", "id": c["id"], "nome": c["nome"], "resultado": json.dumps(resultado, ensure_ascii=False, default=str)}
            )

    logger.warning("Agente passou de %d passos sem resposta final (session_id=%s)", config.AGENTE_MAX_PASSOS, req.session_id)
    return ChatResponse(answer=SEM_RESPOSTA, needs_human=True, intent=_intent_pelas_ferramentas(executadas), ferramentas=executadas)
