import type { Alert } from '../interfaces/types';
import { AlertCard } from './AlertCard';

interface Props {
  alerts: Alert[];
  selectedId: string | null;
  animatingIds?: Set<string>;
  emptyMessage?: string;
  onSelect: (alert: Alert) => void;
}

export function AlertList({
  alerts,
  selectedId,
  animatingIds = new Set(),
  emptyMessage = 'no alerts match these filters',
  onSelect,
}: Props) {
  if (alerts.length === 0) {
    return (
      <div className="flex items-center justify-center flex-1 py-16 text-sm text-zinc-600">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div className="overflow-y-auto flex-1">
      {alerts.map((alert) => (
        <AlertCard
          key={alert.id}
          alert={alert}
          selected={alert.id === selectedId}
          isAnimating={animatingIds.has(alert.id)}
          onClick={() => onSelect(alert)}
        />
      ))}
    </div>
  );
}
