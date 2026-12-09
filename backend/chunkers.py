"""Estratégias de chunking do agente v2 (Aula 03 · Lab 2).

Lê os quantum_*.md de dataset/ (base da API) e de dataset_lab3/ (fixtures do lab) e devolve
uma lista de chunks, todos no mesmo formato:

    {
        "doc": "quantum_returns.md",
        "secao": "3.1",                    # seção onde o chunk começa
        "titulo": "Direito de arrependimento: prazo para devolver",
        "caminho": "Política de Trocas e Devoluções › 3.1 Direito de arrependimento: prazo para devolver",
        "categoria": "devolucao",
        "versao": "3.2",
        "vigencia": "2026-01-01",
        "status": "vigente",               # ou "substituido" (cabeçalho "- Status:" das fixtures)
        "estrategia": "structural",        # preenchido por gerar()
        "posicao": 4,                      # ordem do chunk no documento, preenchida por gerar()
        "texto": "...",                    # o que vai para o embedding e para o prompt
    }

| Estratégia     | Unidade                                                  | Estado                  |
|----------------|----------------------------------------------------------|-------------------------|
| `secao`        | uma seção "## " = um chunk (é o corte do agente v1)      | completo                |
| `fixed`        | n palavras seguidas, sem olhar para as seções            | completo                |
| `recursive`    | parágrafos e frases agrupados até max_palavras           | completo                |
| `structural`   | seção com o caminho de títulos, subdividida se for longa | TODO Lab 2 · Parte 2    |
| `parent_child` | filhos pequenos na busca, seção inteira no prompt        | desafio opcional        |

CLI:
    python chunkers.py resumo
    python chunkers.py resumo --estrategia fixed --n 60 --overlap 15
    python chunkers.py teste              # confere o structural() do Lab 2 · Parte 2
"""

import argparse
import re
import statistics
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import config

# Pastas lidas por padrão: a base da API e as fixtures da Aula 03.
PASTAS = [config.DATASET_DIR, config.DATASET_LAB3_DIR]


# ---------------------------------------------------------------- leitura dos documentos


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def documentos(pastas: list[Path] | None = None) -> list[dict]:
    """Um item por arquivo quantum_*.md: metadados do cabeçalho e o corpo a partir do primeiro "## "."""
    docs = []
    for pasta in pastas or PASTAS:
        for arquivo in sorted(Path(pasta).glob("quantum_*.md")):
            cabecalho, sep, corpo = arquivo.read_text(encoding="utf-8").partition("\n## ")
            meta = {k.strip(): v.strip() for k, v in re.findall(r"^-\s*([^:]+):\s*(.+)$", cabecalho, re.M)}
            titulo = re.search(r"^# (.+)$", cabecalho, re.M)
            docs.append(
                {
                    "arquivo": arquivo,
                    "doc": meta.get("Documento", arquivo.name),
                    "titulo_doc": titulo.group(1).strip() if titulo else arquivo.stem,
                    "categoria": meta.get("Categoria", ""),
                    "versao": meta.get("Versão", ""),
                    "vigencia": meta.get("Vigência", ""),
                    "status": _sem_acento(meta.get("Status", "vigente")).lower(),
                    "corpo": "## " + corpo if sep else "",
                }
            )
    return docs


def secoes(pastas: list[Path] | None = None) -> list[dict]:
    """Uma seção "## " = um item: o mesmo corte do trechos() do v1 (e do GET /api/v1/kb/chunks),
    com os metadados do documento e o caminho de títulos.

    É reimplementado aqui, e não importado do kb.py, para funcionar com o v1 de qualquer grupo.
    """
    resultado = []
    for d in documentos(pastas):
        for bloco in re.split(r"^## ", d["corpo"], flags=re.M)[1:]:
            linha, _, corpo = bloco.partition("\n")
            numero, _, titulo = linha.strip().partition(" ")
            texto = " ".join(corpo.split())
            if texto:
                resultado.append(
                    {
                        **_metadados(d),
                        "secao": numero,
                        "titulo": titulo.strip(),
                        "caminho": f"{d['titulo_doc']} › {numero} {titulo.strip()}",
                        "texto": texto,
                    }
                )
    return resultado


