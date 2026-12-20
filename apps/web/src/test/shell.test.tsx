import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';
import { App } from '../App';
import { setToken } from '../lib/api';
import { ThemeProvider } from '../theme/ThemeProvider';

function renderShell(path = '/projects') {
  setToken('test-token');
  return render(
    <ThemeProvider>
      <MemoryRouter
        initialEntries={[path]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

function sidebar() {
  return document.getElementById('sidebar')!;
}

beforeEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

test('mobile navigation opens as a drawer and closes on Escape', () => {
  renderShell();

  const open = screen.getByRole('button', { name: 'Open navigation' });
  expect(open).toHaveAttribute('aria-expanded', 'false');
  expect(sidebar()).not.toHaveClass('sidebar-mobile-open');

  fireEvent.click(open);

  const close = screen.getByRole('button', { name: 'Close navigation' });
  expect(close).toHaveAttribute('aria-expanded', 'true');
  expect(sidebar()).toHaveClass('sidebar-mobile-open');
  expect(document.querySelector('.sidebar-backdrop')).not.toBeNull();

  fireEvent.keyDown(document, { key: 'Escape' });

  expect(sidebar()).not.toHaveClass('sidebar-mobile-open');
  expect(document.querySelector('.sidebar-backdrop')).toBeNull();
});

test('mobile navigation closes after navigating and via the backdrop', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [],
  } as Response);
  renderShell();

  fireEvent.click(screen.getByRole('button', { name: 'Open navigation' }));
  fireEvent.click(screen.getByRole('link', { name: 'Source Control' }));

  await waitFor(() => {
    expect(sidebar()).not.toHaveClass('sidebar-mobile-open');
  });
  expect(
    await screen.findByRole('heading', { level: 1, name: 'Source Control' }),
  ).toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: 'Open navigation' }));
  expect(sidebar()).toHaveClass('sidebar-mobile-open');
  fireEvent.click(document.querySelector('.sidebar-backdrop')!);
  expect(sidebar()).not.toHaveClass('sidebar-mobile-open');
});

test('desktop sidebar collapse toggles and persists', () => {
  renderShell();

  expect(sidebar()).not.toHaveClass('sidebar-collapsed');
  fireEvent.click(screen.getByRole('button', { name: 'Collapse sidebar' }));

  expect(sidebar()).toHaveClass('sidebar-collapsed');
  expect(localStorage.getItem('forgeops.sidebar')).toBe('collapsed');
  expect(
    screen.getByRole('button', { name: 'Expand sidebar' }),
  ).toHaveAttribute('aria-expanded', 'false');

  fireEvent.click(screen.getByRole('button', { name: 'Expand sidebar' }));

  expect(sidebar()).not.toHaveClass('sidebar-collapsed');
  expect(localStorage.getItem('forgeops.sidebar')).toBe('expanded');
});

test('sidebar exposes all 20 modules', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [],
  } as Response);
  renderShell();

  const nav = await screen.findByRole('navigation', { name: 'Main navigation' });
  expect(within(nav).getAllByRole('link')).toHaveLength(20);
  expect(within(nav).getByRole('link', { name: 'Self-Service Portal' })).toBeInTheDocument();
});
