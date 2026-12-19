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

test('renders login page at root', () => {
  renderApp('/login');

  expect(screen.getByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
  expect(screen.getByText('Enter your ForgeOps credentials')).toBeInTheDocument();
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