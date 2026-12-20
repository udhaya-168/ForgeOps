import { useEffect, useState } from 'react';
import { Card, Spinner } from '../components/ui/primitives';
import { useNavigate } from 'react-router-dom';
import { PageHeader } from '../components/ui/PageHeader';
import { getToken, setToken } from '../lib/api';

export function LoginPage() {
  const navigate = useNavigate();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // If we already have a token, go to the dashboard. Expired tokens are
    // cleared centrally when an API request returns 401.
    if (getToken()) {
      navigate('/dashboard', { replace: true });
    }
  }, [navigate]);

  const handleLogin = async () => {
    setError(null);
    setLoading(true);

    try {
      const response = await fetch('/api/v1/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
        credentials: 'same-origin',
      });

      if (response.status === 401) {
        setError('Invalid username or password');
        return;
      }

      if (response.status === 429) {
        setError('Too many attempts. Try again later.');
        return;
      }

      if (!response.ok) throw new Error('Network error');

      const data = await response.json();
      setToken(data.access_token);
      navigate('/dashboard', { replace: true });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <Spinner label="Logging in…"/>;

  return (
    <div className="page">
      <PageHeader
        title="Sign in"
        description="Enter your ForgeOps credentials"
      />

      <Card>
        <form
          onSubmit={e => {
            e.preventDefault();
            handleLogin();
          }}
        >
          <div className="card-body">
            <div className="mb-3">
              <label htmlFor="username" className="form-label">
                Username
              </label>
              <input
                id="username"
                type="text"
                autoComplete="username"
                className="form-control"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
              />
            </div>

            <div className="mb-3">
              <label htmlFor="password" className="form-label">
                Password
              </label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                className="form-control"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            {error && (
              <div className="mb-3 text-danger small">
                {error}
              </div>
            )}

            <div className="card-actions">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? 'Signing in…' : 'Sign in'}
              </button>
            </div>
          </div>
        </form>
      </Card>

      <div className="card-footer">
        <p className="muted">
          Use your ForgeOps account. Contact an administrator if you need access.
        </p>
      </div>
    </div>
  );
}
