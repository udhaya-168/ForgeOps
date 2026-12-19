import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, EmptyState, Spinner, StatusBadge, Button } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';
import { apiGet, type ApiError } from '../lib/api';

type LogEntry = {
  ts: string;
  line: string;
  job?: string;
  container?: string;
  level?: string;
};

function toneForLevel(level?: string) {
  const l = (level || '').toLowerCase();
  if (l === 'error' || l === 'critical' || l === 'fatal') return 'error' as const;
  if (l === 'warn' || l === 'warning') return 'warning' as const;
  if (l === 'info') return 'info' as const;
  return 'neutral' as const;
}

function fmtTs(ts: string) {
  // Loki nanosecond timestamp
  const ms = Number(ts) / 1_000_000;
  if (!Number.isFinite(ms)) return ts;
  return new Date(ms).toLocaleString();
}

export function LogsPage() {
  const navigate = useNavigate();
  const [entries, setEntries] = useState<LogEntry[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('{job=~".+"}');
  const [limit, setLimit] = useState(100);

  const load = async (q = query, lim = limit) => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ query: q, limit: String(lim) });
      const data = await apiGet<LogEntry[]>(`/api/v1/logs/query?${params.toString()}`);
      setEntries(data);
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) { navigate('/login', { replace: true }); return; }
      setError(err.message || 'Failed to load logs');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);

  return (
    <div className="page">
      <PageHeader
        title="Logs"
        description="Recent Loki logs (last 1 hour). Read-only query."
        actions={<Button variant="secondary" onClick={() => load()}>Refresh</Button>}
      />

      <Card title="Query" subtitle="LogQL selector passed to Loki (bounded to last 1h, max 200 lines)">
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <input
            aria-label="LogQL query"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            style={{ flex: 1, minWidth: 260, padding: '8px 10px', border: '1px solid var(--border)', borderRadius: 6, background: 'var(--bg-input)', color: 'var(--text)' }}
          />
          <select
            aria-label="Limit"
            value={limit}
            onChange={(e) => setLimit(Number(e.target.value))}
            style={{ padding: '8px 10px', border: '1px solid var(--border)', borderRadius: 6, background: 'var(--bg-input)', color: 'var(--text)' }}
          >
            {[50, 100, 200].map((n) => <option key={n} value={n}>{n} lines</option>)}
          </select>
          <Button variant="primary" onClick={() => load()}>Run</Button>
        </div>
      </Card>

      <Card title="Log entries" subtitle="Source: Loki /loki/api/v1/query_range">
        {loading && <Spinner label="Loading logs…" />}
        {!loading && error && <div className="error-state" role="alert"><p>{error}</p></div>}
        {!loading && !error && entries && entries.length === 0 && (
          <EmptyState title="No logs found" description="No log lines matched this query in the last hour." />
        )}
        {!loading && !error && entries && entries.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Time</th><th>Container</th><th>Level</th><th>Line</th></tr></thead>
              <tbody>
                {entries.map((e, i) => (
                  <tr key={`${e.ts}-${i}`}>
                    <td style={{ whiteSpace: 'nowrap' }}>{fmtTs(e.ts)}</td>
                    <td>{e.container || e.job || '—'}</td>
                    <td><StatusBadge tone={toneForLevel(e.level)}>{e.level || 'unknown'}</StatusBadge></td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: 12, whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>{e.line}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
