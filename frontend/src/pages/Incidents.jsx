import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Flame } from 'lucide-react';
import IncidentCard from '../components/IncidentCard';
import { fetchIncidents, simulateIncident } from '../services/api';

export default function Incidents({ memoryEnabled, onUpdateInspector }) {
  const [incidents, setIncidents] = useState([]);
  const [service, setService] = useState('payment-service');
  const [severity, setSeverity] = useState('high');
  const [deployment, setDeployment] = useState('payment-v2.4');
  const [symptom, setSymptom] = useState(
    'Payment API latency spiked to 4.1s with Redis PoolExhaustedError'
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [triageResult, setTriageResult] = useState(null);
  const [filter, setFilter] = useState('all');

  const loadIncidents = () => {
    fetchIncidents()
      .then(setIncidents)
      .catch((err) => setError(err?.message || 'Failed to load incidents'));
  };

  useEffect(() => {
    loadIncidents();
  }, []);

  const handleSimulate = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const res = await simulateIncident({
        service,
        severity,
        symptom,
        deployment,
        memory_enabled: memoryEnabled,
      });
      setTriageResult(res);
      onUpdateInspector?.({
        title: `Incident Triage: ${res.incident_id}`,
        memoryEnabled: res.memory_enabled,
        memoryAvailable: res.memory_available,
        memoriesUsedCount: res.memories_used_count,
        retrievedMemories: res.memories_retrieved,
        evidenceQuality: res.evidence_quality,
        failedFixWarnings: res.failed_fix_warnings,
        reasoningSource: res.reasoning_source,
      });
      loadIncidents();
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Incident simulation failed');
    } finally {
      setLoading(false);
    }
  };

  const filtered = incidents.filter((i) => {
    if (filter === 'open') return i.status !== 'resolved';
    if (filter === 'resolved') return i.status === 'resolved';
    return true;
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white">Incidents &amp; Triage Commander</h2>
        <p className="text-sm text-slate-400 mt-1">
          Simulate production alerts, compare against recalled history, and confirm verified resolutions.
        </p>
      </div>

      {/* Simulate Alert */}
      <form
        onSubmit={handleSimulate}
        className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3"
      >
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Flame className="w-4 h-4 text-amber-400" />
          Simulate Production Alert
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Service</label>
            <select
              value={service}
              onChange={(e) => setService(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="payment-service">payment-service</option>
              <option value="auth-service">auth-service</option>
              <option value="order-service">order-service</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Severity</label>
            <select
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="critical">critical</option>
              <option value="high">high</option>
              <option value="medium">medium</option>
              <option value="low">low</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Related Deployment</label>
            <input
              value={deployment}
              onChange={(e) => setDeployment(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">Alert Symptom</label>
          <input
            value={symptom}
            onChange={(e) => setSymptom(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            required
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          className="px-4 py-2 rounded-lg bg-amber-500 hover:bg-amber-400 disabled:opacity-50 text-slate-950 font-semibold text-xs cursor-pointer"
        >
          {loading ? 'Investigating...' : `Simulate & Investigate (Memory ${memoryEnabled ? 'ON' : 'OFF'})`}
        </button>
        {error && <div className="text-xs text-rose-400">{error}</div>}
      </form>

      {/* Immediate Triage Output */}
      {triageResult && (
        <div className="rounded-xl border border-cyan-500/30 bg-slate-900/80 p-4 space-y-3">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div>
              <span className="font-mono text-sm font-bold text-cyan-300">
                {triageResult.incident_id}
              </span>
              <span className="text-sm text-slate-300"> · Investigation Summary</span>
            </div>
            <Link
              to={`/incidents/${triageResult.incident_id}`}
              className="px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-xs"
            >
              Confirm Resolution &amp; Retain →
            </Link>
          </div>

          <p className="text-sm text-slate-200">{triageResult.summary}</p>

          {triageResult.failed_fix_warnings?.length > 0 && (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
              <div className="font-semibold flex items-center gap-1.5 text-amber-300 mb-1">
                <AlertTriangle className="w-3.5 h-3.5" />
                Avoid Previously Failed Fixes
              </div>
              {triageResult.failed_fix_warnings.map((w, i) => (
                <div key={i}>• {w}</div>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-1">
              <div className="font-semibold text-slate-200">Possible Root Causes</div>
              {triageResult.possible_root_causes.map((rc, i) => (
                <div key={i} className="text-slate-300">• {rc}</div>
              ))}
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-1.5">
              <div className="font-semibold text-slate-200">Ranked Recommended Actions</div>
              {triageResult.ranked_actions.map((act, i) => (
                <div key={i} className="flex items-start gap-2 text-slate-300">
                  <CheckCircle2 className="w-3.5 h-3.5 text-cyan-400 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-medium text-slate-100">{act.action}</span>
                    <span className="text-slate-500"> [{act.status} · {act.evidence_ref}]</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Incident List */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-white">Incident History ({filtered.length})</h3>
          <div className="flex gap-1.5 text-xs">
            {['all', 'open', 'resolved'].map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setFilter(tab)}
                className={`px-2.5 py-1 rounded-md capitalize cursor-pointer ${
                  filter === tab
                    ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'
                    : 'bg-slate-900 text-slate-400 border border-slate-800'
                }`}
              >
                {tab}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {filtered.map((inc) => (
            <IncidentCard key={inc.incident_id} incident={inc} />
          ))}
        </div>
      </div>
    </div>
  );
}
