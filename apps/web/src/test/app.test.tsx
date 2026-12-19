import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { App } from '../App';
import { ThemeProvider } from '../theme/ThemeProvider';

function renderApp(initial: string) {
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[initial]}>
        <App />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
});

test('redirects / to the dashboard and renders the shell', () => {
  renderApp('/');

  expect(screen.getByRole('heading', { name: 'Dashboard' })).toBeInTheDocument();
  expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument();
  expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toBeInTheDocument();
});

test('renders a module page with a real empty state', () => {
  renderApp('/projects');

  expect(screen.getByRole('heading', { name: 'Projects' })).toBeInTheDocument();
  expect(screen.getByText('Not connected yet')).toBeInTheDocument();
});

test('renders not-found for unknown routes', () => {
  renderApp('/does-not-exist');

  expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
});
