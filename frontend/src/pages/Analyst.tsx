import { useState, useEffect } from 'react';
import type { AlertDetail } from '../interfaces/types';
import { getAlerts, getAlert, postDisposition } from '../api/main';
import { AlertList } from '../components/AlertList';
import { OutcomeBadge } from '../components/OutcomeBadge';
import { fmtDate } from '../utils/date';
import { USD } from '../utils/currency';

export default function Analyst() {
  const [queue, setQueue] = useState<AlertDetail[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [disposing, setDisposing] = useState<'cleared' | 'escalated' | null>(null);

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
    setDisposing(outcome);
    try {
      await postDisposition(selectedId, outcome);
      setQueue((prev) => prev.filter((a) => a.id !== selectedId));
      setSelectedId(null);
    } catch {
      // keep selected, let user retry
    } finally {
      setDisposing(null);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-sm text-zinc-600">
        loading…
      </div>
    );
  }

  return (
    <div className="flex h-full">
      {/* Left column */}
      <div className="w-72 shrink-0 border-r border-zinc-800 flex flex-col">
        <div className="px-4 py-3 border-b border-zinc-800">
          <p className="text-xs font-mono text-zinc-600 uppercase tracking-widest">
            awaiting review
          </p>
        </div>
        {error && (
          <div className="px-3 py-2 text-xs text-red-400 bg-red-950/20 border-b border-red-900/30">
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
          <div className="flex items-center justify-center h-full text-sm text-zinc-600">
            select an alert to review
          </div>
        ) : (
          <div className="max-w-xl space-y-6">
            {/* Alert metadata */}
            <div>
              <div className="flex items-baseline gap-4 mb-3">
                <span className="font-mono text-base text-zinc-300">{selected.id}</span>
                <span className="font-mono text-xl text-zinc-100">
                  {USD.format(selected.amount)}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-x-6 gap-y-1.5 text-sm">
                <div>
                  <span className="text-zinc-600">customer</span>{' '}
                  <span className="font-mono text-zinc-400 ml-1">{selected.customer_id}</span>
                </div>
                <div>
                  <span className="text-zinc-600">typology</span>{' '}
                  <span className="text-zinc-400 ml-1">
                    {selected.typology.replace('_', ' ')}
                  </span>
                </div>
                <div>
                  <span className="text-zinc-600">counterparty</span>{' '}
                  <span className="text-zinc-400 ml-1">{selected.counterparty}</span>
                </div>
                <div>
                  <span className="text-zinc-600">country</span>{' '}
                  <span className="font-mono text-zinc-400 ml-1">
                    {selected.counterparty_country}
                  </span>
                </div>
                <div>
                  <span className="text-zinc-600">raised</span>{' '}
                  <span className="text-zinc-400 ml-1">{fmtDate(selected.raised_at)}</span>
                </div>
              </div>
            </div>

            {/* Agent reasoning summary */}
            {selected.decision && (
              <div className="rounded border border-zinc-800 bg-zinc-900/40 p-4">
                <div className="flex items-center gap-3 mb-3">
                  <OutcomeBadge outcome={selected.decision.outcome} />
                  <span className="font-mono text-sm text-zinc-500">
                    {(selected.decision.confidence * 100).toFixed(0)}% confidence
                  </span>
                </div>
                <ol className="space-y-2">
                  {selected.decision.reasoning.map((step, i) => (
                    <li key={i} className="flex items-start gap-3">
                      <span className="shrink-0 font-mono text-[10px] text-zinc-600 mt-1 w-4 text-right">
                        {i + 1}.
                      </span>
                      <p className="text-sm text-zinc-500 leading-relaxed">{step}</p>
                    </li>
                  ))}
                </ol>
              </div>
            )}

            {/* Disposition buttons */}
            <div className="flex items-center gap-3 pt-2">
              <button
                onClick={() => handleDispose('cleared')}
                disabled={disposing !== null}
                className="px-5 py-2.5 rounded text-sm font-medium bg-emerald-950 text-emerald-300 border border-emerald-800 hover:bg-emerald-900 disabled:opacity-40 transition-colors"
              >
                {disposing === 'cleared' ? 'clearing…' : 'clear'}
              </button>
              <button
                onClick={() => handleDispose('escalated')}
                disabled={disposing !== null}
                className="px-5 py-2.5 rounded text-sm font-medium bg-red-950 text-red-300 border border-red-800 hover:bg-red-900 disabled:opacity-40 transition-colors"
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
