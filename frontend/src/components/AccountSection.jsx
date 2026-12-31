import React, { useEffect, useState } from 'react';
import { FileText, History, LogOut, Save, ShieldCheck, User } from 'lucide-react';
import { api } from '../services/api';

const fmt = (v) => `₹${Number(v || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;

export default function AccountSection({ user, onProfileUpdated, onLoadPolicy, onLogout, notify }) {
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [saving, setSaving] = useState(false);
  const [policies, setPolicies] = useState([]);
  const [simulations, setSimulations] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadHistory = async () => {
    setLoading(true);
    try {
      const [pRes, sRes] = await Promise.all([api.listPolicies(), api.listSimulations()]);
      setPolicies(pRes.policies || []);
      setSimulations(sRes.simulations || []);
    } catch (err) {
      notify('error', err.message || 'Failed to load account history.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    if (fullName.trim().length < 2) {
      notify('error', 'Full name must be at least 2 characters.');
      return;
    }
    setSaving(true);
    try {
      const updated = await api.updateProfile(fullName.trim());
      onProfileUpdated(updated);
      notify('success', 'Profile updated.');
    } catch (err) {
      notify('error', err.message || 'Failed to update profile.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* My Profile */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-teal-50 text-teal-700">
              <User className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-900">My Profile</h2>
              <p className="text-xs text-slate-500">Account ID: {user.id}</p>
            </div>
          </div>
          <button
            onClick={onLogout}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-semibold"
          >
            <LogOut className="w-4 h-4" /> Logout
          </button>
        </div>

        <form onSubmit={handleSaveProfile} className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
            <input
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
            <input
              type="text"
              disabled
              value={user.email}
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-500"
            />
          </div>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Saving...' : 'Update Profile'}
          </button>
        </form>
      </div>

      {/* My Uploaded Policies */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900 mb-3 flex items-center gap-2">
          <FileText className="w-4 h-4 text-teal-600" />
          My Uploaded Policies ({policies.length})
        </h3>
        {loading ? (
          <p className="text-sm text-slate-500">Loading your policies...</p>
        ) : policies.length === 0 ? (
          <p className="text-sm text-slate-500">No policies saved under your account yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-600">
                  <th className="py-2.5 px-3">Insurer &amp; Plan</th>
                  <th className="py-2.5 px-3 text-right">Sum Insured</th>
                  <th className="py-2.5 px-3 text-right">Co-pay</th>
                  <th className="py-2.5 px-3">Saved On</th>
                  <th className="py-2.5 px-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {policies.map((p) => (
                  <tr key={p.id}>
                    <td className="py-2.5 px-3 font-medium text-slate-900">
                      {p.insurer_name} — {p.policy_name}
                    </td>
                    <td className="py-2.5 px-3 text-right">{fmt(p.sum_insured)}</td>
                    <td className="py-2.5 px-3 text-right">{p.co_payment_percent}%</td>
                    <td className="py-2.5 px-3 text-xs text-slate-500">
                      {new Date(p.created_at).toLocaleDateString()}
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <button
                        onClick={() => onLoadPolicy(p)}
                        className="px-2.5 py-1 rounded bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium"
                      >
                        Load Policy
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* My Verification History & Saved Simulations */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900 mb-3 flex items-center gap-2">
          <History className="w-4 h-4 text-teal-600" />
          My Verification History &amp; Saved Simulations ({simulations.length})
        </h3>
        {loading ? (
          <p className="text-sm text-slate-500">Loading history...</p>
        ) : simulations.length === 0 ? (
          <p className="text-sm text-slate-500">No verifications or simulations recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-600">
                  <th className="py-2.5 px-3">Treatment</th>
                  <th className="py-2.5 px-3 text-right">Total Expense</th>
                  <th className="py-2.5 px-3 text-right">Insurer Payable</th>
                  <th className="py-2.5 px-3 text-right">Patient OOP</th>
                  <th className="py-2.5 px-3 text-center">Z3</th>
                  <th className="py-2.5 px-3">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {simulations.map((s) => (
                  <tr key={s.id}>
                    <td className="py-2.5 px-3 font-medium text-slate-900">{s.treatment_name}</td>
                    <td className="py-2.5 px-3 text-right">{fmt(s.total_expense)}</td>
                    <td className="py-2.5 px-3 text-right text-teal-700 font-semibold">
                      {fmt(s.estimated_insurer_payable)}
                    </td>
                    <td className="py-2.5 px-3 text-right text-rose-700 font-semibold">
                      {fmt(s.estimated_patient_oop)}
                    </td>
                    <td className="py-2.5 px-3 text-center">
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 text-xs font-semibold">
                        <ShieldCheck className="w-3 h-3" /> {s.z3_status}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-xs text-slate-500">
                      {new Date(s.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
