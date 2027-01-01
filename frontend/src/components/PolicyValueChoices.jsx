import React from 'react';

// Illustrative scenario assumptions only. These are not statistical policy averages.
const illustrative = {
  room_rent_limit_per_day: 5000,
  icu_limit_per_day: 10000,
  co_payment_percent: 10,
  deductible_amount: 5000,
};
const fields = {
  room_rent_limit_per_day: 'Room limit per day',
  icu_limit_per_day: 'ICU limit per day',
  waiting_period_days: 'Initial waiting days',
  ped_waiting_period_months: 'PED waiting months',
  co_payment_percent: 'Co-payment percent',
  deductible_amount: 'Deductible',
  pre_hospitalization_days: 'Pre-hospitalization days',
  post_hospitalization_days: 'Post-hospitalization days',
};

export default function PolicyValueChoices({ policy, setPolicy }) {
  const change = (key, value, status, mode) => setPolicy((prev) => ({
    ...prev, [key]: value,
    ...(key === 'room_rent_limit_per_day' ? { room_rent_limit_percent: null } : {}),
    field_sources: { ...prev.field_sources, [key]: { status, ...(mode ? { value_mode: mode } : {}) } },
  }));
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 space-y-3">
      <h3 className="font-semibold">Policy value sources</h3>
      <p className="text-xs text-slate-600">
        Illustrative averages below are fixed scenario assumptions without a statistical source.
        Waiting periods and legal clauses require policy evidence or manual review.
      </p>
      {Object.entries(fields).map(([key, label]) => {
        const source = policy.field_sources?.[key];
        const missing = policy[key] == null || policy[key] === '';
        return (
          <div key={key} className="border-t border-slate-100 pt-3 flex flex-wrap items-center gap-2 text-sm">
            <strong className="min-w-40">{label}</strong>
            <span className="text-xs text-slate-600">{source?.status || (missing ? 'Not Available' : 'Requires Verification')}
              {source?.value_mode === 'unlimited' ? ' · Unlimited' : ''}</span>
            <input aria-label={label + ' value'} type="number" min="0"
              step={key.endsWith('_days') || key.endsWith('_months') ? '1' : '0.01'}
              max={key === 'co_payment_percent' ? 100 : undefined}
              value={policy[key] ?? ''} placeholder="Enter manually"
              onChange={(e) => change(key, e.target.value === '' ? null : Number(e.target.value), 'Manually Entered')}
              className="w-32 rounded border border-slate-300 px-2 py-1" />
            {key in illustrative && (missing || source?.status === 'Average Estimated') && (
              <button type="button" className="text-teal-700 underline"
                onClick={() => change(key, illustrative[key], 'Average Estimated')}>
                Choose Average Value
              </button>
            )}
            <button type="button" className="text-slate-600 underline"
              onClick={() => change(key, null, 'Not Available')}>Leave Not Available</button>
            {['room_rent_limit_per_day', 'icu_limit_per_day'].includes(key) && (
              <button type="button" className="text-slate-600 underline"
                onClick={() => change(key, null, 'Manually Entered', 'unlimited')}>Confirm Unlimited</button>
            )}
          </div>
        );
      })}
    </section>
  );
}
