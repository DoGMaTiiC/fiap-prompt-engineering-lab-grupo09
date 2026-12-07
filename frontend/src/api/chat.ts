// Toda chamada HTTP do front fica neste arquivo.
// O front fala SÓ com o backend: nenhuma chave, LLM ou API da Quantum é chamada daqui.

import type { Chamada, ChatRequest, ChatResponse, Endpoint, Fonte, HealthResponse, Intent } from '../types';

export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '');

const TIMEOUT_CHAT_MS = 60_000;
const TIMEOUT_HEALTH_MS = 4_000;

const INTENTS: Intent[] = ['pedido', 'politica', 'cupom', 'ambos', 'recusa', 'outros', 'desconhecida'];

/** O backend não respondeu: está fora do ar, a URL está errada ou o CORS bloqueou. */
export class ErroConexao extends Error {
  constructor(public readonly url: string) {
    super(`Não foi possível falar com o backend em ${url}. Ele está rodando?`);
    this.name = 'ErroConexao';
  }
}

/** O backend respondeu com 4xx ou 5xx. */
export class ErroHttp extends Error {
  constructor(
    public readonly status: number,
    public readonly statusText: string,
    public readonly corpo: string,
  ) {
    super(`O backend respondeu com erro HTTP ${status}${statusText ? ` ${statusText}` : ''}.`);
    this.name = 'ErroHttp';
  }
}

/** O backend demorou demais para responder. */
export class ErroTimeout extends Error {
  constructor(public readonly ms: number) {
    super(`O backend não respondeu em ${Math.round(ms / 1000)} s.`);
    this.name = 'ErroTimeout';
  }
}

/** A resposta chegou, mas não segue o contrato ChatResponse. */
export class ErroContrato extends Error {
  constructor(motivo: string) {
    super(`A resposta do backend está fora do contrato: ${motivo}.`);
    this.name = 'ErroContrato';
  }
}

export interface ResultadoChat {
  resposta: ChatResponse;
  bruto: unknown; // JSON exatamente como chegou, para o painel Inspecionar
  latenciaMs: number;
}

const ehObjeto = (x: unknown): x is Record<string, unknown> => typeof x === 'object' && x !== null;

/** Lê o campo "ferramentas" da resposta, tolerando campos ausentes. Usado também pelo painel Inspecionar. */
export function lerFerramentas(bruto: unknown): Chamada[] {
  if (!Array.isArray(bruto)) return [];
  return bruto.filter(ehObjeto).map((c) => ({
    nome: String(c.nome ?? ''),
    argumentos: ehObjeto(c.argumentos) ? c.argumentos : {},
    ok: c.ok === true,
    endpoints: Array.isArray(c.endpoints)
      ? c.endpoints.filter(ehObjeto).map(
          (e): Endpoint => ({
            metodo: String(e.metodo ?? ''),
            rota: String(e.rota ?? ''),
            status: typeof e.status === 'number' ? e.status : String(e.status ?? ''),
          }),
        )
      : [],
  }));
}

function validarContrato(dados: unknown): ChatResponse {
  if (typeof dados !== 'object' || dados === null) throw new ErroContrato('o corpo não é um objeto JSON');
  const d = dados as Record<string, unknown>;
  if (typeof d.answer !== 'string') throw new ErroContrato('"answer" deve ser string');

  const sources: Fonte[] = Array.isArray(d.sources)
    ? d.sources
        .filter((s): s is Record<string, unknown> => typeof s === 'object' && s !== null)
        .map((s) => ({ doc: String(s.doc ?? ''), secao: String(s.secao ?? ''), score: Number(s.score) }))
    : [];

  const ferramentas = lerFerramentas(d.ferramentas);

  const intent = INTENTS.includes(d.intent as Intent) ? (d.intent as Intent) : 'desconhecida';
  return { answer: d.answer, sources, needs_human: d.needs_human === true, intent, ferramentas };
}

export async function enviarMensagem(sessionId: string, message: string): Promise<ResultadoChat> {
  const url = `${API_URL}/api/chat`;
  const corpo: ChatRequest = { session_id: sessionId, message };
  const controle = new AbortController();
  const timer = setTimeout(() => controle.abort(), TIMEOUT_CHAT_MS);
  const inicio = performance.now();

  let resp: Response;
  try {
    resp = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(corpo),
      signal: controle.signal,
    });
  } catch (erro) {
    if (controle.signal.aborted) {
      console.error(`[quantum-front] Timeout de ${TIMEOUT_CHAT_MS} ms em POST ${url}`, erro);
      throw new ErroTimeout(TIMEOUT_CHAT_MS);
    }
    console.error(`[quantum-front] Falha de conexão em POST ${url}. O backend está no ar? O CORS libera este front?`, erro);
    throw new ErroConexao(API_URL);
  } finally {
    clearTimeout(timer);
  }

  const texto = await resp.text();
  const latenciaMs = Math.round(performance.now() - inicio);

  if (!resp.ok) {
    console.error(`[quantum-front] HTTP ${resp.status} em POST ${url}`, texto);
    throw new ErroHttp(resp.status, resp.statusText, texto);
  }

  let bruto: unknown;
  try {
    bruto = JSON.parse(texto);
  } catch {
    console.error(`[quantum-front] Resposta não é JSON em POST ${url}`, texto);
    throw new ErroContrato('o corpo não é JSON');
  }
  return { resposta: validarContrato(bruto), bruto, latenciaMs };
}

export async function checarSaude(): Promise<boolean> {
  try {
    const resp = await fetch(`${API_URL}/health`, { signal: AbortSignal.timeout(TIMEOUT_HEALTH_MS) });
    if (!resp.ok) return false;
    const dados = (await resp.json()) as HealthResponse;
    return dados.status === 'ok';
  } catch {
    return false;
  }
}
