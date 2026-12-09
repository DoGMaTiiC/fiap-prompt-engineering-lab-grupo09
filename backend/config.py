"""Configuração do backend, lida do arquivo .env.

Copie .env.example para .env e ajuste os valores. Nunca versione o .env.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _ler(nome: str, padrao: str = "") -> str:
    return os.getenv(nome, padrao).strip()


# Front autorizado no CORS. Aceita mais de uma origem separada por vírgula.
FRONT_URL = _ler("FRONT_URL", "http://localhost:5173")
FRONT_ORIGENS = [origem.strip() for origem in FRONT_URL.split(",") if origem.strip()]

# APIs da Quantum Commerce (sem autenticação; o X-Lab-Group identifica o grupo)
QUANTUM_API_URL = _ler(
    "QUANTUM_API_URL", "https://tool-automation-fiap-production.up.railway.app/api/v1"
).rstrip("/")
QUANTUM_LAB_GROUP = _ler("QUANTUM_LAB_GROUP", "anonymous")
QUANTUM_API_MODE = _ler("QUANTUM_API_MODE", "mock").lower()  # mock | real

# LLM
LLM_PROVIDER = _ler("LLM_PROVIDER", "mock").lower()  # mock | openai | anthropic | gemini
LLM_API_KEY = _ler("LLM_API_KEY")
LLM_MODEL = _ler("LLM_MODEL")  # ex.: o mesmo modelo usado na Aula 01
# compat com o llm_client.py do grupo (Aula 02): gateway OpenAI-compatible
LLM_BASE_URL = _ler("LLM_BASE_URL")

# Base de conhecimento (Lab 2)
EMBEDDING_MODEL = _ler("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
# compat com o kb.py do grupo (Aula 02): o v1 escolhe gateway ou modelo local
EMBEDDING_PROVIDER = _ler("EMBEDDING_PROVIDER", "local").lower()
KB_LIMIAR = float(_ler("KB_LIMIAR", "0.80"))
DATASET_DIR = (BASE_DIR / _ler("DATASET_DIR", "../dataset")).resolve()
KB_INDEX_DIR = BASE_DIR / "kb_index"

# Agente v2 (Aula 03): memoria = busca do v1 em kb_index/; qdrant = kb_qdrant.py
KB_BACKEND = _ler("KB_BACKEND", "memoria").lower()
KB_TOP_K = int(_ler("KB_TOP_K", "3"))
QDRANT_PATH = (BASE_DIR / _ler("QDRANT_PATH", "qdrant_data")).resolve()  # modo local embutido
QDRANT_URL = _ler("QDRANT_URL")  # opcional: servidor Qdrant (ex.: http://localhost:6333)
QDRANT_COLECAO = _ler("QDRANT_COLECAO", "quantum_kb")
DATASET_LAB3_DIR = (BASE_DIR / _ler("DATASET_LAB3_DIR", "../dataset_lab3")).resolve()

if QUANTUM_API_MODE not in {"mock", "real"}:
    raise ValueError(f"QUANTUM_API_MODE inválido: {QUANTUM_API_MODE!r}. Use 'mock' ou 'real'.")

if KB_BACKEND not in {"memoria", "qdrant"}:
    raise ValueError(f"KB_BACKEND inválido: {KB_BACKEND!r}. Use 'memoria' ou 'qdrant'.")

if LLM_PROVIDER not in {"mock", "openai", "anthropic", "gemini"}:
    raise ValueError(
        f"LLM_PROVIDER inválido: {LLM_PROVIDER!r}. Use 'mock', 'openai', 'anthropic' ou 'gemini'."
    )
