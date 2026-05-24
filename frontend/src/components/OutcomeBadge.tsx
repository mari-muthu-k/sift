const styles: Record<string, string> = {
  auto_clear: 'bg-emerald-950 text-emerald-300 border-emerald-800',
  auto_escalate: 'bg-red-950 text-red-300 border-red-800',
  route_to_analyst: 'bg-amber-950 text-amber-300 border-amber-800',
};

const labels: Record<string, string> = {
  auto_clear: 'auto clear',
  auto_escalate: 'auto escalate',
  route_to_analyst: 'route to analyst',
};

interface Props {
  outcome: string;
  size?: 'sm' | 'md';
  className?: string;
}

export function OutcomeBadge({ outcome, size = 'sm', className = '' }: Props) {
  const s = styles[outcome] ?? 'bg-zinc-900 text-zinc-400 border-zinc-700';
  const label = labels[outcome] ?? outcome;
  const px = size === 'md' ? 'px-3 py-1 text-sm' : 'px-2 py-0.5 text-xs';
  return (
    <span className={`inline-flex items-center font-mono border rounded ${px} ${s} ${className}`}>
      {label}
    </span>
  );
}