def _metadados(d: dict) -> dict:
    return {campo: d[campo] for campo in ("doc", "categoria", "versao", "vigencia", "status")}


def _chunk(d: dict, secao: str, titulo: str, texto: str) -> dict:
    """Chunk de um corte que não respeita seções: secao e titulo são os de onde ele começa."""
    return {
        **_metadados(d),
        "secao": secao,
        "titulo": titulo,
        "caminho": f'{d["titulo_doc"]} › {secao} {titulo}',
        "texto": texto,
    }


def agrupar_frases(texto: str, max_palavras: int) -> list[str]:
    """Divide o texto em pedaços de até max_palavras sem cortar frases.

    Uma frase sozinha maior que o limite é cortada por palavras.
        agrupar_frases("Frase um. Frase dois.", 3) -> ["Frase um.", "Frase dois."]
    """
    frases: list[list[str]] = []
    for frase in re.split(r"(?<=[.!?])\s+", texto.strip()):
        palavras = frase.split()
        frases.extend(palavras[i : i + max_palavras] for i in range(0, len(palavras), max_palavras))

    pedacos: list[list[str]] = []
    for frase in frases:
        if pedacos and len(pedacos[-1]) + len(frase) <= max_palavras:
            pedacos[-1].extend(frase)
        else:
            pedacos.append(list(frase))
    return [" ".join(p) for p in pedacos]


# ---------------------------------------------------------------- estratégias


def secao(pastas: list[Path] | None = None) -> list[dict]:
    """Um chunk por seção, com o título na frente: o mesmo corte e o mesmo texto do agente v1."""
    return [{**s, "texto": f'{s["titulo"]}. {s["texto"]}'} for s in secoes(pastas)]


def _palavras(d: dict) -> list[tuple[str, str, str]]:
    """(palavra, secao, titulo) de todo o corpo do documento. Os títulos "## " entram sem o "##"."""
    atual = ("", "")
    saida = []
    for linha in d["corpo"].splitlines():
        if linha.startswith("## "):
            linha = linha[3:].strip()
            numero, _, nome = linha.partition(" ")
            atual = (numero, nome)
        saida.extend((p, *atual) for p in linha.split())
    return saida


def fixed(n: int = 60, overlap: int = 0, pastas: list[Path] | None = None) -> list[dict]:
    """Janelas de n palavras sobre o documento inteiro, avançando n - overlap palavras por vez.

    É o corte "ingênuo": não olha para seções nem frases. Um chunk pode começar no meio de uma
    regra e terminar no título da seção seguinte.
    """
    if not 0 <= overlap < n:
        raise ValueError("overlap precisa ficar entre 0 e n - 1")
    chunks = []
    for d in documentos(pastas):
        ps = _palavras(d)
        for inicio in range(0, len(ps), n - overlap):
            janela = ps[inicio : inicio + n]
            chunks.append(_chunk(d, janela[0][1], janela[0][2], " ".join(p for p, _, _ in janela)))
            if inicio + n >= len(ps):
                break
    return chunks


def recursive(max_palavras: int = 120, pastas: list[Path] | None = None) -> list[dict]:
    """Corte recursivo, como o RecursiveCharacterTextSplitter: parágrafo, depois frase, depois palavra.

    Os pedaços vizinhos são agrupados até max_palavras, mesmo que sejam de seções diferentes.
    O título "## " é só mais um parágrafo: pode ficar no fim de um chunk, separado do seu texto.
    """
    chunks = []
    for d in documentos(pastas):
        blocos: list[tuple[str, str, str]] = []
        atual = ("", "")
        for paragrafo in re.split(r"\n\s*\n", d["corpo"]):
            paragrafo = " ".join(paragrafo.split())
            if paragrafo.startswith("## "):
                paragrafo = paragrafo[3:]
                numero, _, nome = paragrafo.partition(" ")
                atual = (numero, nome)
            if paragrafo:
                blocos.extend((p, *atual) for p in agrupar_frases(paragrafo, max_palavras))

        grupo: list[tuple[str, str, str]] = []
        for bloco in blocos + [("", "", "")]:  # o bloco vazio no fim fecha o último grupo
            tamanho = sum(len(b[0].split()) for b in grupo)
            if grupo and (not bloco[0] or tamanho + len(bloco[0].split()) > max_palavras):
                chunks.append(_chunk(d, grupo[0][1], grupo[0][2], " ".join(b[0] for b in grupo)))
                grupo = []
            if bloco[0]:
                grupo.append(bloco)
    return chunks


