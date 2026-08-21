import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { api, ApiError } from './api';
import type { Actor } from './api';
import { Traces } from './Traces';
import { Versions } from './Versions';
import './styles.css';

type Page = 'prompt' | 'config' | 'traces';

const NAVIGATION: { page: Page; label: string; glyph: string }[] = [
  { page: 'prompt', label: 'Prompts', glyph: '▤' },
  { page: 'config', label: 'Configuration', glyph: '⚙' },
  { page: 'traces', label: 'Traces', glyph: '◈' },
];

function Brand() {
  return <div className="brand"><span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>Relay</div>;
}

function App() {
  const [actor, setActor] = useState<Actor | null>(null);
  const [accounts, setAccounts] = useState<Actor[]>([]);
  const [page, setPage] = useState<Page>('prompt');
  const [ready, setReady] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const abort = new AbortController();
    const session = api<Actor>('/session', { signal: abort.signal })
      .catch((failure: ApiError) => {
        if (failure.status === 401) return null;
        throw failure;
      });
    const demoAccounts = api<Actor[]>('/demo/accounts', { signal: abort.signal });
    Promise.all([session, demoAccounts]).then(([user, users]) => {
      setActor(user);
      setAccounts(users);
      setReady(true);
    }).catch((failure: Error) => {
      if (!abort.signal.aborted) {
        setError(failure.message);
        setReady(true);
      }
    });
    return () => abort.abort();
  }, []);

  async function signIn(account: string) {
    setSwitching(true);
    setError('');
    try {
      const user = await api<Actor>('/session', { method: 'POST', body: JSON.stringify({ account }) });
      setActor(user);
      setPage('prompt');
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setSwitching(false);
    }
  }

  if (!actor) return (
    <main className="sign-in">
      <section className="panel sign-in-card">
        <Brand />
        <h1>Choose a demo account</h1>
        <p>Open a workspace as an administrator or a read-only viewer.</p>
        {error ? <div className="feedback error" role="alert">{error}</div> : null}
        {ready ? <div className="account-list">{accounts.map((account) => (
          <button className="account-card" key={account.id} disabled={switching} onClick={() => signIn(account.id)}>
            <span className="account-main"><strong>{account.name}</strong><small>{account.workspace}</small></span>
            <span className="badge muted">{account.role === 'admin' ? 'Admin' : 'Viewer'}</span>
          </button>
        ))}</div> : <p role="status">Loading demo accounts…</p>}
      </section>
    </main>
  );

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Brand />
        <div className="nav-area">
          <p className="sidebar-label">Workspace</p>
          <nav aria-label="Workspace">
            {NAVIGATION.map((item) => (
              <button key={item.page} type="button" aria-current={page === item.page ? 'page' : undefined}
                onClick={() => setPage(item.page)}>
                <span aria-hidden="true">{item.glyph}</span>{item.label}
              </button>
            ))}
          </nav>
        </div>
        <div className="sidebar-footer">Local demo</div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div className="workspace-name">{actor.workspace}<span className="badge muted">{actor.role === 'admin' ? 'Admin' : 'Viewer'}</span></div>
          <label className="switch-account">Demo account
            <select value={actor.id} disabled={switching} onChange={(event) => signIn(event.target.value)}>
              {accounts.map((account) => <option value={account.id} key={account.id}>{account.name}</option>)}
            </select>
          </label>
        </header>
        <main>
          {error ? <div className="global-error feedback error" role="alert">{error}</div> : null}
          {page === 'traces'
            ? <Traces key={actor.id} />
            : <Versions key={actor.id + ':' + page} actor={actor} kind={page} />}
        </main>
      </div>
    </div>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
