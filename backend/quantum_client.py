"""Cliente das APIs da Quantum Commerce.

Documentação da API: Swagger em https://tool-automation-fiap-production.up.railway.app/docs
(resumo na seção 5 do README do repositório).

Modos (QUANTUM_API_MODE no .env):
  - mock: lê mock_data/pedidos.json, envios.json e produtos.json. Já funciona.
  - real: chama a API da Quantum com httpx. É exercício do Lab 1 · Parte 3.

Os JSONs de mock são cópias de respostas reais da API, com os mesmos campos. O que funciona
no modo mock funciona igual no modo real.

Teste no terminal:
    python quantum_client.py pedido ORD-2026-10005
    python quantum_client.py envio ORD-2026-10005
    python quantum_client.py produto buds
"""

import json
import sys
from pathlib import Path

import httpx

import config

MOCK_DIR = Path(__file__).resolve().parent / "mock_data"

# No modo mock, este pedido simula uma falha de rede/servidor da API.
NUMERO_ERRO_SIMULADO = "ORD-2026-99999"

TIMEOUT_S = 5.0


class PedidoNaoEncontrado(LookupError):
    """O número de pedido não existe na Quantum Commerce (API responde 404 "Order not found")."""


class EnvioNaoEncontrado(LookupError):
    """O pedido existe, mas ainda não tem envio (API responde 404 "Shipment not found")."""


# ---------------------------------------------------------------- mock


def _ler_mock(nome: str) -> dict:
    with open(MOCK_DIR / nome, encoding="utf-8") as f:
        return json.load(f)


def _simular_falha(numero: str) -> None:
    if numero == NUMERO_ERRO_SIMULADO:
        raise httpx.HTTPError(f"[mock] Falha simulada ao consultar o pedido {numero}")


def _consultar_pedido_mock(numero: str) -> dict:
    _simular_falha(numero)
    for pedido in _ler_mock("pedidos.json")["pedidos"]:
        if pedido["id"] == numero:
            return pedido
    raise PedidoNaoEncontrado(f"Pedido {numero} não encontrado")


def _consultar_envio_mock(numero: str) -> dict:
    _consultar_pedido_mock(numero)  # mesmo comportamento da API: pedido inexistente dá 404 antes
    for envio in _ler_mock("envios.json")["envios"]:
        if envio["order_id"] == numero:
            return envio
    raise EnvioNaoEncontrado(f"Pedido {numero} ainda não tem envio")


def _buscar_produto_mock(termo: str) -> list[dict]:
    termo = termo.lower().strip()
    return [p for p in _ler_mock("produtos.json")["produtos"] if termo in p["name"].lower()]


# ---------------------------------------------------------------- real


def _cabecalhos() -> dict:
    # A API não tem autenticação. O X-Lab-Group identifica o grupo nos logs de auditoria.
    return {"X-Lab-Group": config.QUANTUM_LAB_GROUP}


def _detalhe_404(resp: httpx.Response) -> str:
    try:
        return str(resp.json().get("detail", ""))
    except ValueError:
        return ""


def _consultar_pedido_real(numero: str) -> dict:
    resp = httpx.get(
        f"{config.QUANTUM_API_URL}/orders/{numero}", headers=_cabecalhos(), timeout=TIMEOUT_S
    )
    if resp.status_code == 404:
        raise PedidoNaoEncontrado(f"Pedido {numero} não encontrado")
    resp.raise_for_status()
    return resp.json()


def _consultar_envio_real(numero: str) -> dict:
    resp = httpx.get(
        f"{config.QUANTUM_API_URL}/orders/{numero}/shipment",
        headers=_cabecalhos(),
        timeout=TIMEOUT_S,
    )
    if resp.status_code == 404:
        # A API usa 404 nos dois casos; o "detail" diferencia pedido inexistente de pedido sem envio.
        if "order" in _detalhe_404(resp).lower():
            raise PedidoNaoEncontrado(f"Pedido {numero} não encontrado")
        raise EnvioNaoEncontrado(f"Pedido {numero} ainda não tem envio")
    resp.raise_for_status()
    return resp.json()


def _buscar_produto_real(termo: str) -> list[dict]:
    resp = httpx.get(
        f"{config.QUANTUM_API_URL}/products/search",
        params={"q": termo},
        headers=_cabecalhos(),
        timeout=TIMEOUT_S,
    )
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------- interface pública


def consultar_pedido(numero: str) -> dict:
    """Dados do pedido: id, customer_id, status, created_at, total, currency e items[].

    Lança PedidoNaoEncontrado ou httpx.HTTPError.
    """
    if config.QUANTUM_API_MODE == "mock":
        return _consultar_pedido_mock(numero)
    return _consultar_pedido_real(numero)


def consultar_envio(numero: str) -> dict:
    """Rastreio do pedido: carrier, status, tracking_code, estimated_delivery e events[].

    Lança PedidoNaoEncontrado, EnvioNaoEncontrado ou httpx.HTTPError.
    """
    if config.QUANTUM_API_MODE == "mock":
        return _consultar_envio_mock(numero)
    return _consultar_envio_real(numero)


def buscar_produto(termo: str) -> list[dict]:
    """Produtos cujo nome contém o termo (sem diferenciar maiúsculas)."""
    if config.QUANTUM_API_MODE == "mock":
        return _buscar_produto_mock(termo)
    return _buscar_produto_real(termo)


if __name__ == "__main__":
    comandos = {"pedido": consultar_pedido, "envio": consultar_envio, "produto": buscar_produto}
    if len(sys.argv) != 3 or sys.argv[1] not in comandos:
        print(
            "Uso: python quantum_client.py pedido ORD-2026-10005\n"
            "     python quantum_client.py envio ORD-2026-10005\n"
            '     python quantum_client.py produto "buds"'
        )
        sys.exit(2)
    print(f"[modo {config.QUANTUM_API_MODE}]")
    try:
        resultado = comandos[sys.argv[1]](sys.argv[2])
    except (LookupError, httpx.HTTPError, NotImplementedError) as erro:
        print(f"{type(erro).__name__}: {erro}")
        sys.exit(1)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
