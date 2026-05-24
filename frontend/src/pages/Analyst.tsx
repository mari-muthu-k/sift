import { useState, useEffect } from 'react';
import type { AlertDetail } from '../interfaces/types';
import { getAlerts, getAlert, postDisposition } from '../api/main';
import { AlertList } from '../components/AlertList';
import { OutcomeBadge } from '../components/OutcomeBadge';
import { fmtDate } from '../utils/date';
import { USD } from '../utils/currency';
import { confirm as confirmSound } from '../utils/sounds';

export default function Analyst() {
  const [queue, setQueue] = useState<AlertDetail[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [disposing, setDisposing] = useState<'cleared' | 'escalated' | null>(null);
  const [dismissing, setDismissing] = useState(false);

  const selected = queue.find((a) => a.id === selectedId) ?? null;

  useEffect(() => {
    let mounted = true;
    setLoading(true);

    async function loadQueue() {
      try {
        const all = await getAlerts();
        const decided = all.filter((a) => a.status === 'decided');
        const details = await Promise.all(decided.map((a) => getAlert(a.id)));
        const forAnalyst = details
          .filter((d) => d.decision?.outcome === 'route_to_analyst' && !d.disposition)
          .sort((a, b) => new Date(b.raised_at).getTime() - new Date(a.raised_at).getTime());
        if (mounted) {
          setQueue(forAnalyst);
          setError(null);
          setLoading(false);
        }
      } catch {
        if (mounted) {
          setError("couldn't load alerts — retrying in 8s");
          setLoading(false);
        }
      }
    }

    loadQueue();
    const id = setInterval(loadQueue, 8000);
    return () => {
      mounted = false;
      clearInterval(id);
    };
  }, []);

  const handleDispose = async (outcome: 'cleared' | 'escalated') => {
    if (!selectedId || disposing) return;
    confirmSound();
    setDisposing(outcome);
    setDismissing(true);

    try {
      await postDisposition(selectedId, outcome);
      setTimeout(() => {
        setQueue((prev) => prev.filter((a) => a.id !== selectedId));
        setSelectedId(null);
        setDismissing(false);
      }, 250);
    } catch {
      setDismissing(false);
    } finally {
      setDisposing(null);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-[13px] text-[#5a5a60]">
        loading…
      </div>
    );
  }

  const dec = selected?.decision;
  const influentialQuery = dec?.mcp_queries.find((q) => q.influenced_decision) ?? dec?.mcp_queries[0];
  const firstStep = dec?.reasoning[0];
  const lastStep =
    dec && dec.reasoning.length > 1 ? dec.reasoning[dec.reasoning.length - 1] : null;

  return (
    <div className="flex h-full">
      {/* Left column */}
      <div className="w-72 shrink-0 border-r border-[#1f1f23] flex flex-col">
        <div className="px-4 py-3 border-b border-[#1f1f23]">
          <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest">
            awaiting review
          </p>
        </div>
        {error && (
          <div className="px-3 py-2 text-[11px] text-red-400 bg-red-950/20 border-b border-red-900/30">
            {error}
          </div>
        )}
        <AlertList
          alerts={queue}
          selectedId={selectedId}
          emptyMessage="no alerts awaiting review"
          onSelect={(a) => setSelectedId(a.id)}
        />
      </div>

      {/* Right column */}
      <div className="flex-1 overflow-y-auto p-6">
        {!selected ? (
          <div className="flex items-center justify-center h-full text-[13px] text-[#5a5a60]">
            select an alert to review
          </div>
        ) : (
          <div
            className={`max-w-xl space-y-6 transition-opacity duration-[250ms] ${
              dismissing ? 'opacity-0' : 'opacity-100'
            }`}
          >
            {/* Alert metadata */}
            <div>
              <div className="flex items-baseline gap-4 mb-3">
                <span className="font-mono text-[13px] text-[#5a5a60]">{selected.id}</span>
                <span className="font-mono text-xl text-[#ededee]">
                  {USD.format(selected.amount)}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-x-6 gap-y-1.5 text-[13px]">
                <div>
                  <span className="text-[#5a5a60]">customer</span>{' '}
                  <span className="font-mono text-[#9a9aa0] ml-1">{selected.customer_id}</span>
                </div>
                <div>
                  <span className="text-[#5a5a60]">typology</span>{' '}
                  <span className="text-[#9a9aa0] ml-1">
                    {selected.typology.replace('_', ' ')}
                  </span>
                </div>
                <div>
                  <span className="text-[#5a5a60]">counterparty</span>{' '}
                  <span className="text-[#9a9aa0] ml-1">{selected.counterparty}</span>
                </div>
                <div>
                  <span className="text-[#5a5a60]">country</span>{' '}
                  <span className="font-mono text-[#9a9aa0] ml-1">
                    {selected.counterparty_country}
                  </span>
                </div>
                <div>
                  <span className="text-[#5a5a60]">raised</span>{' '}
                  <span className="text-[#9a9aa0] ml-1">{fmtDate(selected.raised_at)}</span>
                </div>
              </div>
            </div>

            {/* What the agent saw */}
            {dec && (
              <div className="rounded border border-[#1f1f23] bg-[#111114] p-4 space-y-3">
                <div className="flex items-center gap-3">
                  <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest">
                    what the agent saw
                  </p>
                  <OutcomeBadge outcome={dec.outcome} size="sm" />
                  <span className="font-mono text-[11px] text-[#5a5a60]">
                    {(dec.confidence * 100).toFixed(0)}%
                  </span>
                </div>

                {firstStep && (
                  <div className="space-y-1.5">
                    <p className="text-[11px] text-[#5a5a60] font-mono uppercase tracking-wide">
                      first
                    </p>
                    <p className="text-[12px] text-[#9a9aa0] leading-relaxed">{firstStep}</p>
                  </div>
                )}

                {lastStep && (
                  <div className="space-y-1.5">
                    <p className="text-[11px] text-[#5a5a60] font-mono uppercase tracking-wide">
                      conclusion
                    </p>
                    <p className="text-[12px] text-[#9a9aa0] leading-relaxed">{lastStep}</p>
                  </div>
                )}

                {influentialQuery && (
                  <div className="space-y-1 pt-1 border-t border-[#1f1f23]">
                    <p className="text-[11px] text-[#5a5a60] font-mono uppercase tracking-wide">
                      {influentialQuery.influenced_decision ? 'adjusted by' : 'checked'}
                    </p>
                    <p className="text-[12px] text-[#9a9aa0] truncate">{influentialQuery.query}</p>
                    <p className="text-[11px] text-[#5a5a60] font-mono leading-relaxed line-clamp-2">
                      {influentialQuery.result}
                    </p>
                  </div>
                )}
              </div>
            )}

            {/* Weighted disposition buttons */}
            <div className="space-y-2">
              <button
                onClick={() => handleDispose('cleared')}
                disabled={disposing !== null}
                className="w-full h-12 rounded text-[13px] font-medium border border-[#1f1f23] border-l-2 border-l-emerald-700 bg-emerald-950/[.08] text-emerald-400 hover:bg-emerald-950/[.14] hover:border-l-[3px] hover:translate-y-px disabled:opacity-40 transition-all"
              >
                {disposing === 'cleared' ? 'clearing…' : 'clear'}
              </button>
              <button
                onClick={() => handleDispose('escalated')}
                disabled={disposing !== null}
                className="w-full h-12 rounded text-[13px] font-medium border border-[#1f1f23] border-l-2 border-l-red-700 bg-red-950/[.08] text-red-400 hover:bg-red-950/[.14] hover:border-l-[3px] hover:translate-y-px disabled:opacity-40 transition-all"
              >
                {disposing === 'escalated' ? 'escalating…' : 'escalate'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
