import React from 'react';
import { CheckCircle2, HelpCircle, Play, ShieldAlert, ShieldCheck } from 'lucide-react';

const fmt = (v) => `₹${Number(v || 0).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;

export default function VerificationSection({ verification, onRunVerification, loading }) {
  if (!verification) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-10 text-center space-y-4">
        <ShieldCheck className="w-12 h-12 text-teal-600 mx-auto" />
        <h2 className="text-lg font-semibold text-slate-900">Run Policy Verification &amp; Z3 Formal Check</h2>
        <p className="text-sm text-slate-600 max-w-lg mx-auto">
          Evaluates your hospitalization expenses against policy rules, computes a transparent step-by-step
          claim breakdown, and formally verifies all financial invariants using Python&apos;s Z3 SMT Solver.
        </p>
        <button
          onClick={onRunVerification}
          disabled={loading}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold"
        >
          <Play className="w-4 h-4" />
          {loading ? 'Running...' : 'Run Verification Now'}
        </button>
      </div>
    );
  }

  const { rule_results, calculation: calc, z3_verification: z3 } = verification;

  return (
    <div className="space-y-6">
      {/* Z3 Formal Verification Banner */}
      <div
        className={`rounded-xl border p-5 shadow-sm ${
          z3.status === 'SAT'
            ? 'bg-emerald-50 border-emerald-200'
            : z3.status === 'UNSAT'
            ? 'bg-rose-50 border-rose-200'
            : 'bg-amber-50 border-amber-200'
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            {z3.status === 'SAT' ? (
              <CheckCircle2 className="w-7 h-7 text-emerald-700" />
            ) : z3.status === 'UNSAT' ? (
              <ShieldAlert className="w-7 h-7 text-rose-700" />
            ) : (
              <HelpCircle className="w-7 h-7 text-amber-700" />
            )}
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Python Z3 Formal Verification Status: <span className="underline">{z3.status}</span>
              </h2>
              <p className="text-sm text-slate-700 mt-0.5">{z3.explanation}</p>
            </div>
          </div>
          <button
            onClick={onRunVerification}
            disabled={loading}
            className="px-3.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium"
          >
            {loading ? 'Re-running...' : 'Re-verify'}
          </button>
        </div>

        {z3.conflicting_constraints?.length > 0 && (
          <div className="mt-3 p-3 rounded-lg bg-rose-100 text-rose-900 text-xs">
            <strong>Conflicting Constraints (UNSAT Core):</strong> {z3.conflicting_constraints.join(', ')}
          </div>
        )}

        <details className="mt-3 text-xs text-slate-700">
          <summary className="cursor-pointer font-semibold">
            View {z3.constraints_checked.length} Z3 Mathematical Constraints Checked
          </summary>
          <ul className="mt-2 grid grid-cols-1 md:grid-cols-2 gap-1.5 pl-4 list-disc">
            {z3.constraints_checked.map((c, idx) => (
              <li key={idx} className="font-mono text-[11px]">
                {c}
              </li>
            ))}
          </ul>
        </details>
      </div>

      {/* Summary Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <p className="text-xs text-slate-500">Total Expense</p>
          <p className="text-xl font-bold text-slate-900 mt-1">{fmt(calc.total_expense)}</p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <p className="text-xs text-slate-500">Eligible Expense</p>
          <p className="text-xl font-bold text-slate-900 mt-1">{fmt(calc.eligible_expense)}</p>
          <p className="text-[11px] text-rose-600 mt-0.5">Non-eligible: {fmt(calc.non_eligible_expense)}</p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <p className="text-xs text-teal-700 font-medium">Est. Insurer Payable</p>
          <p className="text-xl font-bold text-teal-700 mt-1">{fmt(calc.estimated_insurer_payable)}</p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <p className="text-xs text-rose-700 font-medium">Est. Patient Out-of-Pocket</p>
          <p className="text-xl font-bold text-rose-700 mt-1">{fmt(calc.estimated_patient_oop)}</p>
        </div>
      </div>

      {/* Rule-by-Rule Results */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900 mb-4">Rule-Based Policy Verification</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-600">
                <th className="py-2.5 px-4">Rule</th>
                <th className="py-2.5 px-4">Status</th>
                <th className="py-2.5 px-4 text-right">Deduction</th>
                <th className="py-2.5 px-4">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rule_results.map((r) => (
                <tr key={r.rule_code}>
                  <td className="py-3 px-4 font-medium text-slate-900">{r.rule_name}</td>
                  <td className="py-3 px-4">
                    <span
                      className={`px-2 py-0.5 rounded text-xs font-semibold ${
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
                  </td>
                  <td className="py-3 px-4 text-right font-mono text-xs">
                    {r.deduction_amount > 0 ? fmt(r.deduction_amount) : '—'}
                  </td>
                  <td className="py-3 px-4 text-xs text-slate-600">{r.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Step-by-Step Calculation Waterfall */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900 mb-4">
          Step-by-Step Insurance Calculation Breakdown
        </h3>
        <div className="space-y-2.5">
          {calc.steps.map((step) => (
            <div
              key={step.step_number}
              className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3.5 rounded-lg border border-slate-100 bg-slate-50"
            >
              <div>
                <p className="text-sm font-semibold text-slate-900">
                  Step {step.step_number}: {step.title}
                </p>
                <p className="text-xs text-slate-600 mt-0.5">{step.description}</p>
                <p className="text-xs text-slate-500">{step.source_status}</p>
              </div>
              <div className="flex items-center gap-4 text-xs font-mono shrink-0">
                <span className="text-slate-500">Before: {fmt(step.amount_before)}</span>
                <span className={step.deduction > 0 ? 'text-rose-600 font-semibold' : 'text-slate-400'}>
                  -{fmt(step.deduction)}
                </span>
                <span className="text-slate-900 font-bold">After: {fmt(step.amount_after)}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
