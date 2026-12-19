import { Link } from 'react-router-dom';
import { Button, Card } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';

export function NotFoundPage() {
  return (
    <div className="page">
      <PageHeader title="Page not found" description="The requested route does not exist." />
      <Card>
        <p className="muted" style={{ marginBottom: 16 }}>
          Check the address or return to the dashboard.
        </p>
        <Link to="/dashboard">
          <Button variant="primary">Go to dashboard</Button>
        </Link>
      </Card>
    </div>
  );
}
