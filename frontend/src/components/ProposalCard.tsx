import { useState } from 'react';
import type { FixProposal } from '../interfaces/types';
import { adoptProposal, rejectProposal } from '../api/main';

const pct = (n: number) => `${(n * 100).toFixed(0)}%`;

const statusStyles: Record<string, string> = {
  proposed: 'text-amber-400',
  adopted: 'text-emerald-400',
  rejected: 'text-zinc-500',
};

interface Props {
  proposal: FixProposal;
  onUpdate: (updated: FixProposal) => void;
}

export function ProposalCard({ proposal, onUpdate }: Props) {
  const [loading, setLoading] = useState<'adopt' | 'reject' | null>(null);
  const [confirmed, setConfirmed] = useState(false);

  const handleAdopt = async () => {
    setLoading('adopt');
    try {
      const updated = await adoptProposal(proposal.id);
      onUpdate(updated);
      setConfirmed(true);
    } catch {
      // surface nothing — the button re-enables
    } finally {
      setLoading(null);
    }
  };

  const handleReject = async () => {
    setLoading('reject');
    try {
      const updated = await rejectProposal(proposal.id);
      onUpdate(updated);
    } catch {
      // surface nothing
    } finally {
      setLoading(null);
    }
  };

  return (
    <div className="rounded border border-zinc-800 bg-zinc-900/40 p-5">
      <div className="flex items-start justify-between mb-4">
        <span className="font-mono text-xs text-zinc-600 uppercase tracking-widest">
          {proposal.id}
        </span>
        <span className={`text-xs font-medium ${statusStyles[proposal.status] ?? 'text-zinc-500'}`}>
          {proposal.status}
        </span>
      </div>

      <p className="text-sm text-zinc-300 leading-relaxed mb-5">{proposal.diagnosis}</p>

      <div className="grid grid-cols-2 gap-4 mb-5 p-4 rounded border border-zinc-800 bg-zinc-950/50">
        <div>
          <p className="text-xs text-zinc-600 mb-1.5 uppercase tracking-wider">accuracy before</p>
          <p className="text-4xl font-mono font-semibold text-zinc-400">
            {pct(proposal.replay_accuracy_before)}
          </p>
        </div>
        <div>
          <p className="text-xs text-zinc-600 mb-1.5 uppercase tracking-wider">accuracy after</p>
          <p className="text-4xl font-mono font-semibold text-emerald-400">
            {pct(proposal.replay_accuracy_after)}
          </p>
        </div>
      </div>

      <div className="space-y-1.5 mb-5">
        <p className="text-sm text-zinc-500">
          {proposal.replay_regressions} regressions across 500 prior decisions
        </p>
        <p className="text-sm text-zinc-400 font-mono">{proposal.change}</p>
      </div>

      {proposal.status === 'proposed' && (
        <div className="flex items-center gap-3 pt-4 border-t border-zinc-800">
          <button
            onClick={handleAdopt}
            disabled={loading !== null}
            className="px-4 py-2 rounded text-sm font-medium bg-emerald-950 text-emerald-300 border border-emerald-800 hover:bg-emerald-900 disabled:opacity-40 transition-colors"
          >
            {loading === 'adopt' ? 'adopting…' : 'adopt fix'}
          </button>
          <button
            onClick={handleReject}
            disabled={loading !== null}
            className="px-4 py-2 rounded text-sm font-medium bg-zinc-800 text-zinc-400 border border-zinc-700 hover:bg-zinc-700 disabled:opacity-40 transition-colors"
          >
            {loading === 'reject' ? 'rejecting…' : 'reject'}
          </button>
        </div>
      )}

      {confirmed && proposal.status === 'adopted' && (
        <p className="text-sm text-emerald-400 mt-3">fix adopted — threshold updated</p>
      )}
    </div>
  );
}