def structural(max_palavras: int = 120, pastas: list[Path] | None = None) -> list[dict]:
    """Chunking estrutural: respeita as seções e leva o caminho de títulos para dentro do texto.

    Para cada seção de secoes() (o corte por seção do trechos() do v1):
      - o texto do chunk começa pelo caminho, ex.:
        "Política de Trocas e Devoluções › 3.3 Produtos que não podem ser devolvidos...\\n<texto>";
      - seção com mais de max_palavras vira vários chunks, todos começando pelo mesmo caminho.
    """
    chunks = []
    for s in secoes(pastas):
        for pedaco in agrupar_frases(s["texto"], max_palavras):
            chunks.append({**s, "texto": f'{s["caminho"]}\n{pedaco}'})
    return chunks


def parent_child(max_filho: int = 40, pastas: list[Path] | None = None) -> list[dict]:
    """Desafio opcional. Filhos pequenos (até max_filho palavras) vão para o embedding;
    o pai (a seção inteira, com o caminho) vai para o prompt, no campo extra "texto_pai".
    """
    chunks = []
    for s in secoes(pastas):
        texto_pai = f'{s["caminho"]}\n{s["texto"]}'
        for pedaco in agrupar_frases(s["texto"], max_filho):
            chunks.append({**s, "texto": f'{s["caminho"]}\n{pedaco}', "texto_pai": texto_pai})
    return chunks


ESTRATEGIAS = {
    "secao": secao,
    "fixed": fixed,
    "recursive": recursive,
    "structural": structural,
    "parent_child": parent_child,
}

# Nomes em português aceitos na linha de comando.
APELIDOS = {"estrutural": "structural", "fixo": "fixed", "recursivo": "recursive", "pai_filho": "parent_child"}


def gerar(estrategia: str, pastas: list[Path] | None = None, **params) -> list[dict]:
    """Roda a estratégia e preenche "estrategia" e "posicao" (ordem do chunk em cada doc e versão)."""
    estrategia = APELIDOS.get(estrategia, estrategia)
    chunks = ESTRATEGIAS[estrategia](pastas=pastas, **params)
    contagem: Counter = Counter()
    for c in chunks:
        chave = (c["doc"], c["versao"])
        c["estrategia"] = estrategia
        c["posicao"] = contagem[chave]
        contagem[chave] += 1
    return chunks


def parametros_aceitos(estrategia: str) -> tuple[str, ...]:
    """Os parâmetros que cada estratégia aceita."""
    return {"fixed": ("n", "overlap"), "recursive": ("max_palavras",), "structural": ("max_palavras",),
            "parent_child": ("max_filho",)}.get(APELIDOS.get(estrategia, estrategia), ())


def parametros(args: argparse.Namespace, estrategia: str) -> dict:
    """Escolhe, entre os argumentos da linha de comando, os que a estratégia aceita."""
    nomes = parametros_aceitos(estrategia)
    return {nome: getattr(args, nome) for nome in nomes if getattr(args, nome, None) is not None}


def rotulo(estrategia: str, params: dict) -> str:
    """Ex.: "fixed n=60 overlap=15"."""
    return " ".join([APELIDOS.get(estrategia, estrategia)] + [f"{k}={v}" for k, v in params.items()])


def adicionar_argumentos(parser: argparse.ArgumentParser) -> None:
    """Argumentos de chunking comuns a indexar.py, inspecionar.py e chunkers.py."""
    parser.add_argument("--estrategia", default="structural",
                        choices=sorted(ESTRATEGIAS) + sorted(APELIDOS))
    parser.add_argument("--n", type=int, help="fixed: palavras por chunk (padrão 60)")
    parser.add_argument("--overlap", type=int, help="fixed: palavras repetidas entre chunks (padrão 0)")
    parser.add_argument("--max-palavras", dest="max_palavras", type=int,
                        help="recursive e structural: tamanho máximo (padrão 120)")
    parser.add_argument("--max-filho", dest="max_filho", type=int, help="parent_child: tamanho do filho")


