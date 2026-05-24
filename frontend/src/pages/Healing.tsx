import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import type { DriftSignal, FixProposal } from '../interfaces/types';
import { getDriftSignals, getProposals } from '../api/main';
import { ProposalCard } from '../components/ProposalCard';
import { Sparkline } from '../components/Sparkline';
import { seededSparkline } from '../utils/sparkline';
import { fmtDate } from '../utils/format';

function pct(n: number) {
  return `${(n * 100).toFixed(1)}%`;
}

function DriftCard({ signal }: { signal: DriftSignal }) {
  const change = ((signal.current - signal.baseline) / signal.baseline) * 100;
  const degraded = change > 0;
  const changeStr = `${degraded ? '+' : ''}${change.toFixed(1)}%`;

  const sparkData = seededSparkline(
    `drift-${signal.typology}-${signal.metric}`,
    20,
    signal.baseline,
    signal.current,
    0.2,
  );

  return (
    <div className="rounded border border-[#1f1f23] bg-[#111114] p-4 hover:-translate-y-0.5 hover:border-[#2a2a30] transition-all duration-[180ms]">
      <div className="flex items-start justify-between mb-3">
        <div>
          <span className="text-[13px] text-[#ededee] font-medium">
            {signal.typology.replace(/_/g, ' ')}
          </span>
          <span className="text-[11px] text-[#5a5a60] ml-2">
            {signal.metric.replace('_', ' ')}
          </span>
        </div>
        <span className="text-[11px] text-[#5a5a60]">{fmtDate(signal.detected_at)}</span>
      </div>

      <div className="flex items-end gap-6 mb-3">
        <div>
          <p className="text-[10px] text-[#5a5a60] uppercase tracking-wider mb-1">baseline</p>
          <p className="font-mono text-lg text-[#9a9aa0]">{pct(signal.baseline)}</p>
        </div>
        <div>
          <p className="text-[10px] text-[#5a5a60] uppercase tracking-wider mb-1">current</p>
          <p className={`font-mono text-lg ${degraded ? 'text-red-400' : 'text-emerald-400'}`}>
            {pct(signal.current)}
          </p>
        </div>
        <div>
          <p className="text-[10px] text-[#5a5a60] uppercase tracking-wider mb-1">change</p>
          <p
            className={`font-mono text-lg font-medium ${
              degraded ? 'text-red-400' : 'text-emerald-400'
            }`}
          >
            {changeStr}
          </p>
        </div>
        <div className="ml-auto">
          <Sparkline
            data={sparkData}
            width={120}
            height={32}
            color={degraded ? '#f87171' : '#34d399'}
          />
        </div>
      </div>

      <Link
        to="/"
        className="text-[11px] text-[#5a5a60] hover:text-amber-400 transition-colors"
      >
        view related alerts →
      </Link>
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
        {error && <p className="text-[13px] text-red-400">{error}</p>}

        {/* Drift signals */}
        <section>
          <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest mb-4">
            drift signals
          </p>
          {drift.length === 0 ? (
            <p className="text-[13px] text-[#5a5a60]">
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
          <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest mb-4">
            fix proposals
          </p>
          {proposals.length === 0 ? (
            <p className="text-[13px] text-[#5a5a60]">nothing to propose right now</p>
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
