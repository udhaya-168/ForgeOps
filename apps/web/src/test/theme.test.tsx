import { fireEvent, render, screen } from '@testing-library/react';
import { ThemeProvider, useTheme } from '../theme/ThemeProvider';

function Probe() {
  const { preference, resolved, setPreference } = useTheme();
  return (
    <div>
      <span data-testid="preference">{preference}</span>
      <span data-testid="resolved">{resolved}</span>
      <button onClick={() => setPreference('light')}>use-light</button>
      <button onClick={() => setPreference('dark')}>use-dark</button>
    </div>
  );
}

function renderProbe() {
  return render(
    <ThemeProvider>
      <Probe />
    </ThemeProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  document.documentElement.removeAttribute('data-theme');
});

test('applies the stored preference immediately', () => {
  localStorage.setItem('forgeops.theme', 'light');
  renderProbe();

  expect(screen.getByTestId('resolved')).toHaveTextContent('light');
  expect(document.documentElement).toHaveAttribute('data-theme', 'light');
});

test('defaults to dark when nothing is stored', () => {
  renderProbe();

  expect(screen.getByTestId('preference')).toHaveTextContent('dark');
  expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
});

test('switching theme updates the document and persists it', () => {
  renderProbe();
  expect(document.documentElement).toHaveAttribute('data-theme', 'dark');

  fireEvent.click(screen.getByText('use-light'));

  expect(screen.getByTestId('resolved')).toHaveTextContent('light');
  expect(document.documentElement).toHaveAttribute('data-theme', 'light');
  expect(localStorage.getItem('forgeops.theme')).toBe('light');
});
