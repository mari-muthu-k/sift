import { useState, useEffect } from 'react';
import type { Alert, AlertDetail } from '../interfaces/types';
import { getAlerts, getDecisions, getDispositionsList, postDisposition, postAnnotation } from '../api/main';
import { AlertList } from '../components/AlertList';
import { OutcomeBadge } from '../components/OutcomeBadge';
import { fmtCurrency, fmtDate } from '../utils/format';
import { tick, confirm as confirmSound } from '../utils/sounds';

type OutcomeFilter = 'all' | 'route_to_analyst' | 'auto_clear' | 'auto_escalate';
type ReasoningQuality = 'strong' | 'weak' | 'insufficient_evidence';

const OUTCOME_FILTERS: { value: OutcomeFilter; label: string }[] = [
  { value: 'all', label: 'all' },
  { value: 'route_to_analyst', label: 'route to analyst' },
  { value: 'auto_clear', label: 'auto clear' },
  { value: 'auto_escalate', label: 'auto escalate' },
];

const QUALITY_OPTIONS: { value: ReasoningQuality; label: string; hint: string }[] = [
  { value: 'strong', label: 'strong', hint: 'sound reasoning, outcome disagreed' },
  { value: 'weak', label: 'weak', hint: 'reasoning had errors or gaps' },
  { value: 'insufficient_evidence', label: 'insufficient evidence', hint: 'not enough data to decide' },
];

