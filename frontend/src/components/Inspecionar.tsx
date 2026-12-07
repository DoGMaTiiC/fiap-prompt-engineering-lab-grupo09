import { lerFerramentas } from '../api/chat';
import type { Chamada } from '../types';

export interface Inspecao {
  bruto: unknown;
  latenciaMs: number | null;
  status: number | null; // status HTTP; null quando não houve resposta
}

function classeStatus(status: number | string): string {
  if (typeof status !== 'number') return status === 'cache' ? 'endpoint__status--cache' : 'endpoint__status--erro';
  return status < 400 ? 'endpoint__status--ok' : 'endpoint__status--erro';
}

/** Para cada ferramenta da última resposta, os endpoints da API da Quantum que ela consultou. */
function Endpoints({ ferramentas }: { ferramentas: Chamada[] }) {
  if (ferramentas.length === 0) return null;
  return (
    <section className="endpoints" aria-label="Endpoints consultados">
      <p className="endpoints__titulo">
        Endpoints consultados <span>· API Quantum Commerce /api/v1</span>
      </p>
      <ol className="endpoints__lista">
        {ferramentas.map((f, i) => (
          <li key={`${f.nome}-${i}`} className="endpoints__ferramenta">
            <span className="endpoints__nome">
              {f.nome}
              {!f.ok && <span className="endpoint__status--erro"> · erro</span>}
            </span>
            {f.endpoints.length > 0 ? (
              <ul>
                {f.endpoints.map((e, j) => (
                  <li key={j} className="endpoint">
                    <span className="endpoint__metodo">{e.metodo}</span>
                    <span className="endpoint__rota">{e.rota}</span>
                    <span className={`endpoint__status ${classeStatus(e.status)}`}>{e.status}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="endpoint endpoint--vazio">nenhuma chamada à API</p>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}

interface Props {
  aberto: boolean;
  onAlternar: () => void;
  inspecao: Inspecao | null;
}

export function Inspecionar({ aberto, onAlternar, inspecao }: Props) {
  return (
    <section className="inspecionar">
      <button
        type="button"
        className="btn btn--link"
        aria-expanded={aberto}
        aria-controls="painel-inspecionar"
        onClick={onAlternar}
      >
        {aberto ? 'Fechar inspeção' : 'Inspecionar'}
      </button>
      {aberto && (
        <div id="painel-inspecionar" className="inspecionar__painel">
          {inspecao ? (
            <>
              <p className="inspecionar__meta">
                <span>
                  Tempo de resposta: <strong>{inspecao.latenciaMs !== null ? `${inspecao.latenciaMs} ms` : '–'}</strong>
                </span>
                <span>
                  HTTP: <strong>{inspecao.status ?? 'sem resposta'}</strong>
                </span>
              </p>
              <Endpoints
                ferramentas={
                  typeof inspecao.bruto === 'object' && inspecao.bruto !== null
                    ? lerFerramentas((inspecao.bruto as Record<string, unknown>).ferramentas)
                    : []
                }
              />
              <pre className="inspecionar__json" tabIndex={0} aria-label="JSON bruto da última resposta">
                {typeof inspecao.bruto === 'string' ? inspecao.bruto : JSON.stringify(inspecao.bruto, null, 2)}
              </pre>
            </>
          ) : (
            <p className="inspecionar__meta">Nenhuma resposta ainda. Envie uma mensagem.</p>
          )}
        </div>
      )}
    </section>
  );
}
