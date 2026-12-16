import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Brain,
  Rocket,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { fetchDashboard } from '../services/api';

export default function Overview() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    fetchDashboard()
      .then(setData)
      .catch((err) => setError(err?.message || 'Failed to load dashboard'));
  }, []);

  if (error) {
    return (
      <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
        Backend connection error: {error}
      </div>
    );
  }

  if (!data) {
    return <div className="text-sm text-slate-400">Loading SentinelGuard command view...</div>;
  }

  const { metrics, service_health, deployment_risk_breakdown, recent_deployments, recent_incidents } = data;

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between flex-wrap gap-4">
        <div>
          <h2 className="text-xl font-bold text-white">SentinelGuard Intelligence Loop</h2>
          <p className="text-sm text-slate-400 mt-1">
            Predict deployment risks, investigate incidents with historical evidence, and retain verified outcomes.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/deployments"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-xs transition-colors"
          >
            <Rocket className="w-4 h-4" />
            Analyze Deployment
          </Link>
          <Link
            to="/incidents"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg border border-slate-700 bg-slate-900 hover:bg-slate-800 text-slate-100 font-semibold text-xs transition-colors"
          >
            <ShieldAlert className="w-4 h-4 text-amber-400" />
            Simulate Incident
          </Link>
        </div>
      </div>

      {/* Real backend-derived KPI cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs text-slate-400 flex items-center justify-between">
            <span>Total Incidents</span>
            <ShieldAlert className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-2xl font-bold text-white mt-2">{metrics.total_incidents}</div>
          <div className="text-xs text-slate-400 mt-1">{metrics.active_incidents} investigating</div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs text-slate-400 flex items-center justify-between">
            <span>Verified Lessons</span>
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-2xl font-bold text-emerald-300 mt-2">{metrics.verified_lessons}</div>
          <div className="text-xs text-slate-400 mt-1">
            {metrics.retained_in_hindsight} synced to Hindsight
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs text-slate-400 flex items-center justify-between">
            <span>Deployments Analyzed</span>
            <Rocket className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="text-2xl font-bold text-white mt-2">{metrics.total_deployments}</div>
          <div className="text-xs text-slate-400 mt-1">
            {metrics.high_risk_deployments} elevated/high risk
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs text-slate-400 flex items-center justify-between">
            <span>Services Monitored</span>
            <Brain className="w-4 h-4 text-indigo-400" />
          </div>
          <div className="text-2xl font-bold text-white mt-2">{service_health.length}</div>
          <div className="text-xs text-slate-400 mt-1">Payment · Auth · Order</div>
        </div>
      </div>

      {/* Service Health + Risk Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Activity className="w-4 h-4 text-cyan-400" />
            Service Health Matrix (SQLite Operational State)
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {service_health.map((svc) => (
              <div
                key={svc.service}
                className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-2"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-slate-100">{svc.service}</span>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase ${
                      svc.status === 'healthy'
                        ? 'bg-emerald-500/15 text-emerald-300'
                        : 'bg-amber-500/15 text-amber-300'
                    }`}
                  >
                    {svc.status}
                  </span>
                </div>
                <div className="text-xs text-slate-400 space-y-0.5">
                  <div>Incidents: {svc.total_incidents} ({svc.open_incidents} open)</div>
                  <div>Deployments: {svc.deployments_count}</div>
                  <div>Latest Risk: {svc.latest_risk_level}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-2">
          <div className="text-sm font-semibold text-white">Deployment Risk Distribution</div>
          <div className="h-40">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={deployment_risk_breakdown}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="value" fill="#22d3ee" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent lists */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Recent Deployments</h3>
            <Link to="/deployments" className="text-xs text-cyan-400 inline-flex items-center gap-1">
              Open Analyzer <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          <div className="space-y-2">
            {recent_deployments.map((d) => (
              <div
                key={d.deployment_id}
                className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
              >
                <div>
                  <span className="font-mono font-semibold text-cyan-300">{d.version}</span>
                  <span className="text-slate-400"> · {d.service}</span>
                </div>
                <span className="font-semibold text-slate-200">
                  {d.risk_level} ({d.risk_score})
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Recent Incidents</h3>
            <Link to="/incidents" className="text-xs text-cyan-400 inline-flex items-center gap-1">
              View All <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          <div className="space-y-2">
            {recent_incidents.map((inc) => (
              <Link
                key={inc.incident_id}
                to={`/incidents/${inc.incident_id}`}
                className="flex items-center justify-between rounded-lg border border-slate-800 hover:border-cyan-500/40 bg-slate-950/70 px-3 py-2 text-xs"
              >
                <div className="truncate pr-3">
                  <span className="font-mono font-semibold text-cyan-300">{inc.incident_id}</span>
                  <span className="text-slate-300"> · {inc.symptom}</span>
                </div>
                <span className="text-slate-400 shrink-0 uppercase">{inc.status}</span>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
