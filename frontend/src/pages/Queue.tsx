import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import type { Alert, AlertDetail, Decision } from '../interfaces/types';
import { getAlerts, getAlert, postDecision } from '../api/main';
import { AlertList } from '../components/AlertList';
import { OutcomeBadge } from '../components/OutcomeBadge';
import { fmtDate } from '../utils/date';
import { USD } from '../utils/currency';
import { tick, alertSound, confirm as confirmSound } from '../utils/sounds';

const THINKING_STEPS = [
  'checking sanctions list…',
  'analyzing transaction pattern…',
  'querying recent track record…',
  'checking calibration…',
] as const;

const STEP_MS = 2000;
const MIN_DISPLAY_MS = THINKING_STEPS.length * STEP_MS;
const PROGRESS_MS = 8000;

const TYPOLOGIES = ['structuring', 'layering', 'shell_company', 'smurfing'] as const;

export default function Queue() {
  const navigate = useNavigate();

  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [animatingIds, setAnimatingIds] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [refetch, setRefetch] = useState(0);

  const [typologyFilter, setTypologyFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState<'all' | 'pending' | 'decided'>('all');

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [activeDecision, setActiveDecision] = useState<Decision | null>(null);
  const [activeDisposition, setActiveDisposition] = useState<AlertDetail['disposition'] | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [thinking, setThinking] = useState(false);
  const [thinkingStep, setThinkingStep] = useState(0);
  const [thinkingVisible, setThinkingVisible] = useState(true);
  const [decisionVisible, setDecisionVisible] = useState(false);
  const [decisionFlash, setDecisionFlash] = useState(false);

  const [shimmerKey, setShimmerKey] = useState(0);
  const [progressPct, setProgressPct] = useState(0);
  const [progressVisible, setProgressVisible] = useState(false);

  const isInitialLoad = useRef(true);
  const prevAlertIds = useRef<Set<string>>(new Set());

  // Trigger shimmer when a pending alert is newly selected
  useEffect(() => {
    const a = alerts.find((x) => x.id === selectedId);
    if (a?.status === 'pending' && !thinking && !activeDecision) {
      setShimmerKey((k) => k + 1);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  useEffect(() => {
    let mounted = true;

    async function load() {
      try {
        const data = await getAlerts();
        if (!mounted) return;

        if (isInitialLoad.current) {
          prevAlertIds.current = new Set(data.map((a) => a.id));
          isInitialLoad.current = false;
        } else {
          const newIds = data
            .filter((a) => !prevAlertIds.current.has(a.id))
            .map((a) => a.id);
          if (newIds.length > 0) {
            alertSound();
            const s = new Set(newIds);
            setAnimatingIds(s);
            setTimeout(() => setAnimatingIds(new Set()), 600);
          }
          prevAlertIds.current = new Set(data.map((a) => a.id));
        }

        setAlerts(data);
        setError(null);
      } catch {
        if (mounted) setError("couldn't load alerts — retrying in 8s");
      }
    }

    load();
    const id = setInterval(load, 8000);
    return () => {
      mounted = false;
      clearInterval(id);
    };
  }, [refetch]);

  useEffect(() => {
    if (!thinking) return;
    setThinkingStep(0);
    setThinkingVisible(true);

    let step = 0;
    const id = setInterval(() => {
      setThinkingVisible(false);
      setTimeout(() => {
        step = (step + 1) % THINKING_STEPS.length;
        setThinkingStep(step);
        setThinkingVisible(true);
      }, 180);
    }, STEP_MS);

    return () => clearInterval(id);
  }, [thinking]);

  const handleSelect = async (alert: Alert) => {
    if (selectedId === alert.id) return;
    tick();
    setSelectedId(alert.id);
    setActiveDecision(null);
    setActiveDisposition(null);
    setDecisionVisible(false);
    setThinking(false);
    setProgressVisible(false);
    setProgressPct(0);

    if (alert.status === 'decided') {
      setDetailLoading(true);
      try {
        const detail = await getAlert(alert.id);
        setActiveDecision(detail.decision ?? null);
        setActiveDisposition(detail.disposition ?? null);
        setDecisionVisible(true);
      } catch {
        // fail silently; user can click again
      } finally {
        setDetailLoading(false);
      }
    }
  };

  const handleProcess = async () => {
    if (!selectedAlert || thinking) return;
    setThinking(true);
    setActiveDecision(null);
    setDecisionVisible(false);
    setShimmerKey(0);

    setProgressPct(0);
    setProgressVisible(true);
    requestAnimationFrame(() => requestAnimationFrame(() => setProgressPct(100)));

    const start = Date.now();

    try {
      const result = await postDecision(selectedAlert.id);
      const elapsed = Date.now() - start;
      const wait = Math.max(0, MIN_DISPLAY_MS - elapsed);

      setTimeout(() => {
        confirmSound();
        setThinking(false);
        setProgressVisible(false);
        setProgressPct(0);
        setActiveDecision(result);
        requestAnimationFrame(() =>
          requestAnimationFrame(() => {
            setDecisionVisible(true);
            setDecisionFlash(true);
            setTimeout(() => setDecisionFlash(false), 700);
          }),
        );
        setRefetch((r) => r + 1);
      }, wait);
    } catch {
      setThinking(false);
      setProgressVisible(false);
      setProgressPct(0);
      setError("couldn't process alert — try again");
    }
  };

  const selectedAlert = alerts.find((a) => a.id === selectedId) ?? null;
  const isPending = selectedAlert?.status === 'pending';

  const filtered = alerts.filter((a) => {
    if (typologyFilter !== 'all' && a.typology !== typologyFilter) return false;
    if (statusFilter !== 'all' && a.status !== statusFilter) return false;
    return true;
  });

  return (
    <div className="flex h-full">
      {/* Left column */}
      <div className="w-72 shrink-0 border-r border-[#1f1f23] flex flex-col">
        {/* Filter chips */}
        <div className="p-2.5 border-b border-[#1f1f23] shrink-0 space-y-1.5">
          <div className="flex flex-wrap gap-1">
            <button
              onClick={() => setTypologyFilter('all')}
              className={`px-2 py-0.5 rounded text-[10px] font-mono border transition-colors ${
                typologyFilter === 'all'
                  ? 'bg-amber-950 text-amber-400 border-amber-900'
                  : 'bg-transparent text-[#5a5a60] border-[#1f1f23] hover:text-[#9a9aa0]'
              }`}
            >
              all
            </button>
            {TYPOLOGIES.map((t) => (
              <button
                key={t}
                onClick={() => setTypologyFilter(typologyFilter === t ? 'all' : t)}
                className={`px-2 py-0.5 rounded text-[10px] font-mono border transition-colors ${
                  typologyFilter === t
                    ? 'bg-amber-950 text-amber-400 border-amber-900'
                    : 'bg-transparent text-[#5a5a60] border-[#1f1f23] hover:text-[#9a9aa0]'
                }`}
              >
                {t.replace('_', ' ')}
              </button>
            ))}
          </div>
          <div className="flex gap-1">
            {(['all', 'pending', 'decided'] as const).map((s) => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={`px-2 py-0.5 rounded text-[10px] font-mono border transition-colors ${
                  statusFilter === s
                    ? 'bg-[#1f1f23] text-[#9a9aa0] border-[#2a2a30]'
                    : 'bg-transparent text-[#5a5a60] border-[#1f1f23] hover:text-[#9a9aa0]'
                }`}
              >
                {s}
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
          animatingIds={animatingIds}
          onSelect={handleSelect}
        />
      </div>

      {/* Right column */}
      <div className="flex-1 flex flex-col relative overflow-hidden">
        {/* Decision border flash overlay */}
        {decisionFlash && (
          <div className="pointer-events-none absolute inset-0 border-2 border-amber-500/60 rounded animate-border-flash z-10" />
        )}

        <div className="flex-1 overflow-y-auto p-6">
          {!selectedAlert ? (
            <div className="flex items-center justify-center h-full text-[13px] text-[#5a5a60]">
              select an alert to view details
            </div>
          ) : (
            <div className="max-w-xl">
              {/* Alert metadata */}
              <div className="mb-7">
                <div className="flex items-baseline gap-4 mb-3">
                  <span className="font-mono text-[13px] text-[#5a5a60]">{selectedAlert.id}</span>
                  <span className="font-mono text-2xl text-[#ededee]">
                    {USD.format(selectedAlert.amount)}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-x-6 gap-y-2 text-[13px]">
                  <div>
                    <span className="text-[#5a5a60]">customer</span>{' '}
                    <span className="font-mono text-[#9a9aa0] ml-1">{selectedAlert.customer_id}</span>
                  </div>
                  <div>
                    <span className="text-[#5a5a60]">typology</span>{' '}
                    <span className="text-[#9a9aa0] ml-1">
                      {selectedAlert.typology.replace('_', ' ')}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#5a5a60]">counterparty</span>{' '}
                    <span className="text-[#9a9aa0] ml-1">{selectedAlert.counterparty}</span>
                  </div>
                  <div>
                    <span className="text-[#5a5a60]">country</span>{' '}
                    <span className="font-mono text-[#9a9aa0] ml-1">
                      {selectedAlert.counterparty_country}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#5a5a60]">baseline avg</span>{' '}
                    <span className="font-mono text-[#9a9aa0] ml-1">
                      {USD.format(selectedAlert.customer_baseline_avg)}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#5a5a60]">raised</span>{' '}
                    <span className="text-[#9a9aa0] ml-1">{fmtDate(selectedAlert.raised_at)}</span>
                  </div>
                </div>
              </div>

              {/* Action area */}
              {detailLoading && (
                <p className="text-[13px] text-[#5a5a60]">loading decision…</p>
              )}

              {!detailLoading && !thinking && !activeDecision && (
                <button
                  onClick={handleProcess}
                  disabled={!isPending}
                  className="relative w-full h-11 rounded bg-amber-600 text-amber-50 text-[13px] font-medium hover:bg-amber-500 disabled:opacity-40 disabled:cursor-not-allowed transition-colors overflow-hidden focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-500"
                >
                  {isPending ? 'process alert' : 'already decided'}
                  {shimmerKey > 0 && (
                    <span
                      key={shimmerKey}
                      className="animate-shimmer absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/10 to-transparent pointer-events-none"
                      onAnimationEnd={() => setShimmerKey(0)}
                    />
                  )}
                </button>
              )}

              {thinking && (
                <div className="flex items-center gap-3 py-1">
                  <div className="flex gap-1">
                    {[0, 1, 2].map((i) => (
                      <span
                        key={i}
                        className="w-1 h-1 rounded-full bg-amber-500 animate-gentle-pulse"
                        style={{ animationDelay: `${i * 200}ms` }}
                      />
                    ))}
                  </div>
                  <span
                    className={`text-[13px] text-[#9a9aa0] transition-opacity duration-[180ms] ${
                      thinkingVisible ? 'opacity-100' : 'opacity-0'
                    }`}
                  >
                    {THINKING_STEPS[thinkingStep]}
                  </span>
                </div>
              )}

              {activeDecision && (
                <div
                  className={`mt-2 transition-opacity duration-500 ${
                    decisionVisible ? 'opacity-100' : 'opacity-0'
                  }`}
                >
                  <div className="flex items-center gap-4 mb-3">
                    <OutcomeBadge outcome={activeDecision.outcome} />
                    <span className="font-mono text-[13px] text-[#5a5a60]">
                      {(activeDecision.confidence * 100).toFixed(0)}% confidence
                    </span>
                  </div>

                  {activeDisposition && (
                    <p className="text-[12px] text-[#5a5a60] mb-3">
                      disposition:{' '}
                      <span
                        className={
                          activeDisposition.analyst_outcome === 'escalated'
                            ? 'text-red-400'
                            : 'text-emerald-400'
                        }
                      >
                        {activeDisposition.analyst_outcome}
                      </span>
                    </p>
                  )}

                  <button
                    onClick={() => navigate(`/decision/${activeDecision.alert_id}`)}
                    className="text-[13px] text-amber-400 hover:text-amber-300 transition-colors flex items-center gap-1.5"
                  >
                    view full reasoning
                    <span aria-hidden="true">→</span>
                  </button>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Progress bar — bottom of right panel */}
        <div className={`shrink-0 h-0.5 bg-[#111114] transition-opacity duration-300 ${progressVisible ? 'opacity-100' : 'opacity-0'}`}>
          <div
            className="h-full bg-amber-500"
            style={{
              width: `${progressPct}%`,
              transition: progressPct > 0 ? `width ${PROGRESS_MS}ms linear` : 'none',
            }}
          />
        </div>
      </div>
    </div>
  );
}