# ---------------------------------------------------------------- CLI


def _resumo(args: argparse.Namespace) -> int:
    estrategias = [args.estrategia] if args.estrategia_informada else ["secao", "fixed", "recursive", "structural"]
    print(f"{'estratégia':<14}{'chunks':>8}{'mín':>6}{'mediana':>9}{'máx':>6}  substituídos")
    for nome in estrategias:
        try:
            chunks = gerar(nome, **parametros(args, nome))
        except NotImplementedError as erro:
            print(f"{nome:<14}  ainda não implementado. {erro}")
            continue
        tamanhos = [len(c["texto"].split()) for c in chunks]
        velhos = sum(c["status"] != "vigente" for c in chunks)
        print(f"{nome:<14}{len(chunks):>8}{min(tamanhos):>6}{statistics.median(tamanhos):>9.0f}"
              f"{max(tamanhos):>6}  {velhos}")
    return 0


def verificar_structural() -> tuple[list[tuple[bool, str]], int]:
    """Confere o structural() contra as regras do Lab 2 · Parte 2. Devolve (checagens, nº de chunks).

    Lança NotImplementedError enquanto o structural() for TODO.
    """
    chunks = gerar("structural", max_palavras=120)
    secs = secoes()
    checagens: list[tuple[bool, str]] = []

    def checar(ok: bool, mensagem: str) -> None:
        checagens.append((bool(ok), mensagem))

    checar(all(c["texto"].startswith(c["caminho"] + "\n") for c in chunks),
           "todo chunk começa pelo caminho de títulos (doc › seção) seguido de quebra de linha")
    corpos = [c["texto"][len(c["caminho"]) + 1 :] for c in chunks]
    checar(all(len(t.split()) <= 120 for t in corpos), "nenhum chunk passa de 120 palavras, sem contar o caminho")
    chaves = {(s["doc"], s["versao"], s["secao"]) for s in secs}
    checar({(c["doc"], c["versao"], c["secao"]) for c in chunks} == chaves, "toda seção da base gerou pelo menos um chunk")
    longas = [s for s in secs if len(s["texto"].split()) > 120]
    for s in longas:
        partes = [c for c in chunks if (c["doc"], c["versao"], c["secao"]) == (s["doc"], s["versao"], s["secao"])]
        checar(len(partes) >= 2, f'seção longa {s["doc"]} v{s["versao"]} · {s["secao"]} '
               f'({len(s["texto"].split())} palavras) virou {len(partes)} chunks com o mesmo título')
    checar(" ".join(corpos).split() == " ".join(s["texto"] for s in secs).split(),
           "nenhuma palavra das seções se perdeu nem se repetiu")
    return checagens, len(chunks)


def _teste(_: argparse.Namespace) -> int:
    try:
        checagens, n = verificar_structural()
    except NotImplementedError as erro:
        print(f"FALHOU  structural() ainda não implementado. {erro}")
        return 1
    for ok, mensagem in checagens:
        print(f"{'ok    ' if ok else 'FALHOU'}  {mensagem}")
    falhas = sum(not ok for ok, _ in checagens)
    print(f"\n{n} chunks de {len(secoes())} seções.", "Tudo certo." if not falhas else f"{falhas} falha(s).")
    return 1 if falhas else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Estratégias de chunking do agente v2")
    sub = parser.add_subparsers(dest="comando", required=True)
    p_resumo = sub.add_parser("resumo", help="número e tamanho dos chunks por estratégia")
    adicionar_argumentos(p_resumo)
    sub.add_parser("teste", help="confere o structural() do Lab 2 · Parte 2")
    args = parser.parse_args()
    if args.comando == "resumo":
        args.estrategia_informada = "--estrategia" in sys.argv
        return _resumo(args)
    return _teste(args)


if __name__ == "__main__":
    sys.exit(main())
