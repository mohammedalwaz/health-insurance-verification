import React from 'react';

export default function PolicyRiskPoints({ points = [] }) {
  if (!points.length) return null;
  return (
    <section className="rounded-xl border border-amber-200 bg-amber-50 p-5 space-y-3">
      <h3 className="font-semibold text-slate-900">Policy Risk Points</h3>
      <p className="text-xs text-slate-600">Review recorded terms and their sources with your insurer.</p>
      <div className="grid gap-3 md:grid-cols-2">
        {points.map((p, i) => (
          <article key={p.category + i} className="rounded-lg bg-white p-4 text-sm space-y-1">
            <h4 className="font-semibold">{p.title} · {p.severity}</h4>
            <p>{p.explanation}</p>
            <p><strong>Why it matters</strong> {p.why_it_matters}</p>
            <p><strong>Avoid</strong> {p.what_to_avoid}</p>
            <p><strong>Action</strong> {p.recommended_action}</p>
            <p className="text-xs text-slate-500">{p.source_status}{p.page ? ' · Page ' + p.page : ''}</p>
            {p.source_clause && <p className="text-xs text-slate-500">{String(p.source_clause)}</p>}
          </article>
        ))}
      </div>
    </section>
  );
}