export default function Analyst() {
  const [allDetails, setAllDetails] = useState<AlertDetail[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [outcomeFilter, setOutcomeFilter] = useState<OutcomeFilter>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [disposing, setDisposing] = useState(false);
  const [dismissing, setDismissing] = useState(false);
  const [overridePending, setOverridePending] = useState<{
    outcome: 'cleared' | 'escalated';
    quality: ReasoningQuality | null;
    rationale: string;
  } | null>(null);

  useEffect(() => {
    let mounted = true;
    setLoading(true);

    async function loadAll() {
      try {
        const [alerts, decisions, dispositions] = await Promise.all([
          getAlerts({ status: 'decided' }),
          getDecisions(),
          getDispositionsList(),
        ]);

        const decisionMap = new Map(decisions.map((d) => [d.alert_id, d]));
        const disposedIds = new Set(dispositions.map((d) => d.alert_id));

        const queue: AlertDetail[] = alerts
          .filter((a) => decisionMap.has(a.id) && !disposedIds.has(a.id))
          .map((a) => ({ ...a, decision: decisionMap.get(a.id) }));

        if (mounted) {
          setAllDetails(queue);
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

    loadAll();
    const id = setInterval(loadAll, 30000);
    return () => {
      mounted = false;
      clearInterval(id);
    };
  }, []);

  const selected = allDetails.find((a) => a.id === selectedId) ?? null;
  const dec = selected?.decision;
  const outcome = dec?.outcome ?? null;

  const filtered = allDetails.filter(
    (a) => outcomeFilter === 'all' || a.decision?.outcome === outcomeFilter,
  );

  const handleSelect = (a: Alert) => {
    tick();
    setSelectedId(a.id);
    setOverridePending(null);
  };

  const removeFromQueue = (id: string) => {
    setTimeout(() => {
      setAllDetails((prev) => prev.filter((a) => a.id !== id));
      setSelectedId(null);
      setDismissing(false);
      setOverridePending(null);
    }, 250);
  };

  // Route-to-analyst: direct disposition, no annotation
  const handleDispose = async (dispOutcome: 'cleared' | 'escalated') => {
    if (!selectedId || disposing) return;
    confirmSound();
    setDisposing(true);
    setDismissing(true);
    try {
      await postDisposition(selectedId, dispOutcome);
      removeFromQueue(selectedId);
    } catch {
      setDismissing(false);
    } finally {
      setDisposing(false);
    }
  };

  // Auto-decided: confirm agent's decision (no annotation — analyst agrees)
  const handleConfirm = async () => {
    if (!selectedId || disposing || !dec) return;
    const dispOutcome = dec.outcome === 'auto_clear' ? 'cleared' : 'escalated';
    confirmSound();
    setDisposing(true);
    setDismissing(true);
    try {
      await postDisposition(selectedId, dispOutcome);
      removeFromQueue(selectedId);
    } catch {
      setDismissing(false);
    } finally {
      setDisposing(false);
    }
  };

  // Auto-decided: override agent's decision (annotation required)
  const handleOverrideSubmit = async () => {
    if (!selectedId || !overridePending?.quality || !overridePending.rationale.trim() || disposing) return;
    confirmSound();
    setDisposing(true);
    setDismissing(true);
    try {
      await postDisposition(selectedId, overridePending.outcome, overridePending.rationale.trim());
      // Annotation is best-effort — don't block the disposition
      postAnnotation(selectedId, overridePending.quality).catch(() => {});
      removeFromQueue(selectedId);
    } catch {
      setDismissing(false);
    } finally {
      setDisposing(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-[13px] text-[#5a5a60]">
        loading…
      </div>
    );
  }

  const influentialQuery =
    dec?.mcp_queries.find((q) => q.influenced_decision) ?? dec?.mcp_queries[0];

  return (
    <div className="flex h-full">
      {/* Left column */}
      <div className="w-72 shrink-0 border-r border-[#1f1f23] flex flex-col">
        <div className="p-2.5 border-b border-[#1f1f23] shrink-0">
          <div className="flex flex-wrap gap-1">
            {OUTCOME_FILTERS.map((f) => (
              <button
                key={f.value}
                onClick={() => setOutcomeFilter(f.value)}
                className={`px-2 py-0.5 rounded text-[10px] font-mono border transition-colors ${
                  outcomeFilter === f.value
                    ? 'bg-amber-950 text-amber-400 border-amber-900'
                    : 'bg-transparent text-[#5a5a60] border-[#1f1f23] hover:text-[#9a9aa0]'
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div className="px-3 py-2 text-[11px] text-red-400 bg-red-950/20 border-b border-red-900/20 shrink-0">
            {error}
          </div>
        )}

        <AlertList
          alerts={filtered}
          selectedId={selectedId}
          emptyMessage="no alerts pending review"
          onSelect={handleSelect}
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
                  {fmtCurrency(selected.amount)}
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
                    {selected.typology.replace(/_/g, ' ')}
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

            {/* Agent decision card */}
            {dec && (
              <div className="rounded border border-[#1f1f23] bg-[#111114] p-4 space-y-3">
                <div className="flex items-center gap-3">
                  <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest">
                    agent decision
                  </p>
                  <OutcomeBadge outcome={dec.outcome} size="sm" />
                  <span className="font-mono text-[11px] text-[#5a5a60]">
                    {(dec.confidence * 100).toFixed(0)}%
                  </span>
                </div>

                {/* Full reasoning for auto-decided alerts */}
                {(outcome === 'auto_clear' || outcome === 'auto_escalate') && (
                  <ol className="space-y-2 pt-1">
                    {dec.reasoning.map((step, i) => (
                      <li key={i} className="flex items-start gap-3">
                        <span className="shrink-0 w-4 h-4 rounded-full border border-[#2a2a30] flex items-center justify-center font-mono text-[9px] text-[#5a5a60] mt-0.5">
                          {i + 1}
                        </span>
                        <p className="text-[12px] text-[#9a9aa0] leading-relaxed">{step}</p>
                      </li>
                    ))}
                  </ol>
                )}

                {/* Condensed reasoning for route_to_analyst */}
                {outcome === 'route_to_analyst' && (
                  <>
                    {dec.reasoning[0] && (
                      <div className="space-y-1">
                        <p className="text-[11px] text-[#5a5a60] font-mono uppercase tracking-wide">
                          first
                        </p>
                        <p className="text-[12px] text-[#9a9aa0] leading-relaxed">
                          {dec.reasoning[0]}
                        </p>
                      </div>
                    )}
                    {dec.reasoning.length > 1 && (
                      <div className="space-y-1">
                        <p className="text-[11px] text-[#5a5a60] font-mono uppercase tracking-wide">
                          conclusion
                        </p>
                        <p className="text-[12px] text-[#9a9aa0] leading-relaxed">
                          {dec.reasoning[dec.reasoning.length - 1]}
                        </p>
                      </div>
                    )}
                  </>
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

            {/* Action area — route_to_analyst */}
            {outcome === 'route_to_analyst' && (
              <div className="space-y-2">
                <button
                  onClick={() => handleDispose('cleared')}
                  disabled={disposing}
                  className="w-full h-12 rounded text-[13px] font-medium border border-[#1f1f23] border-l-2 border-l-emerald-700 bg-emerald-950/[.08] text-emerald-400 hover:bg-emerald-950/[.14] hover:border-l-[3px] hover:translate-y-px disabled:opacity-40 transition-all"
                >
                  {disposing ? 'clearing…' : 'clear'}
                </button>
                <button
                  onClick={() => handleDispose('escalated')}
                  disabled={disposing}
                  className="w-full h-12 rounded text-[13px] font-medium border border-[#1f1f23] border-l-2 border-l-red-700 bg-red-950/[.08] text-red-400 hover:bg-red-950/[.14] hover:border-l-[3px] hover:translate-y-px disabled:opacity-40 transition-all"
                >
                  {disposing ? 'escalating…' : 'escalate'}
                </button>
              </div>
            )}

            {/* Action area — auto_clear or auto_escalate (before override initiated) */}
            {(outcome === 'auto_clear' || outcome === 'auto_escalate') && !overridePending && (
              <div className="space-y-2">
                <button
                  onClick={handleConfirm}
                  disabled={disposing}
                  className={`w-full h-12 rounded text-[13px] font-medium border border-[#1f1f23] border-l-2 disabled:opacity-40 transition-all ${
                    outcome === 'auto_clear'
                      ? 'border-l-emerald-700 bg-emerald-950/[.08] text-emerald-400 hover:bg-emerald-950/[.14] hover:border-l-[3px] hover:translate-y-px'
                      : 'border-l-red-700 bg-red-950/[.08] text-red-400 hover:bg-red-950/[.14] hover:border-l-[3px] hover:translate-y-px'
                  }`}
                >
                  {disposing
                    ? 'confirming…'
                    : outcome === 'auto_clear'
                      ? 'confirm auto-clear'
                      : 'confirm auto-escalate'}
                </button>
                <button
                  onClick={() => {
                    tick();
                    setOverridePending({
                      outcome: outcome === 'auto_clear' ? 'escalated' : 'cleared',
                      quality: null,
                      rationale: '',
                    });
                  }}
                  className="w-full h-10 rounded text-[12px] text-[#5a5a60] border border-[#1f1f23] hover:text-amber-400 hover:border-amber-900/50 transition-colors"
                >
                  {outcome === 'auto_clear' ? 'override — escalate' : 'override — clear'}
                </button>
              </div>
            )}

            {/* Reasoning quality picker (shown after override button is clicked) */}
            {overridePending && (
              <div className="rounded border border-[#1f1f23] bg-[#111114] p-4 space-y-3">
                <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest">
                  why was the agent's reasoning wrong?
                </p>
                <div className="space-y-1.5">
                  {QUALITY_OPTIONS.map((opt) => (
                    <button
                      key={opt.value}
                      onClick={() =>
                        setOverridePending((prev) =>
                          prev ? { ...prev, quality: opt.value } : null,
                        )
                      }
                      className={`w-full text-left px-3 py-2.5 rounded border transition-colors ${
                        overridePending.quality === opt.value
                          ? 'border-amber-900 bg-amber-950/30 text-amber-400'
                          : 'border-[#1f1f23] text-[#5a5a60] hover:border-[#2a2a30] hover:text-[#9a9aa0]'
                      }`}
                    >
                      <span className="text-[12px] font-mono">{opt.label}</span>
                      <span className="text-[11px] text-[#5a5a60] ml-2">{opt.hint}</span>
                    </button>
                  ))}
                </div>
                <textarea
                  value={overridePending.rationale}
                  onChange={(e) =>
                    setOverridePending((prev) => prev ? { ...prev, rationale: e.target.value } : null)
                  }
                  placeholder="why are you overriding? (required)"
                  rows={2}
                  className="w-full rounded border border-[#1f1f23] bg-[#0c0c0e] text-[12px] text-[#9a9aa0] placeholder-[#3a3a40] px-2.5 py-2 resize-none focus:outline-none focus:border-amber-900/60"
                />
                <div className="flex gap-2">
                  <button
                    onClick={handleOverrideSubmit}
                    disabled={!overridePending.quality || !overridePending.rationale.trim() || disposing}
                    className="flex-1 h-9 rounded text-[12px] font-medium bg-amber-600 text-amber-50 hover:bg-amber-500 disabled:opacity-40 transition-colors"
                  >
                    {disposing ? 'submitting…' : 'confirm override'}
                  </button>
                  <button
                    onClick={() => {
                      tick();
                      setOverridePending(null);
                    }}
                    className="px-3 h-9 rounded text-[12px] text-[#5a5a60] border border-[#1f1f23] hover:text-[#9a9aa0] transition-colors"
                  >
                    cancel
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
