"""Testes do loop do agente e das ferramentas, com o LLM mock e a API falsa (conftest.py).

Rodar a partir de backend/:  pytest
"""

import json

import agent
import kb
import llm_client
import tools
from schemas import ChatRequest


def _perguntar(mensagem: str, session_id: str = "t"):
    return agent.responder(ChatRequest(session_id=session_id, message=mensagem))


def test_kb_ordena_pelo_score():
    trechos = kb.buscar("Quantos dias tenho para devolver?", k=2)
    assert trechos[0]["doc"] == "quantum_returns.md"
    assert trechos[0]["score"] > trechos[1]["score"]


def test_politica_passa_pela_busca_e_cita_fonte():
    r = _perguntar("Quantos dias tenho para devolver?")
    assert [c.nome for c in r.ferramentas] == ["buscar_base_conhecimento"]
    assert r.intent == "politica"
    assert r.sources and r.sources[0].doc == "quantum_returns.md"


def test_pedido_passa_pela_api():
    r = _perguntar("Meu pedido ORD-2026-10005 já chegou?")
    assert [c.nome for c in r.ferramentas] == ["consultar_pedido"]
    assert r.intent == "pedido"
    assert "delivered" in r.answer


def test_pedido_inexistente_vira_erro_da_ferramenta():
    resultado = tools.executar("consultar_pedido", {"order_id": "ORD-2026-00000"})
    assert "erro" in resultado


def test_ferramenta_desconhecida_e_argumento_invalido_nao_quebram():
    assert "erro" in tools.executar("apagar_tudo", {})
    assert "erro" in tools.executar("consultar_pedido", {"pedido": "ORD-2026-10005"})


def test_fonte_inventada_pelo_llm_e_descartada(monkeypatch):
    respostas = iter(
        [
            llm_client.Resposta(chamadas=[{"id": "1", "nome": "buscar_base_conhecimento", "argumentos": {"pergunta": "devolver"}}]),
            llm_client.Resposta(
                texto=json.dumps(
                    {
                        "answer": "Até 7 dias.",
                        "sources": [
                            {"doc": "quantum_returns.md", "secao": "3.1", "score": 0.99},
                            {"doc": "inventado.md", "secao": "9.9", "score": 0.99},
                        ],
                        "needs_human": False,
                        "intent": "politica",
                    }
                )
            ),
        ]
    )
    monkeypatch.setattr(llm_client, "conversar", lambda *a: next(respostas))
    r = _perguntar("Quantos dias tenho para devolver?")
    assert [(f.doc, f.secao) for f in r.sources] == [("quantum_returns.md", "3.1")]
    assert r.sources[0].score != 0.99  # score real da busca, não o do LLM


def test_texto_solto_do_llm_vira_answer(monkeypatch):
    monkeypatch.setattr(llm_client, "conversar", lambda *a: llm_client.Resposta(texto="Olá! Como posso ajudar?"))
    r = _perguntar("Oi")
    assert r.answer == "Olá! Como posso ajudar?"


def test_loop_sem_fim_vira_needs_human(monkeypatch):
    chamada = {"id": "1", "nome": "buscar_base_conhecimento", "argumentos": {"pergunta": "x"}}
    monkeypatch.setattr(llm_client, "conversar", lambda *a: llm_client.Resposta(chamadas=[chamada]))
    r = _perguntar("Oi")
    assert r.needs_human is True
    assert r.answer == agent.SEM_RESPOSTA


def test_historico_da_sessao_vai_para_o_llm(monkeypatch):
    vistas = []

    def espia(sistema, mensagens, ferramentas):
        vistas.append([m.get("texto") for m in mensagens if m["papel"] == "usuario"])
        return llm_client.Resposta(texto='{"answer": "ok"}')

    monkeypatch.setattr(llm_client, "conversar", espia)
    _perguntar("primeira", session_id="hist")
    _perguntar("segunda", session_id="hist")
    assert vistas[-1] == ["primeira", "segunda"]


def test_prompt_sistema_sem_comentarios():
    assert "<!--" not in agent.prompt_sistema()


def test_endpoints_da_api_sao_registrados_por_ferramenta(monkeypatch):
    import httpx

    import config
    import quantum_client

    def get_falso(url, params=None, **_):
        req = httpx.Request("GET", url, params=params)
        return httpx.Response(200, json={"id": "ORD-2026-10005"}, request=req)

    monkeypatch.setattr(quantum_client.httpx, "get", get_falso)
    monkeypatch.setattr(config, "QUANTUM_API_URL", "https://api.teste/api/v1")
    with quantum_client.registrar() as endpoints:
        quantum_client._get("/orders/ORD-2026-10005")
        quantum_client._get("/customers/search", email="a@b.com")
    assert endpoints == [
        {"metodo": "GET", "rota": "/orders/ORD-2026-10005", "status": 200},
        {"metodo": "GET", "rota": "/customers/search?email=a@b.com", "status": 200},
    ]


def test_resposta_traz_os_endpoints_de_cada_ferramenta():
    _perguntar("Quantos dias tenho para devolver?")  # primeira busca baixa os chunks
    r = _perguntar("E para trocar?")
    assert r.ferramentas[0].endpoints[0].rota == "/kb/chunks"
    assert r.ferramentas[0].endpoints[0].status == "cache"
