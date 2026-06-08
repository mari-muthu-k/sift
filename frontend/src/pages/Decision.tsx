import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import type { Alert, AlertDetail } from '../interfaces/types';
import { getAlerts, getAlert } from '../api/main';
import { AlertList } from '../components/AlertList';
import { OutcomeBadge } from '../components/OutcomeBadge';
import { McpQueryCard } from '../components/McpQueryCard';
import { IconCheck, IconCopy } from '../components/icons';
import { fmtCurrency, fmtDate } from '../utils/format';
import { tick, alertSound } from '../utils/sounds';
import { useToast } from '../utils/useToast';

const TYPOLOGIES = ['structuring', 'layering', 'shell_company', 'smurfing'] as const;

export default function Decision() {
  const { alertId } = useParams<{ alertId: string }>();
  const navigate = useNavigate();
  const toast = useToast();

  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [animatingIds, setAnimatingIds] = useState<Set<string>>(new Set());
  const [listError, setListError] = useState<string | null>(null);
  const [typologyFilter, setTypologyFilter] = useState('all');
  const isInitialLoad = useRef(true);
  const prevAlertIds = useRef<Set<string>>(new Set());

  const [detail, setDetail] = useState<AlertDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [bannerVisible, setBannerVisible] = useState(false);
  const [visibleSteps, setVisibleSteps] = useState(0);
  const [confWidth, setConfWidth] = useState(0);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let mounted = true;

    async function load() {
      try {
        const data = await getAlerts({ status: 'decided' });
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
        setListError(null);
      } catch {
        if (mounted) setListError("couldn't load alerts — retrying in 8s");
      }
    }

    load();
    const id = setInterval(load, 30000);

    return () => {
      mounted = false;
      clearInterval(id);
    };
  }, []);

  useEffect(() => {
    if (!alertId) {
      setDetail(null);
      setDetailError(null);
      return;
    }
    setBannerVisible(false);
    setVisibleSteps(0);
    setConfWidth(0);
    setDetail(null);
    setDetailError(null);
    setLoading(true);

    getAlert(alertId)
      .then((d) => {
        setDetail(d);
        setLoading(false);
        requestAnimationFrame(() =>
          requestAnimationFrame(() => {
            setBannerVisible(true);
            setConfWidth((d.decision?.confidence ?? 0) * 100);
          }),
        );
      })
      .catch(() => {
        setDetailError("couldn't load decision — check the alert ID");
        setLoading(false);
      });
  }, [alertId]);

  useEffect(() => {
    if (!detail?.decision) return;
    setVisibleSteps(0);
    const steps = detail.decision.reasoning.length;
    let i = 0;
    const timer = setInterval(() => {
      i++;
      setVisibleSteps(i);
      if (i >= steps) clearInterval(timer);
    }, 150);
    return () => clearInterval(timer);
  }, [detail?.decision?.alert_id]);

  const handleSelect = (alert: Alert) => {
    tick();
    navigate(`/decision/${alert.id}`);
  };

  const handleCopy = () => {
    tick();
    navigator.clipboard.writeText(window.location.href).catch(() => {});
    setCopied(true);
    toast('link copied');
    setTimeout(() => setCopied(false), 2000);
  };

  const filtered = alerts.filter(
    (a) => typologyFilter === 'all' || a.typology === typologyFilter,
  );

  function renderDetail() {
    if (!alertId) {
      return (
        <div className="flex items-center justify-center h-full text-[13px] text-[#5a5a60]">
          select an alert to view its reasoning
        </div>
      );
    }

    if (loading) {
      return (
        <div className="flex items-center justify-center h-full text-[13px] text-[#5a5a60]">
          loading…
        </div>
      );
    }

    if (detailError) {
      return <div className="px-6 pt-4 text-[13px] text-red-400">{detailError}</div>;
    }

    if (!detail?.decision) {
      return (
        <div className="flex items-center justify-center h-full text-[13px] text-[#5a5a60]">
          no decision found for {alertId}
        </div>
      );
    }

    const { decision, disposition } = detail;
    const hasInfluenced = decision.mcp_queries.some((q) => q.influenced_decision);

    return (
      <div className="overflow-y-auto h-full py-8 px-6">
        <div className="max-w-2xl mx-auto space-y-8">
          <div className="flex items-start justify-between gap-4">
            <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1 text-[13px] text-[#5a5a60]">
              <span className="font-mono text-[#9a9aa0]">{detail.id}</span>
              <span className="font-mono text-[#ededee]">{fmtCurrency(detail.amount)}</span>
              <span>{detail.typology.replace(/_/g, ' ')}</span>
              <span>{detail.counterparty}</span>
              <span className="font-mono">{detail.counterparty_country}</span>
            </div>
            <button
              onClick={handleCopy}
              aria-label="copy link to this decision"
              className="shrink-0 flex items-center gap-1.5 px-2 py-1 rounded text-[11px] text-[#5a5a60] border border-[#1f1f23] hover:text-[#9a9aa0] hover:border-[#2a2a30] transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-amber-600"
            >
              {copied ? <IconCheck className="text-emerald-400" /> : <IconCopy />}
              {copied ? 'copied' : 'link'}
            </button>
          </div>

          <div
            className={`rounded border border-[#1f1f23] bg-[#111114] p-5 transition-opacity duration-500 ${
              bannerVisible ? 'opacity-100' : 'opacity-0'
            }`}
          >
            <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest mb-3">
              decision
            </p>
            <div className="flex items-center gap-4 mb-4">
              <OutcomeBadge outcome={decision.outcome} size="md" />
              <span className="font-mono text-2xl text-[#ededee]">
                {(decision.confidence * 100).toFixed(0)}%
              </span>
              <span className="text-[13px] text-[#5a5a60]">confidence</span>
            </div>

            <div className="h-0.5 bg-[#1f1f23] rounded-full overflow-hidden mb-3">
              <div
                className="h-full bg-amber-500 rounded-full"
                style={{ width: `${confWidth}%`, transition: 'width 600ms ease-out' }}
              />
            </div>

            {hasInfluenced && (
              <p className="text-[11px] text-amber-400/70 font-mono">
                self-check influenced this decision
              </p>
            )}
            <p className="text-[11px] text-[#5a5a60] mt-1">{fmtDate(decision.decided_at)}</p>
          </div>

          <div>
            <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest mb-4">
              reasoning
            </p>
            <ol className="space-y-3">
              {decision.reasoning.map((step, i) => (
                <li
                  key={i}
                  className={`flex items-start gap-4 transition-all duration-300 ${
                    i < visibleSteps ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-1'
                  }`}
                >
                  <span className="shrink-0 w-5 h-5 rounded-full border border-[#2a2a30] flex items-center justify-center font-mono text-[10px] text-[#5a5a60] mt-0.5">
                    {i + 1}
                  </span>
                  <p className="text-[13px] text-[#9a9aa0] leading-relaxed">{step}</p>
                </li>
              ))}
            </ol>
          </div>

          <div>
            <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest mb-3">
              what the agent checked about itself
            </p>
            <div className="space-y-2">
              {decision.mcp_queries.map((q, i) => (
                <McpQueryCard key={i} query={q} alertId={detail.id} />
              ))}
            </div>
          </div>

          {disposition && (
            <div className="rounded border border-[#1f1f23] bg-[#111114] p-4">
              <p className="text-[10px] font-mono text-[#5a5a60] uppercase tracking-widest mb-2">
                analyst disposition
              </p>
              <div className="flex items-center gap-3">
                <span
                  className={`text-[13px] font-medium ${
                    disposition.analyst_outcome === 'escalated'
                      ? 'text-red-400'
                      : 'text-emerald-400'
                  }`}
                >
                  {disposition.analyst_outcome}
                </span>
                <span className="text-[11px] text-[#5a5a60]">{fmtDate(disposition.noted_at)}</span>
              </div>
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-full">
      <div className="w-72 shrink-0 border-r border-[#1f1f23] flex flex-col">
        <div className="p-2.5 border-b border-[#1f1f23] shrink-0">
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
        </div>

        {listError && (
          <div className="px-3 py-2 text-[11px] text-red-400 bg-red-950/20 border-b border-red-900/20 shrink-0">
            {listError}
          </div>
        )}

        <AlertList
          alerts={filtered}
          selectedId={alertId ?? null}
          animatingIds={animatingIds}
          emptyMessage="no decided alerts"
          onSelect={handleSelect}
        />
      </div>

      <div className="flex-1 overflow-hidden">
        {renderDetail()}
      </div>
    </div>
  );
}
