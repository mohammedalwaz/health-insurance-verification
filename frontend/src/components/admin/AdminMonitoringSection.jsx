import React, { useEffect, useState } from 'react';
import { Search } from 'lucide-react';
import { api } from '../../services/api';

const fmt = (v) => `₹${Number(v || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;

export default function AdminMonitoringSection({ notify }) {
  const [data, setData] = useState({ verifications: [], common_ineligible_reasons: [] });
  const [policies, setPolicies] = useState([]);
  const [search, setSearch] = useState('');
  const [z3Filter, setZ3Filter] = useState('ALL');
  const [loading, setLoading] = useState(true);

  const load = async (q = search, z3 = z3Filter) => {
    setLoading(true);
    try {
      const [vRes, pRes] = await Promise.all([
        api.adminListVerifications(q, z3),
        api.adminListPolicies(),
      ]);
      setData(vRes);
      setPolicies(pRes.policies || []);
    } catch (err) {
      notify('error', err.message || 'Failed to load monitoring data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load('', 'ALL');
  }, []);

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Verification Monitoring</h2>
            <p className="text-sm text-slate-600">
              Monitor system calculations, eligibility breakdowns, and Z3 formal verification outcomes.
            </p>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              load(search, z3Filter);
            }}
            className="flex flex-wrap gap-2"
          >
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search user or treatment..."
                className="pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-sm"
              />
            </div>
            <select
              value={z3Filter}
              onChange={(e) => {
                setZ3Filter(e.target.value);
                load(search, e.target.value);
              }}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="ALL">All Z3 Status</option>
              <option value="SAT">SAT</option>
              <option value="UNSAT">UNSAT</option>
              <option value="UNKNOWN">UNKNOWN</option>
            </select>
            <button type="submit" className="px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium">
              Filter
            </button>
          </form>
        </div>

        {data.common_ineligible_reasons.length > 0 && (
          <div className="flex flex-wrap gap-2 pt-2">
            <span className="text-xs font-semibold text-slate-600 py-1">Common Rule Failures:</span>
            {data.common_ineligible_reasons.map((r) => (
              <span key={r.reason} className="px-2.5 py-1 rounded-full bg-rose-50 text-rose-800 text-xs font-medium">
                {r.reason} ({r.count})
              </span>
            ))}
          </div>
        )}

        {loading ? (
          <p className="text-sm text-slate-500">Loading verification logs...</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-600">
                  <th className="py-2.5 px-3">User</th>
                  <th className="py-2.5 px-3">Treatment</th>
                  <th className="py-2.5 px-3 text-right">Eligible</th>
                  <th className="py-2.5 px-3 text-right">Non-Eligible</th>
                  <th className="py-2.5 px-3 text-right">Payable</th>
                  <th className="py-2.5 px-3 text-center">Z3</th>
                  <th className="py-2.5 px-3">Failed Rules</th>
                  <th className="py-2.5 px-3">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.verifications.map((v) => (
                  <tr key={v.id}>
                    <td className="py-2.5 px-3">
                      <p className="font-medium text-slate-900">{v.user_name}</p>
                      <p className="text-xs text-slate-500">{v.user_email}</p>
                    </td>
                    <td className="py-2.5 px-3">{v.treatment_name}</td>
                    <td className="py-2.5 px-3 text-right text-emerald-700">{fmt(v.eligible_expense)}</td>
                    <td className="py-2.5 px-3 text-right text-rose-700">{fmt(v.non_eligible_expense)}</td>
                    <td className="py-2.5 px-3 text-right font-semibold">{fmt(v.estimated_insurer_payable)}</td>
                    <td className="py-2.5 px-3 text-center">
                      <span
                        className={`px-2 py-0.5 rounded text-xs font-semibold ${
                          v.z3_status === 'SAT'
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-rose-100 text-rose-800'
                        }`}
                      >
                        {v.z3_status}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-xs text-slate-600">
                      {v.failed_rules?.length > 0 ? v.failed_rules.join(', ') : 'None'}
                    </td>
                    <td className="py-2.5 px-3 text-xs text-slate-500">
                      {new Date(v.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Uploaded Policies Summary */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-bold text-slate-900 mb-3">Uploaded Policies Overview ({policies.length})</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-600">
                <th className="py-2.5 px-3">User</th>
                <th className="py-2.5 px-3">Insurer &amp; Plan</th>
                <th className="py-2.5 px-3 text-right">Sum Insured</th>
                <th className="py-2.5 px-3 text-right">Co-pay</th>
                <th className="py-2.5 px-3">Uploaded</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {policies.map((p) => (
                <tr key={p.id}>
                  <td className="py-2.5 px-3">
                    <p className="font-medium text-slate-900">{p.user_name}</p>
                    <p className="text-xs text-slate-500">{p.user_email}</p>
                  </td>
                  <td className="py-2.5 px-3">
                    {p.insurer_name} — {p.policy_name}
                  </td>
                  <td className="py-2.5 px-3 text-right">{fmt(p.sum_insured)}</td>
                  <td className="py-2.5 px-3 text-right">{p.co_payment_percent}%</td>
                  <td className="py-2.5 px-3 text-xs text-slate-500">
                    {new Date(p.created_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
