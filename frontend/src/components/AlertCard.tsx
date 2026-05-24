import type { Alert } from '../interfaces/types';
import { fmtCurrency } from '../utils/format';
import { Sparkline } from './Sparkline';
import { seededSparkline } from '../utils/sparkline';
import { IconChevronRight } from './icons';

const typologyStyles: Record<string, string> = {
  structuring: 'bg-sky-950 text-sky-400 border-sky-900',
  layering: 'bg-violet-950 text-violet-400 border-violet-900',
  shell_company: 'bg-orange-950 text-orange-400 border-orange-900',
  smurfing: 'bg-teal-950 text-teal-400 border-teal-900',
};

interface Props {
  alert: Alert;
  selected: boolean;
  isAnimating?: boolean;
  onClick: () => void;
}

export function AlertCard({ alert, selected, isAnimating = false, onClick }: Props) {
  const typStyle = typologyStyles[alert.typology] ?? 'bg-zinc-900 text-zinc-500 border-zinc-800';
  const sparkData = seededSparkline(alert.id, 10, alert.customer_baseline_avg, alert.amount);

  return (
    <button
      onClick={onClick}
      className={[
        'group w-full text-left px-3 py-2 border-b border-[#1f1f23] flex items-start gap-2.5',
        'transition-colors duration-[120ms] ease-out cursor-pointer',
        'focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-amber-600',
        selected
          ? 'bg-[#16161a] border-l-2 border-l-amber-500'
          : 'border-l-2 border-l-transparent hover:bg-[#16161a]',
        isAnimating ? 'animate-fade-in-down' : '',
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <span
        className={`shrink-0 w-1.5 h-1.5 mt-2 rounded-full ${
          alert.status === 'pending' ? 'bg-[#5a5a60]' : 'bg-[#9a9aa0]'
        }`}
      />
      <div className="flex-1 min-w-0">
        <div className="flex items-baseline justify-between gap-2">
          <span className="font-mono text-[11px] text-[#5a5a60]">{alert.id}</span>
          <span className="font-mono text-[13px] text-[#ededee] tabular-nums">
            {fmtCurrency(alert.amount)}
          </span>
        </div>
        <div className="flex items-center gap-2 mt-1">
          <span className="text-[11px] text-[#5a5a60] truncate">{alert.customer_id}</span>
          <span
            className={`inline-flex items-center px-1.5 py-px rounded border text-[10px] leading-tight shrink-0 ${typStyle}`}
          >
            {alert.typology.replace(/_/g, ' ')}
          </span>
          <span className="ml-auto shrink-0">
            <Sparkline data={sparkData} width={52} height={14} color="#5a5a60" />
          </span>
        </div>
      </div>
      <IconChevronRight className="shrink-0 mt-1.5 text-[#5a5a60] opacity-0 group-hover:opacity-100 transition-opacity duration-[120ms]" />
    </button>
  );
}
