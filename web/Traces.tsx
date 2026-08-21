import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { api, durationLabel, timeLabel } from './api';
import type { TraceDetail, TraceStatus, TraceSummary } from './api';

export function Traces() {
  const [traces, setTraces] = useState<TraceSummary[] | null>(null);
  const [filter, setFilter] = useState<TraceStatus | ''>('');
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState('');
  const [detail, setDetail] = useState<TraceDetail | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const abort = new AbortController();
    const params = new URLSearchParams();
    if (filter) params.set('status', filter);
    if (query) params.set('q', query);
    api<{ traces: TraceSummary[] }>('/traces?' + params, { signal: abort.signal })
      .then(({ traces: results }) => setTraces(results))
      .catch((failure: Error) => {
        if (!abort.signal.aborted) setError(failure.message);
      });
    return () => abort.abort();
  }, [filter, query]);

  useEffect(() => {
    if (!selected) return;
    const abort = new AbortController();
    api<TraceDetail>('/traces/' + selected, { signal: abort.signal })
      .then(setDetail)
      .catch((failure: Error) => {
        if (!abort.signal.aborted) setError(failure.message);
      });
    return () => abort.abort();
  }, [selected]);

  function searchTraces(event: FormEvent) {
    event.preventDefault();
    const normalized = search.trim();
    if (normalized === query) return;
    setError('');
    setTraces(null);
    setQuery(normalized);
  }

  function openTrace(id: string) {
    if (id === selected) return;
    setError('');
    setDetail(null);
    setSelected(id);
  }

  return (
    <div className="page">
      <div className="page-heading"><div>
        <h1>Trace explorer</h1><p>Inspect execution status, timing, and related spans.</p>
      </div></div>
      {error ? <div className="feedback error" role="alert">{error}</div> : null}
      <section className="panel">
        <div className="panel-header"><div><h2>Workspace traces</h2><p>OpenTelemetry sample export</p></div></div>
        <form className="trace-filters" onSubmit={searchTraces}>
          <label>Search traces
            <input type="search" value={search} onChange={(event) => setSearch(event.target.value)}
              placeholder="Operation or trace ID" maxLength={100} />
          </label>
          <label>Status
            <select value={filter} onChange={(event) => {
              setError('');
              setTraces(null);
              setFilter(event.target.value as TraceStatus | '');
            }}>
              <option value="">All statuses</option><option value="ok">Succeeded</option><option value="error">Failed</option>
            </select>
          </label>
          <button className="secondary">Search</button>
        </form>
        <div className="table-scroll">
          <table>
            <thead><tr><th scope="col">Operation</th><th scope="col">Status</th><th scope="col">Duration</th><th scope="col">Started</th><th scope="col">Spans</th></tr></thead>
            <tbody>{traces?.map((trace) => (
              <tr key={trace.id}>
                <th scope="row"><button className="text-button" onClick={() => openTrace(trace.id)}>{trace.name}</button></th>
                <td><span className={'badge ' + (trace.status === 'ok' ? 'active' : 'failed')}>{trace.status === 'ok' ? 'Succeeded' : 'Failed'}</span></td>
                <td>{durationLabel(trace.duration_ms)}</td><td>{timeLabel(trace.started_at)}</td><td>{trace.span_count}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        {!traces ? <p className="loading" role="status">Loading traces…</p> : traces.length === 0 ? <p className="loading">No traces match these filters.</p> : null}
      </section>
      {detail ? (
        <section className="panel trace-detail" aria-label="Selected trace">
          <div className="panel-header">
            <div><h2>{detail.name}</h2><p className="trace-id">{detail.id}</p></div>
            <button className="secondary" onClick={() => { setDetail(null); setSelected(''); }}>Close trace</button>
          </div>
          <div className="waterfall">
            {detail.spans.map((span) => (
              <div key={span.id} className="span-row">
                <details>
                  <summary>{span.name}</summary>
                  <p>{span.parent_id ? 'Parent span ' + span.parent_id : 'Root span'}</p>
                  {Object.entries(span.attributes).map(([key, value]) => <p key={key}>{key} · {String(value)}</p>)}
                </details>
                <div className="span-track" aria-label={durationLabel(span.duration_ms)}>
                  <div className={'span-fill ' + span.status} style={{
                    left: (100 * span.start_ms / detail.duration_ms) + '%',
                    width: (100 * span.duration_ms / detail.duration_ms) + '%',
                  }} />
                </div>
                <span>{durationLabel(span.duration_ms)}</span>
              </div>
            ))}
          </div>
        </section>
      ) : selected ? <p role="status">Loading selected trace…</p> : null}
    </div>
  );
}
