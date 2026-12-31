import React, { useEffect, useState } from 'react';
import { Plus, Save, Trash2 } from 'lucide-react';
import { api } from '../../services/api';

export default function AdminTreatmentsSection({ notify, onDataChanged }) {
  const [treatments, setTreatments] = useState([]);
  const [categories, setCategories] = useState([]);
  const [selectedTreatmentId, setSelectedTreatmentId] = useState('');
  const [costRows, setCostRows] = useState({});
  const [newTreatment, setNewTreatment] = useState({
    name: '',
    category: 'General Surgery',
    typical_stay_days: 3,
    typical_icu_days: 0,
    is_daycare: false,
    description: '',
  });
  const [newCategory, setNewCategory] = useState({ code: '', name: '', description: '', display_order: 9 });

  const loadBase = async () => {
    try {
      const [tRes, cRes] = await Promise.all([api.listTreatments(), api.listExpenseCategories()]);
      const tList = tRes.treatments || [];
      setTreatments(tList);
      setCategories(cRes.categories || []);
      if (tList.length > 0 && !selectedTreatmentId) {
        setSelectedTreatmentId(tList[0].id);
      }
    } catch (err) {
      notify('error', err.message || 'Failed to load treatments.');
    }
  };

  useEffect(() => {
    loadBase();
  }, []);

  useEffect(() => {
    if (!selectedTreatmentId) return;
    api
      .getTreatmentCosts(selectedTreatmentId)
      .then((res) => {
        const map = {};
        (res.categories || []).forEach((c) => {
          map[c.category_code] = {
            low_estimate: c.low_estimate,
            average_estimate: c.average_estimate,
            high_estimate: c.high_estimate,
            notes: c.notes || '',
          };
        });
        setCostRows(map);
      })
      .catch(() => setCostRows({}));
  }, [selectedTreatmentId]);

  const handleCreateTreatment = async (e) => {
    e.preventDefault();
    try {
      const created = await api.adminCreateTreatment(newTreatment);
      notify('success', `Treatment '${created.name}' added.`);
      setNewTreatment({
        name: '',
        category: 'General Surgery',
        typical_stay_days: 3,
        typical_icu_days: 0,
        is_daycare: false,
        description: '',
      });
      await loadBase();
      setSelectedTreatmentId(created.id);
      onDataChanged?.();
    } catch (err) {
      notify('error', err.message || 'Failed to create treatment.');
    }
  };

  const handleDeleteTreatment = async (t) => {
    if (!window.confirm(`Delete treatment '${t.name}' and its cost estimates?`)) return;
    try {
      await api.adminDeleteTreatment(t.id);
      notify('success', `Deleted '${t.name}'.`);
      setSelectedTreatmentId('');
      await loadBase();
      onDataChanged?.();
    } catch (err) {
      notify('error', err.message || 'Delete failed.');
    }
  };

  const handleSaveCostRow = async (cat) => {
    const row = costRows[cat.code] || { low_estimate: 0, average_estimate: 0, high_estimate: 0, notes: '' };
    try {
      await api.adminUpsertCost({
        treatment_id: selectedTreatmentId,
        category_id: cat.id,
        low_estimate: Number(row.low_estimate),
        average_estimate: Number(row.average_estimate),
        high_estimate: Number(row.high_estimate),
        notes: row.notes || null,
      });
      notify('success', `Updated '${cat.name}' cost estimate in Supabase.`);
      onDataChanged?.();
    } catch (err) {
      notify('error', err.message || 'Cost update failed.');
    }
  };

  const handleCreateCategory = async (e) => {
    e.preventDefault();
    try {
      await api.adminCreateExpenseCategory(newCategory);
      notify('success', `Added expense category '${newCategory.name}'.`);
      setNewCategory({ code: '', name: '', description: '', display_order: categories.length + 1 });
      await loadBase();
    } catch (err) {
      notify('error', err.message || 'Failed to create category.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Add New Treatment */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h2 className="text-lg font-bold text-slate-900 mb-1">Treatment &amp; Cost Management</h2>
        <p className="text-sm text-slate-600 mb-4">
          Changes saved here sync directly with the user Cost Estimation and Scenario Simulation modules.
        </p>

        <form onSubmit={handleCreateTreatment} className="grid grid-cols-1 md:grid-cols-6 gap-3 items-end">
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Treatment Name *</label>
            <input
              type="text"
              required
              value={newTreatment.name}
              onChange={(e) => setNewTreatment((p) => ({ ...p, name: e.target.value }))}
              placeholder="e.g., Hernia Repair"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Category</label>
            <input
              type="text"
              required
              value={newTreatment.category}
              onChange={(e) => setNewTreatment((p) => ({ ...p, category: e.target.value }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Stay Days</label>
            <input
              type="number"
              min="1"
              value={newTreatment.typical_stay_days}
              onChange={(e) => setNewTreatment((p) => ({ ...p, typical_stay_days: Number(e.target.value) }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">ICU Days</label>
            <input
              type="number"
              min="0"
              value={newTreatment.typical_icu_days}
              onChange={(e) => setNewTreatment((p) => ({ ...p, typical_icu_days: Number(e.target.value) }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Treatment
          </button>
        </form>
      </div>

      {/* Edit Low / Average / High Costs */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex-1 min-w-[240px]">
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Select Treatment to Edit Illustrative Costs
            </label>
            <select
              value={selectedTreatmentId}
              onChange={(e) => setSelectedTreatmentId(e.target.value)}
              className="w-full md:w-96 rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              {treatments.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} ({t.category})
                </option>
              ))}
            </select>
          </div>
          {selectedTreatmentId && (
            <button
              type="button"
              onClick={() => {
                const t = treatments.find((x) => x.id === selectedTreatmentId);
                if (t) handleDeleteTreatment(t);
              }}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-semibold"
            >
              <Trash2 className="w-3.5 h-3.5" /> Delete Selected Treatment
            </button>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-600">
                <th className="py-2.5 px-3">Expense Category</th>
                <th className="py-2.5 px-3">Low (INR)</th>
                <th className="py-2.5 px-3">Average (INR)</th>
                <th className="py-2.5 px-3">High (INR)</th>
                <th className="py-2.5 px-3">Notes</th>
                <th className="py-2.5 px-3 text-right">Save</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {categories.map((cat) => {
                const row = costRows[cat.code] || { low_estimate: 0, average_estimate: 0, high_estimate: 0, notes: '' };
                const updateCell = (field, val) =>
                  setCostRows((prev) => ({
                    ...prev,
                    [cat.code]: { ...row, [field]: val },
                  }));
                return (
                  <tr key={cat.id}>
                    <td className="py-2.5 px-3 font-medium text-slate-900">{cat.name}</td>
                    <td className="py-2 px-3">
                      <input
                        type="number"
                        min="0"
                        value={row.low_estimate}
                        onChange={(e) => updateCell('low_estimate', e.target.value)}
                        className="w-28 rounded border border-slate-300 px-2 py-1 text-xs"
                      />
                    </td>
                    <td className="py-2 px-3">
                      <input
                        type="number"
                        min="0"
                        value={row.average_estimate}
                        onChange={(e) => updateCell('average_estimate', e.target.value)}
                        className="w-28 rounded border border-slate-300 px-2 py-1 text-xs font-semibold"
                      />
                    </td>
                    <td className="py-2 px-3">
                      <input
                        type="number"
                        min="0"
                        value={row.high_estimate}
                        onChange={(e) => updateCell('high_estimate', e.target.value)}
                        className="w-28 rounded border border-slate-300 px-2 py-1 text-xs"
                      />
                    </td>
                    <td className="py-2 px-3">
                      <input
                        type="text"
                        value={row.notes}
                        onChange={(e) => updateCell('notes', e.target.value)}
                        className="w-44 rounded border border-slate-300 px-2 py-1 text-xs"
                      />
                    </td>
                    <td className="py-2 px-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleSaveCostRow(cat)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium"
                      >
                        <Save className="w-3.5 h-3.5" /> Save
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add Expense Category */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-sm font-bold text-slate-900 mb-3">Add Expense Category</h3>
        <form onSubmit={handleCreateCategory} className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Code (snake_case) *</label>
            <input
              type="text"
              required
              pattern="[a-z0-9_]+"
              value={newCategory.code}
              onChange={(e) => setNewCategory((p) => ({ ...p, code: e.target.value }))}
              placeholder="e.g., ambulance_charges"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Display Name *</label>
            <input
              type="text"
              required
              value={newCategory.name}
              onChange={(e) => setNewCategory((p) => ({ ...p, name: e.target.value }))}
              placeholder="e.g., Ambulance Charges"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Description</label>
            <input
              type="text"
              value={newCategory.description}
              onChange={(e) => setNewCategory((p) => ({ ...p, description: e.target.value }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold"
          >
            Add Category
          </button>
        </form>
      </div>
    </div>
  );
}
