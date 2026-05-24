import { useState, useEffect } from 'react';
import type { DriftSignal, FixProposal } from '../interfaces/types';
import { getDriftSignals, getProposals } from '../api/main';
import { ProposalCard } from '../components/ProposalCard';
import { fmtDate } from '../utils/date';

function pct(n: number) {
  return `${(n * 100).toFixed(1)}%`;
}

function DriftCard({ signal }: { signal: DriftSignal }) {
  const change = ((signal.current - signal.baseline) / signal.baseline) * 100;
  const degraded = change > 0;
  const changeStr = `${degraded ? '+' : ''}${change.toFixed(1)}%`;

  return (
    <div className="rounded border border-zinc-800 bg-zinc-900/40 p-4">
      <div className="flex items-start justify-between mb-3">
        <div>
          <span className="text-sm text-zinc-300 font-medium">
            {signal.typology.replace('_', ' ')}
          </span>
          <span className="text-xs text-zinc-600 ml-2">{signal.metric.replace('_', ' ')}</span>
        </div>
        <span className="text-xs text-zinc-600">{fmtDate(signal.detected_at)}</span>
      </div>
      <div className="flex items-end gap-6">
        <div>
          <p className="text-[11px] text-zinc-600 uppercase tracking-wider mb-1">baseline</p>
          <p className="font-mono text-lg text-zinc-400">{pct(signal.baseline)}</p>
        </div>
        <div>
          <p className="text-[11px] text-zinc-600 uppercase tracking-wider mb-1">current</p>
          <p className={`font-mono text-lg ${degraded ? 'text-red-400' : 'text-emerald-400'}`}>
            {pct(signal.current)}
          </p>
        </div>
        <div>
          <p className="text-[11px] text-zinc-600 uppercase tracking-wider mb-1">change</p>
          <p className={`font-mono text-lg font-medium ${degraded ? 'text-red-400' : 'text-emerald-400'}`}>
            {changeStr}
          </p>
        </div>
      </div>
    </div>
  );
}

export default function Healing() {
  const [drift, setDrift] = useState<DriftSignal[]>([]);
  const [proposals, setProposals] = useState<FixProposal[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;

    async function load() {
      try {
        const [d, p] = await Promise.all([getDriftSignals(), getProposals()]);
        if (mounted) {
          setDrift(d);
          setProposals(p);
          setError(null);
        }
      } catch {
        if (mounted) setError("couldn't load healing data — retrying in 10s");
      }
    }

    load();
    const id = setInterval(load, 10000);
    return () => {
      mounted = false;
      clearInterval(id);
    };
  }, []);

  const handleProposalUpdate = (updated: FixProposal) => {
    setProposals((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
  };

  return (
    <div className="overflow-y-auto h-full py-8 px-6">
      <div className="max-w-2xl mx-auto space-y-10">
        {error && (
          <p className="text-sm text-red-400">{error}</p>
        )}

        {/* Drift signals */}
        <section>
          <p className="text-xs font-mono text-zinc-600 uppercase tracking-widest mb-4">
            drift signals
          </p>
          {drift.length === 0 ? (
            <p className="text-sm text-zinc-600">
              no drift signals — the agent is calibrated
            </p>
          ) : (
            <div className="space-y-3">
              {drift.map((s, i) => (
                <DriftCard key={i} signal={s} />
              ))}
            </div>
          )}
        </section>

        {/* Fix proposals */}
        <section>
          <p className="text-xs font-mono text-zinc-600 uppercase tracking-widest mb-4">
            fix proposals
          </p>
          {proposals.length === 0 ? (
            <p className="text-sm text-zinc-600">nothing to propose right now</p>
          ) : (
            <div className="space-y-4">
              {proposals.map((p) => (
                <ProposalCard key={p.id} proposal={p} onUpdate={handleProposalUpdate} />
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
