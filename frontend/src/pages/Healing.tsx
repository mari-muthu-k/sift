import { useState, useEffect, useCallback } from 'react';
import type { TypologySummary, LessonProposal, LessonEntry } from '../interfaces/types';
import {
  getTypologySummaries,
  getLessonProposals,
  getLessonEntries,
  triggerConsolidate,
  approveLessonProposal,
  rejectLessonProposal,
  ApiError,
} from '../api/main';
import { fmtDate } from '../utils/format';

type CNote =
  | null
  | { type: 'already_running' }
  | { type: 'completed'; count: number };

type PNote =
  | null
  | { type: 'approved'; version: number }
  | { type: 'conflict' };

function fmtTypology(t: string) {
  return t.replace(/_/g, ' ');
}



export default function Healing() {
  const [typologies, setTypologies] = useState<TypologySummary[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [proposals, setProposals] = useState<LessonProposal[]>([]);
  const [lessons, setLessons] = useState<LessonEntry[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [consolidating, setConsolidating] = useState(false);
  const [cNote, setCNote] = useState<CNote>(null);

  const [inFlight, setInFlight] = useState<Record<string, 'approving' | 'rejecting'>>({});
  const [pNotes, setPNotes] = useState<Record<string, PNote>>({});

  const loadTypologies = useCallback(async () => {
    try {
      setTypologies(await getTypologySummaries());
      setLoadError(null);
    } catch {
      setLoadError("couldn't load typologies");
    }
  }, []);

  const loadProposals = useCallback(async (typology: string) => {
    try {
      setProposals(await getLessonProposals(typology));
    } catch { /* silent */ }
  }, []);

  const loadLessons = useCallback(async (typology: string) => {
    try {
      setLessons(await getLessonEntries(typology));
    } catch { /* silent */ }
  }, []);

  useEffect(() => {
    loadTypologies();
    const id = setInterval(loadTypologies, 30_000);
    return () => clearInterval(id);
  }, [loadTypologies]);

  useEffect(() => {
    if (!selected) { setProposals([]); setLessons([]); return; }
    loadProposals(selected);
    loadLessons(selected);
  }, [selected, loadProposals, loadLessons]);

  const handleConsolidate = async () => {
    if (consolidating) return;
    setConsolidating(true);
    setCNote(null);
    try {
      const r = await triggerConsolidate();
      if (r.status === 'already_running') {
        setCNote({ type: 'already_running' });
      } else {
        setCNote({ type: 'completed', count: r.proposals_created });
        loadTypologies();
        if (r.proposals_created > 0 && selected) loadProposals(selected);
      }
    } catch { /* ignore */ } finally {
      setConsolidating(false);
      setTimeout(() => setCNote(null), 5_000);
    }
  };

  // proposal actions

  const markFlight = (id: string, v: 'approving' | 'rejecting') =>
    setInFlight(prev => ({ ...prev, [id]: v }));

  const clearFlight = (id: string) =>
    setInFlight(prev => { const n = { ...prev }; delete n[id]; return n; });

  const setPN = (id: string, note: PNote) =>
    setPNotes(prev => ({ ...prev, [id]: note }));

  const handleApprove = async (p: LessonProposal) => {
    if (!selected || inFlight[p.proposal_id]) return;
    markFlight(p.proposal_id, 'approving');
    setPN(p.proposal_id, null);
    try {
      const r = await approveLessonProposal(selected, p.proposal_id);
      // Show "applied as vN" confirmation before the proposal disappears on refetch
      setPN(p.proposal_id, { type: 'approved', version: r.version });
      setTimeout(() => {
        loadProposals(selected!);
        loadLessons(selected!);
        loadTypologies();
      }, 1_500);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        // Another admin already resolved this — show notice, then quietly refetch
        setPN(p.proposal_id, { type: 'conflict' });
        setTimeout(() => { loadProposals(selected!); loadLessons(selected!); }, 2_500);
      }
    } finally {
      clearFlight(p.proposal_id);
    }
  };

  const handleReject = async (p: LessonProposal) => {
    if (!selected || inFlight[p.proposal_id]) return;
    markFlight(p.proposal_id, 'rejecting');
    setPN(p.proposal_id, null);
    try {
      await rejectLessonProposal(selected, p.proposal_id);
      await loadProposals(selected);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setPN(p.proposal_id, { type: 'conflict' });
        setTimeout(() => loadProposals(selected!), 2_500);
      }
    } finally {
      clearFlight(p.proposal_id);
    }
  };

  return (
    <div className="overflow-y-auto h-full py-8 px-6">
      <div className="max-w-2xl mx-auto space-y-10">

        {/* Header row */}
        <div className="flex items-center justify-between gap-4">
          <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest">
            self-healing
          </p>
          <div className="flex items-center gap-3">
            {cNote?.type === 'already_running' && (
              <span className="text-[11px] text-amber-400">
                a run is already in progress
              </span>
            )}
            {cNote?.type === 'completed' && cNote.count > 0 && (
              <span className="text-[11px] text-emerald-400">
                {cNote.count} new proposal{cNote.count !== 1 ? 's' : ''}
              </span>
            )}
            <button
              onClick={handleConsolidate}
              disabled={consolidating}
              className="px-3 py-1.5 rounded text-[11px] text-[#9a9aa0] border border-[#1f1f23] hover:border-[#2a2a30] hover:text-[#ededee] disabled:opacity-40 transition-colors"
            >
              {consolidating ? 'running…' : 'run consolidation now'}
            </button>
          </div>
        </div>

        {loadError && <p className="text-[13px] text-red-400">{loadError}</p>}

        {/* ── Region 1: typology table ── */}
        <section>
          <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest mb-3">
            typologies
          </p>
          <div className="rounded border border-[#1f1f23] overflow-hidden">
            <table className="w-full text-[12px]">
              <thead>
                <tr className="border-b border-[#1f1f23] text-[10px] text-[#5a5a60] uppercase tracking-wider">
                  <th className="text-left px-4 py-2.5 font-normal">typology</th>
                  <th className="text-right px-4 py-2.5 font-normal">lessons</th>
                  <th className="text-center px-4 py-2.5 font-normal">open</th>
                  <th className="text-right px-4 py-2.5 font-normal">feedback</th>
                  <th className="text-right px-4 py-2.5 font-normal">lift</th>
                </tr>
              </thead>
              <tbody>
                {typologies.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-4 py-4 text-[#5a5a60] text-center">
                      loading…
                    </td>
                  </tr>
                ) : typologies.map((row) => {
                  const isSel = selected === row.typology;
                  return (
                    <tr
                      key={row.typology}
                      onClick={() => setSelected(isSel ? null : row.typology)}
                      className={`border-b border-[#1f1f23] last:border-0 cursor-pointer transition-colors ${
                        isSel ? 'bg-[#1a1a1f]' : 'hover:bg-[#111114]'
                      }`}
                    >
                      <td className="px-4 py-3 text-[#ededee]">
                        {fmtTypology(row.typology)}
                      </td>
                      <td className="px-4 py-3 text-right text-[#9a9aa0] tabular-nums">
                        {row.approved_lesson_count}
                      </td>
                      <td className="px-4 py-3 text-center">
                        {row.open_proposal
                          ? <span className="text-amber-400">●</span>
                          : <span className="text-[#2a2a30]">—</span>
                        }
                      </td>
                      <td className="px-4 py-3 text-right text-[#9a9aa0] tabular-nums">
                        {row.feedback_count}
                      </td>
                      <td className="px-4 py-3 text-right">
                        {row.lift === null
                          ? <span className="text-[#3a3a40]">no feedback yet</span>
                          : <span className={row.lift >= 0 ? 'text-emerald-400' : 'text-red-400'}>
                              {row.lift >= 0 ? '+' : ''}{(row.lift * 100).toFixed(1)} pt
                            </span>
                        }
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        {/* ── Region 2: open proposals ── */}
        {selected && (
          <section>
            <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest mb-3">
              open proposals —{' '}
              <span className="text-[#9a9aa0]">{fmtTypology(selected)}</span>
            </p>
            {proposals.length === 0 ? (
              <p className="text-[13px] text-[#5a5a60]">no open proposals</p>
            ) : (
              <div className="space-y-3">
                {proposals.map((p) => {
                  const note = pNotes[p.proposal_id];
                  const action = inFlight[p.proposal_id];
                  return (
                    <div
                      key={p.proposal_id}
                      className="rounded border border-[#1f1f23] bg-[#111114] p-4 space-y-3"
                    >
                      <p className="text-[13px] text-[#ededee] leading-relaxed">
                        {p.lesson}
                      </p>

                      {p.supporting_alert_ids.length > 0 && (
                        <div className="flex flex-wrap gap-1.5">
                          {p.supporting_alert_ids.map((id) => (
                            <span
                              key={id}
                              className="font-mono text-[10px] text-[#5a5a60] border border-[#1f1f23] rounded px-1.5 py-0.5"
                            >
                              {id}
                            </span>
                          ))}
                        </div>
                      )}

                      <p className="text-[11px] text-[#3a3a40]">{fmtDate(p.proposed_ts)}</p>

                      {/* per-proposal inline notices */}
                      {note?.type === 'approved' && (
                        <p className="text-[12px] text-emerald-400 font-medium">
                          applied as v{note.version}
                        </p>
                      )}
                      {note?.type === 'conflict' && (
                        <p className="text-[12px] text-amber-400">
                          this proposal was already resolved
                        </p>
                      )}

                      {/* action buttons — hidden while a notice is showing */}
                      {!note && (
                        <div className="flex items-center gap-2 pt-1 border-t border-[#1f1f23]">
                          <button
                            onClick={() => handleApprove(p)}
                            disabled={action != null}
                            className="flex-1 py-1.5 rounded text-[11px] font-medium border border-[#1f1f23] border-l-2 border-l-emerald-700 bg-emerald-950/[.08] text-emerald-400 hover:bg-emerald-950/[.14] disabled:opacity-40 transition-colors"
                          >
                            {action === 'approving' ? 'approving…' : 'approve'}
                          </button>
                          <button
                            onClick={() => handleReject(p)}
                            disabled={action != null}
                            className="px-3 py-1.5 rounded text-[11px] text-[#5a5a60] border border-[#1f1f23] hover:text-red-400 hover:border-red-900/40 disabled:opacity-40 transition-colors"
                          >
                            {action === 'rejecting' ? '…' : 'reject'}
                          </button>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        )}

        {/* ── Region 3: approved lessons timeline ── */}
        {selected && (
          <section>
            <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest mb-3">
              approved lessons —{' '}
              <span className="text-[#9a9aa0]">{fmtTypology(selected)}</span>
            </p>
            {lessons.length === 0 ? (
              <p className="text-[13px] text-[#5a5a60]">no approved lessons yet</p>
            ) : (
              <div className="space-y-2">
                {lessons.map((l) => (
                  <div
                    key={l.version}
                    className="flex items-start gap-4 p-3 rounded border border-[#1f1f23] bg-[#111114]"
                  >
                    <span className="font-mono text-[10px] text-[#5a5a60] bg-[#0a0a0b] border border-[#1f1f23] rounded px-1.5 py-0.5 shrink-0 mt-0.5">
                      v{l.version}
                    </span>
                    <div className="flex-1 min-w-0">
                      <p className="text-[13px] text-[#ededee] leading-relaxed">{l.lesson}</p>
                      <p className="text-[11px] text-[#3a3a40] mt-1">
                        applied {fmtDate(l.applied_ts)}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

      </div>
    </div>
  );
}
