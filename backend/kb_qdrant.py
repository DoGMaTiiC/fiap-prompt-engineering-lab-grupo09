"""Base de conhecimento do agente v2 no Qdrant (Aula 03 · Lab 1).

O v1 (kb.py) guarda os vetores em memória, sem metadados para filtrar. O v2 grava cada chunk
como um ponto do Qdrant: vetor de 384 dimensões (cosseno) + payload com os metadados.

    criar_colecao(colecao, recriar)     -> coleção com distância cosseno e índices (TODO Lab 1 · Parte 1)
    indexar(chunks, colecao)            -> embeddings + payload + ID estável + upsert (TODO Lab 1 · Parte 1)
    buscar(pergunta, k, filtro_vigente) -> top-k com score e payload, filtro integrado (TODO Lab 1 · Parte 2)
    remover_documento(doc, colecao)     -> apaga os pontos de um documento (ou de uma versão)

Qdrant em modo local embutido: os dados ficam em QDRANT_PATH (padrão backend/qdrant_data/), sem
Docker. Só um processo por vez pode abrir essa pasta: pare o uvicorn antes de rodar indexar.py,
ou use um servidor Qdrant com QDRANT_URL.

CLI:
    python kb_qdrant.py info
    python kb_qdrant.py buscar "Quantos dias tenho para devolver?"
    python kb_qdrant.py buscar "Quantos dias tenho para devolver?" --sem-filtro -k 5
    python kb_qdrant.py remover quantum_returns.md --versao 2.0

Dependências: pip install -r requirements-lab3.txt
Importe qdrant_client DENTRO das funções, para o backend subir sem ele.
"""

import argparse
import atexit
import sys
import uuid
import warnings
from functools import lru_cache

import config

# Namespace fixo do uuid5: o mesmo chunk gera sempre o mesmo ID, em qualquer máquina.
NAMESPACE = uuid.UUID("6f1c2a4e-3b8d-5e7f-9a10-c0ffee0a2026")

DIMENSAO = 384  # intfloat/multilingual-e5-small

# Campos do payload de cada ponto, nesta ordem.
CAMPOS_PAYLOAD = (
    "doc", "secao", "titulo", "caminho", "categoria", "versao", "vigencia", "status",
    "estrategia", "posicao", "modelo_embedding", "texto",
)

# Campos com índice de payload: são os que os filtros usam.
CAMPOS_INDICE = ("status", "doc", "categoria")


