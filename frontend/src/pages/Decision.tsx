import { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import type { AlertDetail } from '../interfaces/types';
import { getAlert } from '../api/main';
import { OutcomeBadge } from '../components/OutcomeBadge';
import { McpQueryCard } from '../components/McpQueryCard';
import { IconChevronDown, IconChevronUp } from '../components/icons';
import { fmtDate } from '../utils/date';
import { USD } from '../utils/currency';

export default function Decision() {
  const { alertId } = useParams<{ alertId: string }>();
  const [detail, setDetail] = useState<AlertDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [bannerVisible, setBannerVisible] = useState(false);
  const [mcpExpanded, setMcpExpanded] = useState(true);

  useEffect(() => {
    if (!alertId) return;
    setBannerVisible(false);
    setDetail(null);
    setError(null);
    setLoading(true);

    getAlert(alertId)
      .then((d) => {
        setDetail(d);
        setLoading(false);
        // Double rAF so the transition actually fires after paint
        requestAnimationFrame(() => requestAnimationFrame(() => setBannerVisible(true)));
      })
      .catch(() => {
        setError("couldn't load decision — check the alert ID");
        setLoading(false);
      });
  }, [alertId]);

  if (!alertId) {
    return (
      <div className="flex items-center justify-center h-full text-sm text-zinc-600">
        select an alert from the queue to view its reasoning
      </div>
    );
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-sm text-zinc-600">
        loading…
      </div>
    );
  }

  if (error) {
    return (
      <div className="px-6 pt-4 text-sm text-red-400">{error}</div>
    );
  }

  if (!detail?.decision) {
    return (
      <div className="flex items-center justify-center h-full text-sm text-zinc-600">
        no decision found for {alertId}
      </div>
    );
  }

  const { decision, disposition } = detail;

  return (
    <div className="overflow-y-auto h-full py-8 px-6">
      <div className="max-w-2xl mx-auto space-y-8">

        {/* Alert summary */}
        <div className="flex items-baseline gap-4 text-sm text-zinc-500">
          <span className="font-mono text-zinc-400">{detail.id}</span>
          <span className="font-mono text-zinc-300">{USD.format(detail.amount)}</span>
          <span>{detail.typology.replace('_', ' ')}</span>
          <span>{detail.counterparty}</span>
          <span className="font-mono">{detail.counterparty_country}</span>
        </div>

        {/* Outcome banner */}
        <div
          className={`rounded border border-zinc-800 bg-zinc-900/50 p-6 transition-opacity duration-500 ${
            bannerVisible ? 'opacity-100' : 'opacity-0'
          }`}
        >
          <p className="text-xs font-mono text-zinc-600 uppercase tracking-widest mb-3">decision</p>
          <div className="flex items-center gap-4">
            <OutcomeBadge outcome={decision.outcome} size="md" />
            <span className="font-mono text-2xl text-zinc-300">
              {(decision.confidence * 100).toFixed(0)}%
            </span>
            <span className="text-sm text-zinc-600">confidence</span>
          </div>
          <p className="text-xs text-zinc-600 mt-3">{fmtDate(decision.decided_at)}</p>
        </div>

        {/* Reasoning trace */}
        <div>
          <p className="text-xs font-mono text-zinc-600 uppercase tracking-widest mb-4">
            reasoning
          </p>
          <ol className="space-y-3">
            {decision.reasoning.map((step, i) => (
              <li key={i} className="flex items-start gap-4">
                <span className="shrink-0 w-5 h-5 rounded-full border border-zinc-700 flex items-center justify-center font-mono text-[10px] text-zinc-600 mt-0.5">
                  {i + 1}
                </span>
                <p className="text-sm text-zinc-300 leading-relaxed">{step}</p>
              </li>
            ))}
          </ol>
        </div>

        {/* MCP self-queries — default expanded; the second-most-important visual in the demo */}
        <div>
          <button
            onClick={() => setMcpExpanded((e) => !e)}
            className="flex items-center gap-2 text-xs font-mono text-zinc-500 uppercase tracking-widest hover:text-zinc-400 transition-colors mb-4 focus-visible:outline-none"
          >
            {mcpExpanded ? <IconChevronUp /> : <IconChevronDown />}
            what the agent checked about itself
          </button>
          {mcpExpanded && (
            <div className="space-y-3">
              {decision.mcp_queries.map((q, i) => (
                <McpQueryCard key={i} query={q} />
              ))}
            </div>
          )}
        </div>

        {/* Disposition — only shown if it exists */}
        {disposition && (
          <div className="rounded border border-zinc-800 bg-zinc-900/30 p-4">
            <p className="text-xs font-mono text-zinc-600 uppercase tracking-widest mb-2">
              analyst disposition
            </p>
            <div className="flex items-center gap-3">
              <span
                className={`text-sm font-medium ${
                  disposition.analyst_outcome === 'escalated' ? 'text-red-400' : 'text-emerald-400'
                }`}
              >
                {disposition.analyst_outcome}
              </span>
              <span className="text-xs text-zinc-600">{fmtDate(disposition.noted_at)}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
