import { useState } from 'react';
import type { FixProposal } from '../interfaces/types';
import { adoptProposal, rejectProposal } from '../api/main';
import { Sparkline } from './Sparkline';
import { seededSparkline } from '../utils/sparkline';
import { tick, confirm as confirmSound } from '../utils/sounds';
import { useToast } from '../utils/useToast';
import { fmtPct } from '../utils/format';

const REPLAY_SIZE = 500;

interface Props {
  proposal: FixProposal;
  onUpdate: (updated: FixProposal) => void;
}

export function ProposalCard({ proposal, onUpdate }: Props) {
  const toast = useToast();
  const [loading, setLoading] = useState<'adopt' | 'reject' | null>(null);
  const [adopted, setAdopted] = useState(false);
  const [adoptFlash, setAdoptFlash] = useState(false);

  const beforeData = seededSparkline(
    `${proposal.id}-before`,
    20,
    proposal.replay_accuracy_before * 0.9,
    proposal.replay_accuracy_before,
    0.15,
  );
  const afterData = seededSparkline(
    `${proposal.id}-after`,
    20,
    proposal.replay_accuracy_before,
    proposal.replay_accuracy_after,
    0.1,
  );
  const improvementPts = Math.round(
    (proposal.replay_accuracy_after - proposal.replay_accuracy_before) * 100,
  );

  const handleAdopt = async () => {
    if (loading) return;
    setLoading('adopt');
    try {
      confirmSound();
      const updated = await adoptProposal(proposal.id);
      onUpdate(updated);
      setAdopted(true);
      setAdoptFlash(true);
      setTimeout(() => setAdoptFlash(false), 600);
      toast('fix adopted — threshold updated');
    } catch {
      toast('failed to adopt, please try again');
      // re-enables button
    } finally {
      setLoading(null);
    }
  };

  const handleReject = async () => {
    if (loading) return;
    setLoading('reject');
    try {
      tick();
      const updated = await rejectProposal(proposal.id);
      onUpdate(updated);
    } catch {
      toast('failed to reject, please try again');

    } finally {
      setLoading(null);
    }
  };

  const handleReplay = () => {
    tick();
    toast('replayed in 2.1s');
  };

  const statusColor =
    proposal.status === 'adopted'
      ? 'text-emerald-400'
      : proposal.status === 'rejected'
        ? 'text-[#5a5a60]'
        : 'text-amber-400';

  return (
    <div
      className={`rounded border overflow-hidden transition-colors duration-[600ms] ${
        adoptFlash ? 'border-emerald-700 bg-emerald-950/20' : 'border-[#1f1f23] bg-[#111114]'
      }`}
    >
      <div className="p-4 space-y-4">
        {/* Header */}
        <div className="flex items-center justify-between">
          <span className="font-mono text-[10px] text-[#5a5a60] uppercase tracking-widest">
            {proposal.id}
          </span>
          <span className={`text-[11px] font-medium ${statusColor}`}>{proposal.status}</span>
        </div>

        {/* Diagnosis */}
        <p className="text-[13px] text-[#9a9aa0] leading-relaxed">{proposal.diagnosis}</p>

        {/* Before / after */}
        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3 p-3 rounded border border-[#1f1f23] bg-[#0a0a0b]">
          <div>
            <p className="text-[10px] text-[#5a5a60] uppercase tracking-wider mb-1.5">before</p>
            <p className="font-mono text-2xl text-[#9a9aa0] tabular-nums">
              {fmtPct(proposal.replay_accuracy_before)}
            </p>
            <div className="mt-2">
              <Sparkline data={beforeData} width={80} height={20} color="#5a5a60" />
            </div>
          </div>

          <div className="flex flex-col items-center gap-1.5">
            <span className="text-[#5a5a60] text-[13px]">→</span>
            {improvementPts > 0 && (
              <span className="font-mono text-[10px] text-emerald-400 bg-emerald-950 border border-emerald-900 rounded px-1.5 py-0.5 tabular-nums">
                +{improvementPts}pt
              </span>
            )}
          </div>

          <div>
            <p className="text-[10px] text-[#5a5a60] uppercase tracking-wider mb-1.5">after</p>
            <p className="font-mono text-2xl text-emerald-400 tabular-nums">
              {fmtPct(proposal.replay_accuracy_after)}
            </p>
            <div className="mt-2">
              <Sparkline data={afterData} width={80} height={20} color="#34d399" />
            </div>
          </div>
        </div>

        {/* Change and regressions */}
        <div className="space-y-0.5">
          <p className="font-mono text-[12px] text-[#5a5a60]">{proposal.change}</p>
          <p className="text-[12px] text-[#5a5a60]">
            {proposal.replay_regressions} regressions · {REPLAY_SIZE} decisions replayed
          </p>
        </div>

        {/* Actions */}
        {proposal.status === 'proposed' && (
          <div className="flex items-center gap-2 pt-2 border-t border-[#1f1f23]">
            <button
              onClick={handleAdopt}
              disabled={loading !== null}
              className="flex-1 py-2 rounded text-[12px] font-medium border border-[#1f1f23] border-l-2 border-l-emerald-700 bg-emerald-950/[.08] text-emerald-400 hover:bg-emerald-950/[.14] disabled:opacity-40 transition-colors"
            >
              {loading === 'adopt' ? 'adopting…' : 'adopt fix'}
            </button>
            <button
              onClick={handleReplay}
              className="px-3 py-2 rounded text-[12px] text-[#5a5a60] border border-[#1f1f23] hover:text-[#9a9aa0] hover:border-[#2a2a30] transition-colors"
            >
              replay
            </button>
            <button
              onClick={handleReject}
              disabled={loading !== null}
              className="px-3 py-2 rounded text-[12px] text-[#5a5a60] border border-[#1f1f23] hover:text-red-400 hover:border-red-900/40 disabled:opacity-40 transition-colors"
            >
              {loading === 'reject' ? '…' : 'reject'}
            </button>
          </div>
        )}

        {adopted && proposal.status === 'adopted' && (
          <p className="text-[12px] text-emerald-400 font-medium">threshold updated</p>
        )}
      </div>
    </div>
  );
}