@lru_cache(maxsize=1)
def modelo():
    """O mesmo modelo de embeddings do v1 (config.EMBEDDING_MODEL), carregado uma vez por processo."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(config.EMBEDDING_MODEL)


@lru_cache(maxsize=1)
def cliente():
    """Um cliente por processo. No modo local, um segundo cliente na mesma pasta dá erro de lock."""
    from qdrant_client import QdrantClient

    cl = QdrantClient(url=config.QDRANT_URL) if config.QDRANT_URL else QdrantClient(path=str(config.QDRANT_PATH))
    atexit.register(cl.close)  # libera o lock da pasta ao sair, sem ruído no terminal
    return cl


def criar_colecao(colecao: str = config.QDRANT_COLECAO, recriar: bool = False) -> None:
    """Cria a coleção (384 dimensões, cosseno) e os índices de payload em status, doc e categoria."""
    from qdrant_client import models

    cl = cliente()
    if recriar and cl.collection_exists(colecao):
        cl.delete_collection(colecao)
    if cl.collection_exists(colecao):
        return
    # No modo local o índice de payload não acelera nada e avisa com um UserWarning (silenciado aqui).
    # O código é o mesmo de um servidor Qdrant, onde o índice é o que torna o filtro rápido.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        # TODO [Aula 03 · Lab 1 · Parte 1] Crie a coleção e os índices de payload:
        #   1. cl.create_collection(collection_name=colecao, vectors_config=models.VectorParams(...)),
        #      com size=DIMENSAO e a distância de cosseno (models.Distance);
        #   2. para cada campo de CAMPOS_INDICE, cl.create_payload_index(colecao, field_name=...,
        #      field_schema=models.PayloadSchemaType.KEYWORD): são os campos que o filtro vai usar.
        cl.create_collection(
            collection_name=colecao,
            vectors_config=models.VectorParams(size=DIMENSAO, distance=models.Distance.COSINE),
        )
        for campo in CAMPOS_INDICE:
            cl.create_payload_index(
                collection_name=colecao,
                field_name=campo,
                field_schema=models.PayloadSchemaType.KEYWORD,
            )


def contar(colecao: str = config.QDRANT_COLECAO) -> int:
    return cliente().count(colecao, exact=True).count


def indexar(chunks: list[dict], colecao: str = config.QDRANT_COLECAO) -> int:
    """Gera os embeddings dos chunks e grava na coleção com upsert. Devolve quantos pontos enviou.

    Cada chunk vem de chunkers.gerar() e já tem doc, secao, titulo, caminho, categoria, versao,
    vigencia, status, estrategia, posicao e texto.
    """
    from qdrant_client import models

    if not chunks:
        raise ValueError("Nenhum chunk para indexar. Rode antes: python baixar_kb.py")

    # TODO [Aula 03 · Lab 1 · Parte 1] Indexe os chunks:
    #   1. vetores = modelo().encode([...], normalize_embeddings=True), com o prefixo "passage: "
    #      antes do texto de cada chunk (é o mesmo modelo e o mesmo prefixo do v1);
    #   2. para cada par (c, vetor): payload com os campos de CAMPOS_PAYLOAD ("modelo_embedding" vem de
    #      config.EMBEDDING_MODEL; copie também "texto_pai" se o chunk tiver: só o parent_child usa);
    #   3. ID estável: str(uuid.uuid5(NAMESPACE, f"{doc}|{versao}|{secao}|{estrategia}|{posicao}"));
    #   4. models.PointStruct(id=..., vector=vetor.tolist(), payload=payload);
    #   5. cliente().upsert(collection_name=colecao, points=pontos) e devolva len(pontos).
    # Teste: python indexar.py --estrategia secao duas vezes. A contagem de pontos não pode mudar.
    vetores = modelo().encode([f"passage: {c['texto']}" for c in chunks], normalize_embeddings=True)
    pontos = []
    for c, vetor in zip(chunks, vetores):
        payload = {campo: c.get(campo) for campo in CAMPOS_PAYLOAD}
        payload["modelo_embedding"] = config.EMBEDDING_MODEL
        if "texto_pai" in c:
            payload["texto_pai"] = c["texto_pai"]
        chave = f"{c['doc']}|{c['versao']}|{c['secao']}|{c['estrategia']}|{c['posicao']}"
        pontos.append(
            models.PointStruct(
                id=str(uuid.uuid5(NAMESPACE, chave)),
                vector=vetor.tolist(),
                payload=payload,
            )
        )
    cliente().upsert(collection_name=colecao, points=pontos)
    return len(pontos)


def buscar(
    pergunta: str,
    k: int | None = None,
    filtro_vigente: bool = True,
    colecao: str = config.QDRANT_COLECAO,
) -> list[dict]:
    """Devolve os k chunks mais parecidos com a pergunta, do maior para o menor score.

    Cada item é o payload do ponto acrescido de "score" (cosseno, a mesma escala do v1):
        {"doc": "...", "secao": "...", "versao": "...", "status": "vigente", "texto": "...", "score": 0.86}

    Com filtro_vigente=True, só entram pontos com status = "vigente". O filtro vai DENTRO da busca
    (query_filter do query_points): o Qdrant devolve k pontos vigentes, em vez de buscar k pontos
    e jogar fora os substituídos depois (pós-filtro), o que deixaria a lista com menos de k.
    """
    from qdrant_client import models

    k = k or config.KB_TOP_K
    # TODO [Aula 03 · Lab 1 · Parte 2] Busque no Qdrant:
    #   1. q = modelo().encode(...) da pergunta com o prefixo "query: " e normalize_embeddings=True;
    #   2. filtro: se filtro_vigente, models.Filter(must=[models.FieldCondition(key="status",
    #      match=models.MatchValue(value="vigente"))]); se não, None;
    #   3. resposta = cliente().query_points(collection_name=colecao, query=q.tolist(),
    #      query_filter=filtro, limit=k, with_payload=True). O filtro vai DENTRO da busca;
    #   4. _conferir_modelo(resposta.points, colecao) e devolva [{**p.payload, "score": float(p.score)} ...].
    # Teste: python kb_qdrant.py buscar "<pergunta da armadilha de versão>" com e sem --sem-filtro.
    q = modelo().encode(f"query: {pergunta}", normalize_embeddings=True)
    filtro = None
    if filtro_vigente:
        filtro = models.Filter(
            must=[models.FieldCondition(key="status", match=models.MatchValue(value="vigente"))]
        )
    resposta = cliente().query_points(
        collection_name=colecao,
        query=q.tolist(),
        query_filter=filtro,
        limit=k,
        with_payload=True,
    )
    _conferir_modelo(resposta.points, colecao)
    return [{**p.payload, "score": float(p.score)} for p in resposta.points]


def _conferir_modelo(pontos: list, colecao: str) -> None:
    """A coleção precisa ter sido indexada com o mesmo modelo de embeddings da busca."""
    usado = next((p.payload.get("modelo_embedding") for p in pontos), config.EMBEDDING_MODEL)
    if usado != config.EMBEDDING_MODEL:
        raise RuntimeError(f"Coleção {colecao} indexada com {usado}. Rode: python indexar.py --recriar")


def remover_documento(doc: str, colecao: str = config.QDRANT_COLECAO, versao: str | None = None) -> int:
    """Apaga os pontos de um documento (ou só de uma versão dele). Devolve quantos pontos saíram."""
    from qdrant_client import models

    condicoes = [models.FieldCondition(key="doc", match=models.MatchValue(value=doc))]
    if versao:
        condicoes.append(models.FieldCondition(key="versao", match=models.MatchValue(value=versao)))
    filtro = models.Filter(must=condicoes)
    antes = cliente().count(colecao, count_filter=filtro, exact=True).count
    cliente().delete(collection_name=colecao, points_selector=models.FilterSelector(filter=filtro))
    return antes


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Base de conhecimento do agente v2 no Qdrant")
    parser.add_argument("--colecao", default=config.QDRANT_COLECAO)
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("info", help="pontos da coleção por documento, versão e status")
    p_buscar = sub.add_parser("buscar", help="top-k com score e metadados")
    p_buscar.add_argument("pergunta")
    p_buscar.add_argument("-k", type=int, default=None)
    p_buscar.add_argument("--sem-filtro", action="store_true", help="inclui trechos substituídos")
    sub.add_parser("paridade", help="compara o top-3 do Qdrant com o top-3 do v1 do grupo (kb.buscar)")
    p_remover = sub.add_parser("remover", help="apaga os pontos de um documento")
    p_remover.add_argument("doc")
    p_remover.add_argument("--versao")
    args = parser.parse_args()

    try:
        if not cliente().collection_exists(args.colecao):
            print(f"A coleção {args.colecao} não existe. Rode: python indexar.py --colecao {args.colecao}")
            return 1
        if args.comando == "paridade":
            return _paridade(args.colecao)
        if args.comando == "info":
            return _info(args.colecao)
        if args.comando == "remover":
            n = remover_documento(args.doc, args.colecao, args.versao)
            print(f"{n} ponto(s) removido(s) de {args.colecao}. Restam {contar(args.colecao)}.")
            return 0
        filtro = "sem filtro" if args.sem_filtro else "status = vigente"
        print(f"Coleção {args.colecao} · {filtro} · limiar {config.KB_LIMIAR:.2f}\n")
        for pos, t in enumerate(buscar(args.pergunta, args.k, not args.sem_filtro, args.colecao), start=1):
            marca = "ok " if t["score"] >= config.KB_LIMIAR else "   "
            velho = "  [SUBSTITUÍDO]" if t["status"] != "vigente" else ""
            print(f"{pos}. {marca}{t['score']:.3f}  {t['doc']} v{t['versao']} · {t['secao']}  ({t['estrategia']}){velho}")
            print(f"   {t['texto'][:160].strip()}...")
    except NotImplementedError as erro:
        print(f"Ainda não implementado. {erro}")
        return 1
    except RuntimeError as erro:
        if "already accessed" in str(erro):
            print("A pasta do Qdrant está em uso por outro processo (o uvicorn?). Pare o servidor ou use QDRANT_URL.")
            return 1
        raise
    return 0


def _paridade(colecao: str) -> int:
    """Lab 1 · Parte 1: indexada com o corte do v1, a coleção deve achar o que o v1 do grupo acha.

    Compara o top-3 do kb.buscar() (o kb_index/ da Aula 02) com o top-3 vigente do Qdrant, sem filtro
    (o filtro é a Parte 2): os substituídos ficam de fora, porque o v1 não os conhece.
    """
    import kb
    import metricas

    perguntas = metricas.perguntas_do_grupo() + metricas.carregar_perguntas(avisar=False)
    iguais_top1 = iguais_top3 = 0
    for p in perguntas:
        v1 = [(t["doc"], t["secao"]) for t in kb.buscar(p["pergunta"], k=3)]
        v2 = [(t["doc"], t["secao"]) for t in buscar(p["pergunta"], k=6, filtro_vigente=False, colecao=colecao)
              if t["status"] == "vigente"][:3]
        iguais_top1 += v1[:1] == v2[:1]
        iguais_top3 += set(v1) == set(v2)
        marca = "igual " if v1 == v2 else "difere"
        print(f"{marca}  {p['id']}  v1: {', '.join(f'{d} · {s}' for d, s in v1)}")
        if v1 != v2:
            print(f"               v2: {', '.join(f'{d} · {s}' for d, s in v2)}")
    n = len(perguntas)
    print(f"\nMesmo top-1: {iguais_top1}/{n} · mesmo conjunto no top-3: {iguais_top3}/{n}")
    print("Diferenças pequenas são normais: o texto que o seu kb.py manda para o embedding pode não ser igual ao")
    print("do corte 'secao' (título + texto). Diferenças grandes indicam erro no payload ou na indexação.")
    return 0


def _info(colecao: str) -> int:
    from collections import Counter

    pontos, _ = cliente().scroll(colecao, limit=10_000, with_payload=True, with_vectors=False)
    grupos = Counter((p.payload["doc"], p.payload["versao"], p.payload["status"], p.payload["estrategia"]) for p in pontos)
    print(f"Coleção {colecao}: {len(pontos)} pontos\n")
    for (doc, versao, status, estrategia), n in sorted(grupos.items()):
        print(f"  {doc:<22} v{versao:<5} {status:<12} {estrategia:<13} {n:>3} pontos")
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
