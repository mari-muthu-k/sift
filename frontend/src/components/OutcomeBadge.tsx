const styles: Record<string, string> = {
  auto_clear: 'bg-emerald-950 text-emerald-400 border-emerald-900',
  auto_escalate: 'bg-red-950 text-red-400 border-red-900',
  route_to_analyst: 'bg-amber-950 text-amber-400 border-amber-900',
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
  const s = styles[outcome] ?? 'bg-zinc-900 text-[#9a9aa0] border-zinc-800';
  const label = labels[outcome] ?? outcome;
  const px = size === 'md' ? 'px-3 py-1 text-[13px]' : 'px-2 py-0.5 text-[11px]';
  return (
    <span className={`inline-flex items-center font-mono border rounded tabular-nums ${px} ${s} ${className}`}>
      {label}
    </span>
  );
}
