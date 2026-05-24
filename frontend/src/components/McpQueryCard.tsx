import type { McpQuery } from '../interfaces/types';

const queryTypeLabels: Record<string, string> = {
  customer_history: 'customer history',
  recent_accuracy: 'model accuracy',
  calibration: 'calibration check',
  drift: 'drift signal',
};

interface Props {
  query: McpQuery;
}

export function McpQueryCard({ query }: Props) {
  const label = queryTypeLabels[query.query_type] ?? query.query_type.replace('_', ' ');
  // Influenced queries get an accent border so they stand out without needing explanation
  const borderClass = query.influenced_decision
    ? 'border-amber-700/60 bg-amber-950/10'
    : 'border-zinc-800 bg-zinc-900/30';

  return (
    <div className={`rounded border p-4 ${borderClass}`}>
      <div className="flex items-center justify-between mb-3">
        <span className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
          {label}
        </span>
        {query.influenced_decision && (
          <span className="text-[11px] text-amber-400 font-medium tracking-wide">
            → adjusted decision
          </span>
        )}
      </div>
      <p className="text-sm text-zinc-300 leading-relaxed mb-3">{query.query}</p>
      <p className="text-sm text-zinc-500 font-mono leading-relaxed border-t border-zinc-800/60 pt-3">
        {query.result}
      </p>
    </div>
  );
}
