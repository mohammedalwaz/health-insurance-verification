import React, { useEffect, useState } from 'react';
import { Info, Plus, Save, Trash2 } from 'lucide-react';
import { api } from '../../services/api';

export default function AdminRulesSection({ notify }) {
  const [rules, setRules] = useState([]);
  const [loading, setLoading] = useState(true);
  const [newRule, setNewRule] = useState({
    rule_code: '',
    rule_category: 'room_rent',
    rule_name: '',
    rule_operator: 'lte',
    threshold_value: 5000,
    threshold_unit: 'INR',
    is_active: true,
    description: '',
  });

  const loadRules = async () => {
    setLoading(true);
    try {
      const res = await api.adminListRules();
      setRules(res.rules || []);
    } catch (err) {
      notify('error', err.message || 'Failed to load policy rules.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRules();
  }, []);

  const updateLocalRule = (id, field, val) => {
    setRules((prev) => prev.map((r) => (r.id === id ? { ...r, [field]: val } : r)));
  };

  const handleSaveRule = async (r) => {
    try {
      await api.adminUpdateRule(r.id, {
        rule_code: r.rule_code,
        rule_category: r.rule_category,
        rule_name: r.rule_name,
        rule_operator: r.rule_operator,
        threshold_value: r.threshold_value === '' || r.threshold_value === null ? null : Number(r.threshold_value),
        threshold_unit: r.threshold_unit || null,
        rule_params: r.rule_params || {},
        is_active: Boolean(r.is_active),
        description: r.description || '',
      });
      notify('success', `Saved rule '${r.rule_name}'. Verification engine & Z3 Solver will use this immediately.`);
      loadRules();
    } catch (err) {
      notify('error', err.message || 'Validation failed.');
    }
  };

  const handleCreateRule = async (e) => {
    e.preventDefault();
    try {
      await api.adminCreateRule({
        ...newRule,
        threshold_value: newRule.threshold_value === '' ? null : Number(newRule.threshold_value),
        rule_params: {},
      });
      notify('success', `Created global rule '${newRule.rule_name}'.`);
      setNewRule({
        rule_code: '',
        rule_category: 'room_rent',
        rule_name: '',
        rule_operator: 'lte',
        threshold_value: 5000,
        threshold_unit: 'INR',
        is_active: true,
        description: '',
      });
      loadRules();
    } catch (err) {
      notify('error', err.message || 'Failed to create rule.');
    }
  };

  const handleDeleteRule = async (r) => {
    if (!window.confirm(`Delete global rule '${r.rule_name}'?`)) return;
    try {
      await api.adminDeleteRule(r.id);
      notify('success', `Deleted '${r.rule_name}'.`);
      loadRules();
    } catch (err) {
      notify('error', err.message || 'Failed to delete rule.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 flex items-start gap-3">
        <Info className="w-5 h-5 text-blue-600 shrink-0 mt-0.5" />
        <p className="text-sm text-blue-900">
          <strong>Illustrative Baseline Rules vs. Uploaded Policy Terms:</strong> These global rules act
          as baseline defaults/floors in the FastAPI verification engine when a user&apos;s uploaded policy
          does not specify a stricter limit. All updates are validated and verified by the Z3 Solver.
        </p>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <h2 className="text-lg font-bold text-slate-900">Global Policy Rules Management</h2>
        {loading ? (
          <p className="text-sm text-slate-500">Loading rules...</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-600">
                  <th className="py-2.5 px-3">Rule</th>
                  <th className="py-2.5 px-3">Category</th>
                  <th className="py-2.5 px-3">Threshold</th>
                  <th className="py-2.5 px-3">Unit</th>
                  <th className="py-2.5 px-3 text-center">Active</th>
                  <th className="py-2.5 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rules.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2.5 px-3">
                      <p className="font-semibold text-slate-900">{r.rule_name}</p>
                      <p className="text-[11px] font-mono text-slate-500">{r.rule_code}</p>
                    </td>
                    <td className="py-2.5 px-3 text-xs">{r.rule_category}</td>
                    <td className="py-2.5 px-3">
                      {r.threshold_value !== null ? (
                        <input
                          type="number"
                          min="0"
                          step="any"
                          value={r.threshold_value}
                          onChange={(e) => updateLocalRule(r.id, 'threshold_value', e.target.value)}
                          className="w-28 rounded border border-slate-300 px-2 py-1 text-xs"
                        />
                      ) : (
                        <span className="text-xs text-slate-500">JSON list/map</span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-xs">{r.threshold_unit || '—'}</td>
                    <td className="py-2.5 px-3 text-center">
                      <input
                        type="checkbox"
                        checked={Boolean(r.is_active)}
                        onChange={(e) => updateLocalRule(r.id, 'is_active', e.target.checked)}
                        className="rounded border-slate-300 text-teal-600"
                      />
                    </td>
                    <td className="py-2.5 px-3 text-right space-x-2">
                      <button
                        onClick={() => handleSaveRule(r)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium"
                      >
                        <Save className="w-3.5 h-3.5" /> Save
                      </button>
                      <button
                        onClick={() => handleDeleteRule(r)}
                        className="inline-flex items-center gap-1 px-2 py-1.5 rounded bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add New Global Rule */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-sm font-bold text-slate-900 mb-3">Add New Global Rule</h3>
        <form onSubmit={handleCreateRule} className="grid grid-cols-1 md:grid-cols-6 gap-3 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Rule Code *</label>
            <input
              type="text"
              required
              value={newRule.rule_code}
              onChange={(e) => setNewRule((p) => ({ ...p, rule_code: e.target.value.toUpperCase() }))}
              placeholder="CUSTOM_CAP"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Rule Name *</label>
            <input
              type="text"
              required
              value={newRule.rule_name}
              onChange={(e) => setNewRule((p) => ({ ...p, rule_name: e.target.value }))}
              placeholder="e.g., Custom Room Rent Floor"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Category</label>
            <select
              value={newRule.rule_category}
              onChange={(e) => setNewRule((p) => ({ ...p, rule_category: e.target.value }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="room_rent">room_rent</option>
              <option value="icu_limit">icu_limit</option>
              <option value="waiting_period">waiting_period</option>
              <option value="co_payment">co_payment</option>
              <option value="deductible">deductible</option>
              <option value="coverage">coverage</option>
              <option value="sub_limit">sub_limit</option>
              <option value="exclusion">exclusion</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Threshold</label>
            <input
              type="number"
              min="0"
              value={newRule.threshold_value}
              onChange={(e) => setNewRule((p) => ({ ...p, threshold_value: e.target.value }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Rule
          </button>
        </form>
      </div>
    </div>
  );
}
