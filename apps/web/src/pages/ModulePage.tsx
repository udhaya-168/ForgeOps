import { Card, EmptyState } from '../components/ui/primitives';
import { PageHeader } from '../components/ui/PageHeader';

interface ModulePageProps {
  title: string;
  description: string;
}

export function ModulePage({ title, description }: ModulePageProps) {
  return (
    <div className="page">
      <PageHeader title={title} description={description} />
      <Card title="Module data">
        <EmptyState
          title="Not connected yet"
          description="This module will display live data once the platform API is implemented (Milestone 2)."
        />
      </Card>
    </div>
  );
}
