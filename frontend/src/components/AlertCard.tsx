import type { Alert } from '../interfaces/types';
import { USD } from '../utils/currency';

const typologyStyles: Record<string, string> = {
  structuring: 'bg-sky-950 text-sky-300 border-sky-800',
  layering: 'bg-violet-950 text-violet-300 border-violet-800',
  shell_company: 'bg-orange-950 text-orange-300 border-orange-800',
  smurfing: 'bg-teal-950 text-teal-300 border-teal-800',
};

function StatusDot({ status }: { status: string }) {
  const color = status === 'pending' ? 'bg-zinc-600' : 'bg-zinc-400';
  return <span className={`shrink-0 w-1.5 h-1.5 mt-1.5 rounded-full ${color}`} />;
}

interface Props {
  alert: Alert;
  selected: boolean;
  isAnimating?: boolean;
  onClick: () => void;
}

export function AlertCard({ alert, selected, isAnimating = false, onClick }: Props) {
  const typStyle = typologyStyles[alert.typology] ?? 'bg-zinc-900 text-zinc-400 border-zinc-700';
  return (
    <button
      onClick={onClick}
      className={[
        'w-full text-left px-4 py-3 border-b border-zinc-800/60 flex items-start gap-3',
        'hover:bg-zinc-800/40 transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-amber-600',
        selected ? 'bg-zinc-800/60' : '',
        isAnimating ? 'animate-fade-in-down' : '',
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <StatusDot status={alert.status} />
      <div className="flex-1 min-w-0">
        <div className="flex items-baseline justify-between gap-2">
          <span className="font-mono text-xs text-zinc-500">{alert.id}</span>
          <span className="font-mono text-sm text-zinc-100 tabular-nums">
            {USD.format(alert.amount)}
          </span>
        </div>
        <div className="flex items-center gap-2 mt-1 flex-wrap">
          <span className="text-xs text-zinc-600">{alert.customer_id}</span>
          <span
            className={`inline-flex items-center px-1.5 py-0.5 rounded border text-[11px] leading-tight ${typStyle}`}
          >
            {alert.typology.replace('_', ' ')}
          </span>
        </div>
      </div>
    </button>
  );
}
