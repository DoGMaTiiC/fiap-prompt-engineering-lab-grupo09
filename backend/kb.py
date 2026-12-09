"""Base de conhecimento das políticas da Quantum Commerce (Lab 2 · Parte 1).

Os documentos vêm da Quantum Commerce API (/api/v1/kb). Baixe para dataset/ com:
    python baixar_kb.py

Pipeline:
    trechos(pasta)  -> lê cada quantum_*.md e divide por "## seção"
    indexar()       -> gera os embeddings dos trechos e grava kb_index/vetores.npy e kb_index/meta.json
    buscar(p, k=3)  -> gera o embedding da pergunta e devolve o top-k por similaridade de cosseno

CLI:
    python kb.py indexar
    python kb.py buscar "Quantos dias tenho para devolver?"

Lembretes para o modelo intfloat/multilingual-e5-small (config.EMBEDDING_MODEL):
  - Trechos da base recebem o prefixo "passage: "; perguntas recebem "query: ".
  - Use normalize_embeddings=True em model.encode(): assim o produto escalar é o cosseno.
  - Use o MESMO modelo na indexação e na busca. Trocou o modelo? Rode indexar de novo.

Dependências: pip install -r requirements-lab2.txt
Importe numpy e sentence_transformers DENTRO das funções, para o backend subir sem elas.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import config

VETORES_PATH = config.KB_INDEX_DIR / "vetores.npy"
META_PATH = config.KB_INDEX_DIR / "meta.json"


_SECAO = re.compile(r"^##\s+(?P<secao>\d+(?:\.\d+)*)\s+(?P<titulo>.+?)\s*$")
_CAMPO = re.compile(r"^-\s+(?P<chave>[^:]+):\s*(?P<valor>.+?)\s*$")

_cache: dict = {}


def trechos(pasta: Path | str = config.DATASET_DIR) -> list[dict]:
    """Lê os arquivos quantum_*.md da pasta e divide cada um por seção "## ".

    Devolve uma lista de dicionários, um por seção:
        {"doc", "secao" (ex.: "3.1"), "titulo", "versao", "vigencia", "texto"}
    """
    resultado: list[dict] = []
    for arquivo in sorted(Path(pasta).glob("quantum_*.md")):
        cabecalho: dict[str, str] = {}
        atual: dict | None = None
        corpo: list[str] = []

        def fechar() -> None:
            if atual is not None:
                atual["texto"] = " ".join(" ".join(corpo).split())
                resultado.append(atual)

        for linha in arquivo.read_text(encoding="utf-8").splitlines():
            m = _SECAO.match(linha)
            if m:
                fechar()
                atual = {
                    "doc": arquivo.name,
                    "secao": m["secao"],
                    "titulo": m["titulo"],
                    "versao": cabecalho.get("Versão", ""),
                    "vigencia": cabecalho.get("Vigência", ""),
                }
                corpo = []
            elif atual is None:
                c = _CAMPO.match(linha)
                if c:
                    cabecalho[c["chave"].strip()] = c["valor"]
            else:
                corpo.append(linha)
        fechar()
    return resultado


def _embeddings(textos: list[str], tipo: str):
    """Embeddings normalizados (n, dim). tipo: "passage" (trechos) ou "query" (pergunta)."""
    import numpy as np

    if config.EMBEDDING_PROVIDER == "gateway":
        import httpx

        resp = httpx.post(
            f"{config.LLM_BASE_URL}/embeddings",
            headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
            json={"model": config.EMBEDDING_MODEL, "input": textos},
            timeout=60.0,
        )
        resp.raise_for_status()
        dados = sorted(resp.json()["data"], key=lambda d: d["index"])
        m = np.array([d["embedding"] for d in dados], dtype="float32")
        return m / np.linalg.norm(m, axis=1, keepdims=True)

    from sentence_transformers import SentenceTransformer

    if "modelo" not in _cache:
        _cache["modelo"] = SentenceTransformer(config.EMBEDDING_MODEL)
    prefixo = "passage: " if tipo == "passage" else "query: "
    return _cache["modelo"].encode([prefixo + t for t in textos], normalize_embeddings=True)


def indexar() -> None:
    """Gera os embeddings de todos os trechos e grava o índice em kb_index/."""
    import numpy as np

    ts = trechos()
    if not ts:
        raise FileNotFoundError(f"Nenhum quantum_*.md em {config.DATASET_DIR}. Rode: python baixar_kb.py")
    vetores = _embeddings([f"{t['titulo']}. {t['texto']}" for t in ts], "passage")
    config.KB_INDEX_DIR.mkdir(exist_ok=True)
    np.save(VETORES_PATH, vetores)
    META_PATH.write_text(json.dumps(ts, ensure_ascii=False, indent=1), encoding="utf-8")
    _cache.pop("indice", None)
    print(f"{len(ts)} trechos indexados")


def _indice():
    import numpy as np

    if "indice" not in _cache:
        if not VETORES_PATH.exists() or not META_PATH.exists():
            raise FileNotFoundError(f"{VETORES_PATH} (rode: python kb.py indexar)")
        _cache["indice"] = (np.load(VETORES_PATH), json.loads(META_PATH.read_text(encoding="utf-8")))
    return _cache["indice"]


def buscar(pergunta: str, k: int = 3) -> list[dict]:
    """Devolve os k trechos mais parecidos com a pergunta, do maior para o menor score."""
    import numpy as np

    vetores, meta = _indice()
    q = _embeddings([pergunta], "query")[0]
    scores = vetores @ q
    return [{**meta[i], "score": float(scores[i])} for i in np.argsort(-scores)[:k]]


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Base de conhecimento da Quantum Commerce")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("indexar", help=f"indexa os quantum_*.md de {config.DATASET_DIR}")
    p_buscar = sub.add_parser("buscar", help="busca os trechos mais parecidos com a pergunta")
    p_buscar.add_argument("pergunta")
    p_buscar.add_argument("-k", type=int, default=3)
    args = parser.parse_args()

    try:
        if args.comando == "indexar":
            indexar()
            print(f"Índice gravado em {config.KB_INDEX_DIR} (modelo {config.EMBEDDING_MODEL})")
        else:
            for pos, t in enumerate(buscar(args.pergunta, args.k), start=1):
                marca = "ok " if t["score"] >= config.KB_LIMIAR else "   "
                print(f"{pos}. {marca}{t['score']:.3f}  {t['doc']} · {t['secao']}")
                print(f"   {t['texto'][:160].strip()}...")
            print(f"\n(limiar atual: {config.KB_LIMIAR:.2f})")
    except NotImplementedError as erro:
        print(f"Ainda não implementado. {erro}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
