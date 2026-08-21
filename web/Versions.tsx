import { useEffect, useState } from 'react';
import { api, ApiError, timeLabel } from './api';
import type { Actor, Content, Kind, Version } from './api';

const LABELS = {
  prompt: {
    title: 'Prompt library',
    summary: 'Manage the instructions your assistant uses in this workspace.',
    card: 'System prompt',
    submit: 'Publish prompt',
  },
  config: {
    title: 'Deployment configuration',
    summary: 'Adjust model settings and keep a record of each deployment change.',
    card: 'Runtime settings',
    submit: 'Save configuration',
  },
};

export function Versions({ kind, actor }: { kind: Kind; actor: Actor }) {
  const [versions, setVersions] = useState<Version[]>([]);
  const [draft, setDraft] = useState<Content>({});
  const [selected, setSelected] = useState<number | null>(null);
  const [reload, setReload] = useState(0);
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState<ApiError | null>(null);
  const active = versions[0];
  const historical = selected !== null ? versions.find((item) => item.number === selected) : undefined;
  const labels = LABELS[kind];
  const canEdit = actor.role === 'admin';
  const content = historical?.content ?? draft;
  const changed = active && Object.keys(draft).some((key) => draft[key] !== active.content[key]);

  useEffect(() => {
    const abort = new AbortController();
    api<{ versions: Version[] }>('/versions/' + kind, { signal: abort.signal })
      .then(({ versions: data }) => {
        setVersions(data);
        setDraft(data[0]?.content ?? {});
        setSelected(null);
        setError(null);
      })
      .catch((failure: ApiError) => {
        if (!abort.signal.aborted) setError(failure);
      });
    return () => abort.abort();
  }, [kind, reload]);

  async function publish() {
    if (!active) return;
    setPending(true);
    setError(null);
    setNotice('');
    try {
      const version = await api<Version>(
        '/versions/' + kind + (historical ? '/rollback' : ''),
        {
          method: historical ? 'POST' : 'PUT',
          body: JSON.stringify({
            expected_version: active.number,
            ...(historical ? { version: historical.number } : draft),
          }),
        },
      );
      setVersions((previous) => [version, ...previous]);
      setDraft(version.content);
      setSelected(null);
      setNotice(historical
        ? 'Version ' + historical.number + ' was restored as version ' + version.number + '.'
        : 'Version ' + version.number + ' is now active.');
    } catch (failure) {
      setError(failure as ApiError);
    } finally {
      setPending(false);
    }
  }

  function change(key: string, value: string | number) {
    setDraft((previous) => ({ ...previous, [key]: value }));
    setNotice('');
  }

  return (
    <div className="page">
      <div className="page-heading">
        <div><h1>{labels.title}</h1><p>{labels.summary}</p></div>
        {canEdit && active && !historical ? (
          <button className="primary" disabled={!changed || pending} onClick={publish}>
            {pending ? 'Saving…' : labels.submit}
          </button>
        ) : null}
      </div>
      {error && (
        <div className="feedback error" role="alert">
          <span>{error.message}</span>
          {error.status === 409 || !active ? (
            <button className="secondary" onClick={() => setReload((value) => value + 1)}>
              Reload current version
            </button>
          ) : null}
        </div>
      )}
      {notice ? <div className="feedback success" role="status">{notice}</div> : null}
      {!active ? (!error ? <div className="panel loading" role="status">Loading versions…</div> : null) : (
        <div className="work-area">
          <section className="panel editor">
            <div className="panel-header">
              <div><h2>{labels.card}</h2><p>Edited by {historical?.actor ?? active.actor}</p></div>
              <span className={'badge ' + (historical ? 'muted' : 'active')}>
                {historical ? 'Version ' + historical.number : 'Active · v' + active.number}
              </span>
            </div>
            {kind === 'prompt' ? (
              <div className="editor-content">
                <label htmlFor="prompt-body">Assistant instructions</label>
                <textarea
                  id="prompt-body"
                  value={String(content.body ?? '')}
                  maxLength={10_000}
                  readOnly={!canEdit || Boolean(historical)}
                  onChange={(event) => change('body', event.target.value)}
                />
                <div className="editor-meta">
                  <span>{historical || !canEdit ? 'Read only' : changed ? 'Unsaved changes' : 'All changes published'}</span>
                  <span>{String(content.body ?? '').length.toLocaleString()} characters</span>
                </div>
              </div>
            ) : (
              <Configuration content={content} disabled={!canEdit || Boolean(historical)} onChange={change} />
            )}
            {historical && canEdit ? (
              <div className="editor-footer">
                <button className="secondary" onClick={() => setSelected(null)}>Back to active version</button>
                <button className="primary" onClick={publish} disabled={pending}>Restore version {historical.number}</button>
              </div>
            ) : null}
          </section>
          <section className="panel history">
            <div className="panel-header"><div><h2>Version history</h2><p>Review changes and restore earlier versions.</p></div></div>
            <div className="version-list">
              {versions.map((version) => (
                <button
                  key={version.number}
                  className="version-item"
                  aria-pressed={(selected ?? active.number) === version.number}
                  onClick={() => setSelected(version.number === active.number ? null : version.number)}
                >
                  <span className="version-icon" aria-hidden="true">v{version.number}</span>
                  <span className="version-details">
                    <strong>{version.restored_from ? 'Restored v' + version.restored_from : 'Version ' + version.number}</strong>
                    <span>{timeLabel(version.changed_at)}</span>
                  </span>
                  {version.number === active.number ? <span className="badge active">Active</span> : null}
                </button>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

function Configuration(
  { content, disabled, onChange }: {
    content: Content; disabled: boolean; onChange: (key: string, value: string | number) => void;
  },
) {
  return (
    <fieldset className="config-fields" disabled={disabled}>
      <label>Model
        <select value={String(content.model)} onChange={(event) => onChange('model', event.target.value)}>
          <option value="relay-small">Relay Small</option>
          <option value="relay-large">Relay Large</option>
        </select>
      </label>
      <label>Temperature
        <input type="number" min="0" max="1" step="0.1" value={String(content.temperature)}
          onChange={(event) => onChange('temperature', Number(event.target.value))} />
      </label>
      <label>Maximum output tokens
        <input type="number" min="1" max="4096" value={String(content.max_tokens)}
          onChange={(event) => onChange('max_tokens', Number(event.target.value))} />
      </label>
      <label>Timeout (ms)
        <input type="number" min="100" max="60000" step="100" value={String(content.timeout_ms)}
          onChange={(event) => onChange('timeout_ms', Number(event.target.value))} />
      </label>
    </fieldset>
  );
}
