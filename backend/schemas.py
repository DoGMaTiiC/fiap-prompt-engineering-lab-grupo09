"""Contrato da API entre o front e o backend. Não altere os nomes dos campos."""

from typing import Literal

from pydantic import BaseModel, Field

Intent = Literal["pedido", "politica", "cupom", "ambos", "recusa", "outros", "desconhecida"]


class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=2000)


class Fonte(BaseModel):
    doc: str  # ex.: "quantum_returns.md"
    secao: str  # ex.: "3.1"
    score: float  # similaridade de 0 a 1, calculada pela busca (nunca pelo LLM)


class Chamada(BaseModel):
    """Uma ferramenta executada pelo agente nesta resposta (aparece no painel Inspecionar)."""

    nome: str
    argumentos: dict
    ok: bool  # False quando a ferramenta devolveu {"erro": ...}


class ChatResponse(BaseModel):
    answer: str
    sources: list[Fonte] = []
    needs_human: bool = False
    intent: Intent = "desconhecida"
    ferramentas: list[Chamada] = []
