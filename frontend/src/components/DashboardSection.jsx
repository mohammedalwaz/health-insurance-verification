import React from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';
import { AlertTriangle, CheckCircle2, IndianRupee, ShieldAlert, ShieldCheck } from 'lucide-react';

const COLORS = ['#0d9488', '#f59e0b', '#ef4444'];

const formatINR = (v) =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(v || 0);

export default function DashboardSection({ policy, expenses, verification, simulationData, onNavigate }) {
  const calc = verification?.calculation;
  const z3 = verification?.z3_verification;

  const pieData = calc
    ? [
        { name: 'Insurer Payable', value: calc.estimated_insurer_payable },
        { name: 'Deductible & Co-pay', value: calc.deductible_applied + calc.copayment_applied },
        { name: 'Non-Eligible / Excess', value: calc.non_eligible_expense + calc.sum_insured_excess },
      ].filter((d) => d.value > 0)
    : [];

  const scenarioChartData = simulationData?.scenarios
    ? simulationData.scenarios.map((s) => ({
        name: s.scenario_name,
        'Insurer Payable': s.estimated_insurer_payable,
        'Patient Out-of-Pocket': s.estimated_patient_oop,
      }))
    : [];

  return (
    <div className="space-y-6">
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex items-start gap-3">
        <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
        <p className="text-sm text-amber-900">
          <strong>Educational Decision-Support System:</strong> All policy verifications, cost figures, and
          claim calculations are educational estimates only and do not represent official insurer approval or
          guarantee actual claim settlement.
        </p>
      </div>

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">Sum Insured</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">{formatINR(policy.sum_insured)}</p>
          <p className="mt-1 text-xs text-slate-500 truncate">
            {policy.insurer_name} — {policy.policy_name}
          </p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">Total Hospital Expense</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {calc ? formatINR(calc.total_expense) : 'Not Verified'}
          </p>
          <p className="mt-1 text-xs text-slate-500 truncate">{expenses.treatment_name}</p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wider text-teal-700">Est. Insurer Payable</p>
          <p className="mt-2 text-2xl font-bold text-teal-700">
            {calc ? formatINR(calc.estimated_insurer_payable) : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Eligible: {calc ? formatINR(calc.eligible_expense) : '—'}
          </p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wider text-rose-700">Est. Out-of-Pocket</p>
          <p className="mt-2 text-2xl font-bold text-rose-700">
            {calc ? formatINR(calc.estimated_patient_oop) : '—'}
          </p>
          <div className="mt-1 flex items-center gap-1.5 text-xs">
            {z3?.status === 'SAT' ? (
              <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                <CheckCircle2 className="w-3.5 h-3.5" /> Z3 Solver: SAT
              </span>
            ) : z3?.status === 'UNSAT' ? (
              <span className="inline-flex items-center gap-1 text-rose-700 font-semibold">
                <ShieldAlert className="w-3.5 h-3.5" /> Z3 Solver: UNSAT
              </span>
            ) : (
              <span className="text-slate-500">Run Verification for Z3 check</span>
            )}
          </div>
        </div>
      </div>

      {/* Quick Actions if not verified yet */}
      {!verification && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Ready to verify your hospitalization claim?</h2>
            <p className="text-sm text-slate-600 mt-1">
              Upload a policy PDF or review the loaded policy, enter or estimate expenses, and run the Rule Engine + Z3 Solver.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => onNavigate('upload')}
              className="px-4 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-800 text-sm font-medium"
            >
              Upload Policy PDF
            </button>
            <button
              onClick={() => onNavigate('verification')}
              className="px-4 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-medium"
            >
              Go to Verification
            </button>
          </div>
        </div>
      )}

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-slate-900 flex items-center gap-2">
              <IndianRupee className="w-4 h-4 text-teal-600" />
              Claim Coverage Split
            </h3>
          </div>
          {pieData.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={pieData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={85} label>
                    {pieData.map((_, idx) => (
                      <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(val) => formatINR(val)} />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400">
              Run Policy Verification to view coverage distribution.
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-slate-900 flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-teal-600" />
              Low / Average / High Cost Scenarios
            </h3>
          </div>
          {scenarioChartData.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={scenarioChartData}>
                  <XAxis dataKey="name" />
                  <YAxis tickFormatter={(v) => `₹${Math.round(v / 1000)}k`} />
                  <Tooltip formatter={(val) => formatINR(val)} />
                  <Legend />
                  <Bar dataKey="Insurer Payable" fill="#0d9488" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Patient Out-of-Pocket" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400">
              Run Scenario Simulation to compare Low, Average, and High hospitalization costs.
            </div>
          )}
        </div>
      </div>

      {/* Verification Rules Snapshot */}
      {verification && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="font-semibold text-slate-900 mb-3">Latest Policy Verification Summary</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {verification.rule_results.map((r) => (
              <div
                key={r.rule_code}
                className="flex items-start justify-between gap-3 p-3 rounded-lg border border-slate-100 bg-slate-50"
              >
                <div>
                  <p className="text-sm font-medium text-slate-900">{r.rule_name}</p>
                  <p className="text-xs text-slate-600 mt-0.5">{r.reason}</p>
                </div>
                <span
                  className={`px-2 py-0.5 rounded text-xs font-semibold shrink-0 ${
                    r.status === 'PASS'
                      ? 'bg-emerald-100 text-emerald-800'
                      : r.status === 'FAIL'
                      ? 'bg-rose-100 text-rose-800'
                      : r.status === 'WARNING'
                      ? 'bg-amber-100 text-amber-800'
                      : 'bg-slate-200 text-slate-700'
                  }`}
                >
                  {r.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
