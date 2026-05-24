import { useState } from 'react';
import type { McpQuery } from '../interfaces/types';
import { tick } from '../utils/sounds';
import { Sparkline } from './Sparkline';
import { seededSparkline } from '../utils/sparkline';
import { IconChevronRight } from './icons';

const queryTypeLabels: Record<string, string> = {
  customer_history: 'customer history',
  recent_accuracy: 'model accuracy',
  calibration: 'calibration check',
  drift: 'drift signal',
};

interface Props {
  query: McpQuery;
  alertId?: string;
}

export function McpQueryCard({ query, alertId = 'default' }: Props) {
  const [expanded, setExpanded] = useState(false);
  const label = queryTypeLabels[query.query_type] ?? query.query_type.replace(/_/g, ' ');
  const influenced = query.influenced_decision;
  const borderClass = influenced
    ? 'border-l-amber-600 bg-amber-950/10 border-[#2a2a30]'
    : 'border-l-transparent bg-[#111114] border-[#1f1f23]';

  const accuracySparkData =
    query.query_type === 'recent_accuracy'
      ? seededSparkline(`${alertId}-acc`, 12, 0.65, 0.78, 0.4)
      : null;

  function toggle() {
    tick();
    setExpanded((e) => !e);
  }

  return (
    <div className={`rounded border border-l-2 overflow-hidden ${borderClass}`}>
      {/* Header row — always visible */}
      <button
        onClick={toggle}
        className="w-full flex items-center gap-3 px-3 py-2.5 text-left hover:bg-white/[0.02] transition-colors duration-[120ms] focus-visible:outline-none"
      >
        <span className="font-mono text-[10px] uppercase tracking-widest text-[#5a5a60] w-28 shrink-0">
          {label}
        </span>
        <span className="flex-1 text-[12px] text-[#9a9aa0] truncate">{query.query}</span>
        {influenced && (
          <span className="shrink-0 text-[10px] text-amber-400 font-medium tracking-wide">
            → adjusted
          </span>
        )}
        <IconChevronRight
          className={`shrink-0 text-[#5a5a60] transition-transform duration-[180ms] ${
            expanded ? 'rotate-90' : ''
          }`}
        />
      </button>

      {/* Expandable body */}
      <div
        className={`grid transition-[grid-template-rows] duration-[180ms] ease-out ${
          expanded ? 'grid-rows-[1fr]' : 'grid-rows-[0fr]'
        }`}
      >
        <div className="overflow-hidden">
          <div className="px-3 pb-3 pt-1 border-t border-[#1f1f23] space-y-2.5">
            <p className="text-[13px] text-[#9a9aa0] leading-relaxed">{query.query}</p>
            <p className="text-[12px] text-[#5a5a60] font-mono leading-relaxed">{query.result}</p>
            {accuracySparkData && (
              <div className="pt-1">
                <Sparkline
                  data={accuracySparkData}
                  width={120}
                  height={24}
                  color={influenced ? '#f59e0b' : '#5a5a60'}
                />
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
