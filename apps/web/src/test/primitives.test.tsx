import { render, screen } from '@testing-library/react';
import { Button, EmptyState, StatusBadge } from '../components/ui/primitives';

test('status badge applies the tone class', () => {
  render(<StatusBadge tone="success">up</StatusBadge>);
  expect(screen.getByText('up')).toHaveClass('badge-success');
});

test('button renders its variant and disabled state', () => {
  render(
    <Button variant="danger" disabled>
      Delete
    </Button>,
  );
  const button = screen.getByRole('button', { name: 'Delete' });
  expect(button).toHaveClass('btn-danger');
  expect(button).toBeDisabled();
});

test('empty state shows title and description', () => {
  render(<EmptyState title="Nothing here" description="Add data first." />);
  expect(screen.getByText('Nothing here')).toBeInTheDocument();
  expect(screen.getByText('Add data first.')).toBeInTheDocument();
});
