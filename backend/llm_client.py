"""Cliente de LLM do agente.

gerar(prompt) recebe o prompt pronto e devolve o texto do modelo, que deve ser um JSON
no formato ChatResponse (o formato é pedido na seção # FORMATO de prompts/agente_v1.md).

Provedores (LLM_PROVIDER no .env):
  - mock: já funciona, sem chave. Devolve um JSON válido para testar o fluxo de ponta a ponta.
  - openai | anthropic | gemini: substitua pelo llm_client.py da Aula 01.
"""

import json
import re

import httpx

import config

# Lê as tags <doc ...> que como_xml() coloca no prompt, para o mock citar uma fonte de verdade.
_DOC = re.compile(r'<doc id="(?P<doc>[^"]+)" secao="(?P<secao>[^"]+)" score="(?P<score>[\d.]+)">')


def _gerar_mock(prompt: str) -> str:
    docs = _DOC.findall(prompt)
    if docs:
        doc, secao, score = docs[0]
        resposta = {
            "answer": f"[mock] Resposta simulada com base em {doc}, seção {secao}.",
            "sources": [{"doc": doc, "secao": secao, "score": float(score)}],
            "needs_human": False,
            "intent": "politica",
        }
    else:
        resposta = {
            "answer": "[mock] Resposta simulada. Configure LLM_PROVIDER no .env para usar um modelo real.",
            "sources": [],
            "needs_human": False,
            "intent": "outros",
        }
    return json.dumps(resposta, ensure_ascii=False)


TIMEOUT_LLM_S = 60.0
_CERCA = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def _gerar_openai(prompt: str) -> str:
    """Chama qualquer API compatível com OpenAI (inclui o gateway da FIAP) via /chat/completions."""
    base = config.LLM_BASE_URL or "https://api.openai.com/v1"
    resp = httpx.post(
        f"{base}/chat/completions",
        headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
        json={
            "model": config.LLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
        },
        timeout=TIMEOUT_LLM_S,
    )
    resp.raise_for_status()
    texto = resp.json()["choices"][0]["message"]["content"] or ""
    cercado = _CERCA.match(texto)
    return (cercado.group(1) if cercado else texto).strip()


def _gerar_anthropic(prompt: str) -> str:
    raise NotImplementedError("Lab 2 · Parte 2: substitua pelo llm_client.py da Aula 01 (anthropic)")


def _gerar_gemini(prompt: str) -> str:
    raise NotImplementedError("Lab 2 · Parte 2: substitua pelo llm_client.py da Aula 01 (gemini)")


_PROVEDORES = {
    "mock": _gerar_mock,
    "openai": _gerar_openai,
    "anthropic": _gerar_anthropic,
    "gemini": _gerar_gemini,
}


def gerar(prompt: str) -> str:
    """Envia o prompt ao provedor configurado e devolve o texto da resposta."""
    return _PROVEDORES[config.LLM_PROVIDER](prompt)
