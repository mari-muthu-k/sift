import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import type { Alert, AlertDetail, Decision } from '../interfaces/types';
import { getAlerts, getAlert, postDecision } from '../api/main';
import { AlertList } from '../components/AlertList';
import { OutcomeBadge } from '../components/OutcomeBadge';
import { fmtDate } from '../utils/date';
import { USD } from '../utils/currency';

// polling every 8s rather than websocket because the demo doesn't need real-time push
// TODO: replace with SSE if we get time

const THINKING_STEPS = [
  'checking sanctions list…',
  'analyzing transaction pattern…',
  'querying recent track record…',
  'checking calibration…',
] as const;

const STEP_MS = 2000;
const MIN_DISPLAY_MS = THINKING_STEPS.length * STEP_MS;

export default function Queue() {
  const navigate = useNavigate();

  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [animatingIds, setAnimatingIds] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [refetch, setRefetch] = useState(0);

  const [typologyFilter, setTypologyFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [activeDecision, setActiveDecision] = useState<Decision | null>(null);
  const [activeDisposition, setActiveDisposition] = useState<AlertDetail['disposition'] | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [thinking, setThinking] = useState(false);
  const [thinkingStep, setThinkingStep] = useState(0);
  const [thinkingVisible, setThinkingVisible] = useState(true);
  const [decisionVisible, setDecisionVisible] = useState(false);

  const isInitialLoad = useRef(true);
  const prevAlertIds = useRef<Set<string>>(new Set());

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
    setSelectedId(alert.id);
    setActiveDecision(null);
    setActiveDisposition(null);
    setDecisionVisible(false);
    setThinking(false);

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

    const start = Date.now();

    try {
      const result = await postDecision(selectedAlert.id);
      const elapsed = Date.now() - start;
      const wait = Math.max(0, MIN_DISPLAY_MS - elapsed);

      setTimeout(() => {
        setThinking(false);
        setActiveDecision(result);
        requestAnimationFrame(() => requestAnimationFrame(() => setDecisionVisible(true)));
        setRefetch((r) => r + 1);
      }, wait);
    } catch {
      setThinking(false);
      setError("couldn't process alert — try again");
    }
  };

  const selectedAlert = alerts.find((a) => a.id === selectedId) ?? null;

  const filtered = alerts.filter((a) => {
    if (typologyFilter !== 'all' && a.typology !== typologyFilter) return false;
    if (statusFilter !== 'all' && a.status !== statusFilter) return false;
    return true;
  });

  return (
    <div className="flex h-full">
      {/* Left column */}
      <div className="w-72 shrink-0 border-r border-zinc-800 flex flex-col">
        <div className="flex gap-2 p-3 border-b border-zinc-800 shrink-0">
          <select
            value={typologyFilter}
            onChange={(e) => setTypologyFilter(e.target.value)}
            className="flex-1 min-w-0 bg-zinc-900 border border-zinc-700 rounded px-2 py-1.5 text-xs text-zinc-300 focus:outline-none focus:border-zinc-600"
          >
            <option value="all">all typologies</option>
            <option value="structuring">structuring</option>
            <option value="layering">layering</option>
            <option value="shell_company">shell company</option>
            <option value="smurfing">smurfing</option>
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="bg-zinc-900 border border-zinc-700 rounded px-2 py-1.5 text-xs text-zinc-300 focus:outline-none focus:border-zinc-600"
          >
            <option value="all">all</option>
            <option value="pending">pending</option>
            <option value="decided">decided</option>
          </select>
        </div>

        {error && (
          <div className="px-3 py-2 text-xs text-red-400 bg-red-950/20 border-b border-red-900/20 shrink-0">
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
      <div className="flex-1 overflow-y-auto p-6">
        {!selectedAlert ? (
          <div className="flex items-center justify-center h-full text-sm text-zinc-600">
            select an alert to view details
          </div>
        ) : (
          <div className="max-w-xl">
            {/* Alert metadata */}
            <div className="mb-7">
              <div className="flex items-baseline gap-4 mb-3">
                <span className="font-mono text-base text-zinc-400">{selectedAlert.id}</span>
                <span className="font-mono text-2xl text-zinc-100">
                  {USD.format(selectedAlert.amount)}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm">
                <div>
                  <span className="text-zinc-600">customer</span>{' '}
                  <span className="font-mono text-zinc-400 ml-1">{selectedAlert.customer_id}</span>
                </div>
                <div>
                  <span className="text-zinc-600">typology</span>{' '}
                  <span className="text-zinc-400 ml-1">
                    {selectedAlert.typology.replace('_', ' ')}
                  </span>
                </div>
                <div>
                  <span className="text-zinc-600">counterparty</span>{' '}
                  <span className="text-zinc-400 ml-1">{selectedAlert.counterparty}</span>
                </div>
                <div>
                  <span className="text-zinc-600">country</span>{' '}
                  <span className="font-mono text-zinc-400 ml-1">
                    {selectedAlert.counterparty_country}
                  </span>
                </div>
                <div>
                  <span className="text-zinc-600">baseline avg</span>{' '}
                  <span className="font-mono text-zinc-400 ml-1">
                    {USD.format(selectedAlert.customer_baseline_avg)}
                  </span>
                </div>
                <div>
                  <span className="text-zinc-600">raised</span>{' '}
                  <span className="text-zinc-400 ml-1">{fmtDate(selectedAlert.raised_at)}</span>
                </div>
              </div>
            </div>

            {/* Action area */}
            {detailLoading && (
              <p className="text-sm text-zinc-600">loading decision…</p>
            )}

            {!detailLoading && !thinking && !activeDecision && (
              <button
                onClick={handleProcess}
                disabled={selectedAlert.status !== 'pending'}
                className="px-6 py-2.5 rounded bg-amber-600 text-amber-50 text-sm font-medium hover:bg-amber-500 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                {selectedAlert.status === 'pending' ? 'process alert' : 'already decided'}
              </button>
            )}

            {thinking && (
              <div className="flex items-center gap-3 py-1">
                <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse shrink-0" />
                <span
                  className={`text-sm text-zinc-300 transition-opacity duration-[180ms] ${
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
                  <span className="font-mono text-sm text-zinc-500">
                    {(activeDecision.confidence * 100).toFixed(0)}% confidence
                  </span>
                </div>

                {activeDisposition && (
                  <p className="text-xs text-zinc-600 mb-3">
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
                  className="text-sm text-amber-400 hover:text-amber-300 transition-colors flex items-center gap-1.5"
                >
                  view full reasoning
                  <span aria-hidden="true">→</span>
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
