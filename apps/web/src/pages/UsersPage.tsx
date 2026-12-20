import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { ConfirmDialog, Modal } from '../components/ui/Modal';
import { PageHeader } from '../components/ui/PageHeader';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Spinner,
  StatusBadge,
} from '../components/ui/primitives';
import { apiGet, apiPatch, apiPost, type ApiError } from '../lib/api';

type Role = 'admin' | 'developer' | 'viewer';

type User = {
  id: number;
  username: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
};

const ROLES: Role[] = ['admin', 'developer', 'viewer'];

function formatDate(value: string | null): string {
  if (!value) return 'Never';
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

function sortUsers(users: User[]): User[] {
  return [...users].sort((a, b) =>
    a.username.toLowerCase().localeCompare(b.username.toLowerCase()),
  );
}

export function UsersPage() {
  const navigate = useNavigate();
  const [users, setUsers] = useState<User[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyUserId, setBusyUserId] = useState<number | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<Role>('viewer');
  const [active, setActive] = useState(true);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  const [resetUser, setResetUser] = useState<User | null>(null);
  const [newPassword, setNewPassword] = useState('');
  const [resetting, setResetting] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);

  const [deactivateUser, setDeactivateUser] = useState<User | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<User[]>('/api/v1/users');
      setUsers(sortUsers(data));
    } catch (e) {
      const err = e as ApiError;
      if (err.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setError(err.message || 'Failed to load users');
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleActionError = (e: unknown, fallback: string): string => {
    const err = e as ApiError;
    if (err.status === 401) {
      navigate('/login', { replace: true });
      return '';
    }
    return err.message || fallback;
  };

  const patchUser = async (
    user: User,
    payload: { role?: Role; is_active?: boolean },
    successMessage: string,
  ): Promise<boolean> => {
    setBusyUserId(user.id);
    setActionError(null);
    setNotice(null);
    try {
      const updated = await apiPatch<User>(`/api/v1/users/${user.id}`, payload);
      setUsers((current) =>
        current
          ? sortUsers(current.map((item) => (item.id === updated.id ? updated : item)))
          : [updated],
      );
      setNotice(successMessage);
      return true;
    } catch (e) {
      setActionError(handleActionError(e, 'Failed to update user'));
      return false;
    } finally {
      setBusyUserId(null);
    }
  };

  const openCreate = () => {
    setUsername('');
    setPassword('');
    setRole('viewer');
    setActive(true);
    setCreateError(null);
    setCreateOpen(true);
  };

  const closeCreate = () => {
    if (creating) return;
    setCreateOpen(false);
    setCreateError(null);
  };

  const createUser = async () => {
    if (creating) return;
    setCreating(true);
    setCreateError(null);
    setActionError(null);
    setNotice(null);
    try {
      const created = await apiPost<User>('/api/v1/users', {
        username: username.trim(),
        password,
        role,
        is_active: active,
      });
      setUsers((current) =>
        sortUsers(current ? [...current, created] : [created]),
      );
      setNotice(`Created user ${created.username}`);
      setCreateOpen(false);
      setPassword('');
    } catch (e) {
      setCreateError(handleActionError(e, 'Failed to create user'));
    } finally {
      setCreating(false);
    }
  };

  const openReset = (user: User) => {
    setResetUser(user);
    setNewPassword('');
    setResetError(null);
  };

  const closeReset = () => {
    if (resetting) return;
    setResetUser(null);
    setNewPassword('');
    setResetError(null);
  };

  const resetPassword = async (event?: FormEvent) => {
    event?.preventDefault();
    if (!resetUser || resetting) return;
    setResetting(true);
    setResetError(null);
    try {
      const updated = await apiPatch<User>(`/api/v1/users/${resetUser.id}`, {
        password: newPassword,
      });
      setUsers((current) =>
        current
          ? sortUsers(current.map((item) => (item.id === updated.id ? updated : item)))
          : [updated],
      );
      setNotice(`Password reset for ${resetUser.username}`);
      setResetUser(null);
      setNewPassword('');
    } catch (e) {
      setResetError(handleActionError(e, 'Failed to reset password'));
    } finally {
      setResetting(false);
    }
  };

  const handleRoleChange = async (user: User, nextRole: Role) => {
    if (nextRole === user.role) return;
    await patchUser(
      user,
      { role: nextRole },
      `${user.username} role changed to ${nextRole}`,
    );
  };

  const confirmDeactivate = async () => {
    if (!deactivateUser) return;
    const target = deactivateUser;
    const ok = await patchUser(
      target,
      { is_active: false },
      `Deactivated user ${target.username}`,
    );
    if (ok) setDeactivateUser(null);
  };

  return (
    <div className="page">
      <PageHeader
        title="User Management"
        description="Local accounts, roles, and access status."
        actions={
          <>
            <Button variant="secondary" onClick={load}>
              Refresh
            </Button>
            <Button variant="primary" onClick={openCreate}>
              Create user
            </Button>
          </>
        }
      />

      {notice && (
        <div className="notice notice-success" role="status">
          {notice}
        </div>
      )}
      {actionError && (
        <div className="notice notice-error" role="alert">
          {actionError}
        </div>
      )}

      <Card title="Users" subtitle="Source: Platform API /api/v1/users">
        {loading && <Spinner label="Loading users…" />}
        {!loading && error && <ErrorState description={error} onRetry={load} />}
        {!loading && !error && users && users.length === 0 && (
          <EmptyState
            title="No users"
            description="No local accounts were returned by the platform API."
          />
        )}
        {!loading && !error && users && users.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Username</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Last login</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => {
                  const busy = busyUserId === user.id;
                  return (
                    <tr key={user.id}>
                      <td>
                        <strong>{user.username}</strong>
                      </td>
                      <td>
                        <select
                          className="form-control form-control-sm"
                          aria-label={`Role for ${user.username}`}
                          value={user.role}
                          disabled={busy}
                          onChange={(event) =>
                            void handleRoleChange(user, event.target.value as Role)
                          }
                        >
                          {ROLES.map((value) => (
                            <option key={value} value={value}>
                              {value}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td>
                        <StatusBadge tone={user.is_active ? 'success' : 'error'}>
                          {user.is_active ? 'active' : 'inactive'}
                        </StatusBadge>
                      </td>
                      <td>{formatDate(user.created_at)}</td>
                      <td>{formatDate(user.last_login_at)}</td>
                      <td>
                        <div className="row-actions">
                          {user.is_active ? (
                            <Button
                              variant="secondary"
                              disabled={busy}
                              onClick={() => setDeactivateUser(user)}
                            >
                              Deactivate
                            </Button>
                          ) : (
                            <Button
                              variant="secondary"
                              disabled={busy}
                              onClick={() =>
                                void patchUser(
                                  user,
                                  { is_active: true },
                                  `Activated user ${user.username}`,
                                )
                              }
                            >
                              Activate
                            </Button>
                          )}
                          <Button
                            variant="ghost"
                            disabled={busy}
                            onClick={() => openReset(user)}
                          >
                            Reset password
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={createOpen}
        title="Create user"
        onClose={closeCreate}
        footer={
          <>
            <Button variant="ghost" onClick={closeCreate} disabled={creating}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={() => void createUser()}
              disabled={creating}
            >
              {creating ? 'Creating…' : 'Create user'}
            </Button>
          </>
        }
      >
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void createUser();
          }}
        >
          {createError && (
            <div className="form-error" role="alert">
              {createError}
            </div>
          )}
          <div className="mb-3">
            <label htmlFor="new-username" className="form-label">
              Username
            </label>
            <input
              id="new-username"
              className="form-control"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              minLength={3}
              maxLength={64}
              pattern="[A-Za-z0-9][A-Za-z0-9._-]*"
              autoComplete="off"
              required
            />
            <p className="form-hint">
              3–64 characters: letters, numbers, dot, dash, underscore.
            </p>
          </div>
          <div className="mb-3">
            <label htmlFor="new-password" className="form-label">
              Temporary password
            </label>
            <input
              id="new-password"
              type="password"
              className="form-control"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              minLength={12}
              maxLength={256}
              autoComplete="new-password"
              required
            />
            <p className="form-hint">At least 12 characters.</p>
          </div>
          <div className="mb-3">
            <label htmlFor="new-role" className="form-label">
              Role
            </label>
            <select
              id="new-role"
              className="form-control"
              value={role}
              onChange={(event) => setRole(event.target.value as Role)}
            >
              {ROLES.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </div>
          <label className="form-check">
            <input
              type="checkbox"
              checked={active}
              onChange={(event) => setActive(event.target.checked)}
            />
            Active account
          </label>
        </form>
      </Modal>

      <Modal
        open={resetUser !== null}
        title={resetUser ? `Reset password for ${resetUser.username}` : 'Reset password'}
        onClose={closeReset}
        footer={
          <>
            <Button variant="ghost" onClick={closeReset} disabled={resetting}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={() => void resetPassword()}
              disabled={resetting}
            >
              {resetting ? 'Updating…' : 'Reset password'}
            </Button>
          </>
        }
      >
        <form onSubmit={(event) => void resetPassword(event)}>
          {resetError && (
            <div className="form-error" role="alert">
              {resetError}
            </div>
          )}
          <div className="mb-3">
            <label htmlFor="reset-password" className="form-label">
              New password
            </label>
            <input
              id="reset-password"
              type="password"
              className="form-control"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              minLength={12}
              maxLength={256}
              autoComplete="new-password"
              required
            />
            <p className="form-hint">At least 12 characters.</p>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={deactivateUser !== null}
        title="Deactivate user"
        message={
          deactivateUser
            ? `Deactivate ${deactivateUser.username}? They will lose access immediately.`
            : ''
        }
        confirmLabel="Deactivate"
        destructive
        onConfirm={() => void confirmDeactivate()}
        onCancel={() => setDeactivateUser(null)}
      />
    </div>
  );
}
