import { useState, useEffect } from 'react';
import { getAlerts, getDecisions } from '../api/main';
import type { Alert, Decision } from '../interfaces/types';
import { 
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, 
  PieChart, Pie, Cell, AreaChart, Area, CartesianGrid, Legend
} from 'recharts';
import { fmtCurrency, fmtDate, fmtCurrencyShorthand } from '../utils/format';

const COLORS = ['#d97706', '#059669', '#dc2626', '#2563eb', '#7c3aed'];

function formatDuration(minutes: number) {
  if (minutes < 60) return `${Math.round(minutes)}m`;
  const hours = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return `${hours}h ${m}m`;
}

export default function Dashboard() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [alertsData, decisionsData] = await Promise.all([
          getAlerts(),
          getDecisions()
        ]);
        // Sort alerts descending by raised_at date
        alertsData.sort((a, b) => new Date(b.raised_at).getTime() - new Date(a.raised_at).getTime());
        setAlerts(alertsData);
        setDecisions(decisionsData);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-[13px] text-[#5a5a60]">
        <div className="flex gap-1">
          <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-gentle-pulse" style={{ animationDelay: '0ms' }} />
          <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-gentle-pulse" style={{ animationDelay: '200ms' }} />
          <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-gentle-pulse" style={{ animationDelay: '400ms' }} />
        </div>
        <span className="ml-3">loading dashboard...</span>
      </div>
    );
  }

  // KPIs
  const pendingAlerts = alerts.filter(a => a.status === 'pending');
  const totalRiskAmount = pendingAlerts.reduce((sum, a) => sum + a.amount, 0);
  const avgConfidence = decisions.length > 0 
    ? decisions.reduce((sum, d) => sum + d.confidence, 0) / decisions.length 
    : 0;

  const decisionsWithTools = decisions.filter(d => d.mcp_queries && d.mcp_queries.length > 0).length;
  const toolUsageRate = decisions.length > 0 ? decisionsWithTools / decisions.length : 0;

  const decisionsWithAlert = decisions.map(d => ({
    ...d, 
    alert: alerts.find(a => a.id === d.alert_id)
  })).filter(d => d.alert);

  let totalTurnaroundTime = 0;
  decisionsWithAlert.forEach(d => {
    const raised = new Date(d.alert!.raised_at).getTime();
    const decided = new Date(d.decided_at).getTime();
    totalTurnaroundTime += Math.max(0, decided - raised);
  });
  const avgTurnaroundTime = decisionsWithAlert.length > 0 
    ? (totalTurnaroundTime / decisionsWithAlert.length) / (1000 * 60) 
    : 0;

  // Typology distribution
  const typologyCounts = alerts.reduce((acc, alert) => {
    acc[alert.typology] = (acc[alert.typology] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);
  const typologyData = Object.entries(typologyCounts).map(([name, value]) => ({ 
    name: name.replace('_', ' '), 
    value 
  }));

  // Decisions outcomes distribution
  const outcomeCounts = decisions.reduce((acc, d) => {
    acc[d.outcome] = (acc[d.outcome] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);
  const outcomeData = Object.entries(outcomeCounts).map(([name, value]) => ({ name, value }));

  // Top Countries distribution
  const countryCounts = alerts.reduce((acc, alert) => {
    acc[alert.counterparty_country] = (acc[alert.counterparty_country] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);
  const countryData = Object.entries(countryCounts)
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 5); // top 5

  // Alerts over time (by day)
  const alertsByDay = alerts.reduce((acc, alert) => {
    const day = new Date(alert.raised_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    acc[day] = (acc[day] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);
  const timeData = Object.entries(alertsByDay).map(([date, count]) => ({ date, count })).reverse();

  // Recent Alerts
  const recentAlerts = alerts.slice(0, 5);

  return (
    <div className="flex-1 overflow-y-auto p-6 bg-[#0a0a0b]">
      <div className="max-w-6xl mx-auto space-y-6">
        <h1 className="text-2xl font-mono text-[#ededee]">Dashboard Overview</h1>
        
        {/* KPI Cards */}
        <div className="grid grid-cols-3 gap-4">
          <div className="p-4 border border-[#1f1f23] rounded bg-[#111114] shadow-sm">
            <div className="text-[12px] text-[#5a5a60] uppercase tracking-wider mb-1">Total Alerts</div>
            <div className="text-3xl font-mono text-amber-500">{alerts.length}</div>
          </div>
          <div className="p-4 border border-[#1f1f23] rounded bg-[#111114] shadow-sm relative overflow-hidden">
            <div className="text-[12px] text-[#5a5a60] uppercase tracking-wider mb-1">Pending Review</div>
            <div className="text-3xl font-mono text-emerald-500">{pendingAlerts.length}</div>
            <div className="absolute bottom-0 left-0 w-full h-1 bg-emerald-500/20" />
          </div>
          <div className="p-4 border border-[#1f1f23] rounded bg-[#111114] shadow-sm">
            <div className="text-[12px] text-[#5a5a60] uppercase tracking-wider mb-1">Total Risk (Pending)</div>
            <div className="text-3xl font-mono text-rose-500" title={fmtCurrency(totalRiskAmount)}>
              {fmtCurrencyShorthand(totalRiskAmount)}
            </div>
          </div>
          <div className="p-4 border border-[#1f1f23] rounded bg-[#111114] shadow-sm">
            <div className="text-[12px] text-[#5a5a60] uppercase tracking-wider mb-1">Avg AI Confidence</div>
            <div className="text-3xl font-mono text-blue-500">{(avgConfidence * 100).toFixed(1)}%</div>
          </div>
          <div className="p-4 border border-[#1f1f23] rounded bg-[#111114] shadow-sm">
            <div className="text-[12px] text-[#5a5a60] uppercase tracking-wider mb-1">Tool Usage Rate</div>
            <div className="text-3xl font-mono text-purple-500">{(toolUsageRate * 100).toFixed(1)}%</div>
          </div>
          <div className="p-4 border border-[#1f1f23] rounded bg-[#111114] shadow-sm">
            <div className="text-[12px] text-[#5a5a60] uppercase tracking-wider mb-1">Avg Turnaround Time</div>
            <div className="text-3xl font-mono text-[#ededee]">{formatDuration(avgTurnaroundTime)}</div>
          </div>
        </div>

        {/* Charts Row 1 */}
        <div className="grid grid-cols-3 gap-6">
          <div className="col-span-2 p-5 border border-[#1f1f23] rounded bg-[#111114] h-80">
            <h2 className="text-[13px] text-[#ededee] mb-4 font-medium flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-amber-500" />
              Alert Volume Over Time
            </h2>
            <ResponsiveContainer width="100%" height="90%">
              <AreaChart data={timeData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="colorCount" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#d97706" stopOpacity={0.3}/>
                    <stop offset="95%" stopColor="#d97706" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f1f23" vertical={false} />
                <XAxis dataKey="date" stroke="#5a5a60" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke="#5a5a60" fontSize={11} tickLine={false} axisLine={false} />
                <Tooltip 
                  contentStyle={{ backgroundColor: '#0a0a0b', border: '1px solid #1f1f23', borderRadius: '4px', fontSize: '12px', color: '#ededee' }}
                  itemStyle={{ color: '#d97706' }}
                />
                <Area type="monotone" dataKey="count" stroke="#d97706" strokeWidth={2} fillOpacity={1} fill="url(#colorCount)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>

          <div className="col-span-1 p-5 border border-[#1f1f23] rounded bg-[#111114] h-80">
            <h2 className="text-[13px] text-[#ededee] mb-4 font-medium flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-blue-500" />
              Top Counterparty Countries
            </h2>
            <ResponsiveContainer width="100%" height="90%">
              <BarChart data={countryData} layout="vertical" margin={{ top: 0, right: 0, left: 0, bottom: 0 }}>
                <XAxis type="number" hide />
                <YAxis dataKey="name" type="category" width={40} stroke="#5a5a60" fontSize={11} tickLine={false} axisLine={false} />
                <Tooltip 
                  cursor={{fill: '#1f1f23'}} 
                  contentStyle={{ backgroundColor: '#0a0a0b', border: '1px solid #1f1f23', borderRadius: '4px', fontSize: '12px', color: '#ededee' }} 
                />
                <Bar dataKey="value" fill="#2563eb" radius={[0, 4, 4, 0]} barSize={20} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Charts Row 2 */}
        <div className="grid grid-cols-3 gap-6">
          <div className="col-span-1 p-5 border border-[#1f1f23] rounded bg-[#111114] h-80">
            <h2 className="text-[13px] text-[#ededee] mb-4 font-medium flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-500" />
              Decisions by Outcome
            </h2>
            <ResponsiveContainer width="100%" height="90%">
              <PieChart>
                <Pie
                  data={outcomeData}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={80}
                  paddingAngle={5}
                  dataKey="value"
                  stroke="none"
                >
                  {outcomeData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip 
                  contentStyle={{ backgroundColor: '#0a0a0b', border: '1px solid #1f1f23', borderRadius: '4px', fontSize: '12px', color: '#ededee' }} 
                />
                <Legend iconType="circle" wrapperStyle={{ fontSize: '11px', color: '#9a9aa0' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>

          <div className="col-span-2 p-5 border border-[#1f1f23] rounded bg-[#111114] h-80 flex flex-col">
            <h2 className="text-[13px] text-[#ededee] mb-4 font-medium">Recent Alerts</h2>
            <div className="flex-1 overflow-auto -mx-5 px-5">
              <table className="w-full text-left text-[13px]">
                <thead className="text-[#5a5a60] sticky top-0 bg-[#111114] z-10 border-b border-[#1f1f23]">
                  <tr>
                    <th className="pb-2 font-normal">ID</th>
                    <th className="pb-2 font-normal">Amount</th>
                    <th className="pb-2 font-normal">Typology</th>
                    <th className="pb-2 font-normal">Date</th>
                    <th className="pb-2 font-normal">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1f1f23]/50">
                  {recentAlerts.map(alert => (
                    <tr key={alert.id} className="hover:bg-[#1a1a1f] transition-colors">
                      <td className="py-2.5 font-mono text-[#9a9aa0]" title={alert.id}>{alert.id.slice(0, 8)}...</td>
                      <td className="py-2.5 font-mono text-[#ededee]" title={fmtCurrency(alert.amount)}>
                        {fmtCurrencyShorthand(alert.amount)}
                      </td>
                      <td className="py-2.5 text-[#ededee]">{alert.typology.replace(/_/g, ' ')}</td>
                      <td className="py-2.5 text-[#9a9aa0]">{fmtDate(alert.raised_at)}</td>
                      <td className="py-2.5">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-mono border ${
                          alert.status === 'pending' 
                            ? 'bg-emerald-950 text-emerald-400 border-emerald-900' 
                            : 'bg-[#1f1f23] text-[#9a9aa0] border-[#2f2f36]'
                        }`}>
                          {alert.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {recentAlerts.length === 0 && (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-[#5a5a60]">No alerts found</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}
