import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend, ReferenceLine } from 'recharts';
import type { FinancialFact, FinancialPeriod } from '@/types';
import { formatCurrency } from '@/utils/format';

export function FinancialsChart({
  facts,
  periods,
}: {
  facts: FinancialFact[];
  periods: FinancialPeriod[];
}) {
  if (!facts.length) return null;

  const labelByPeriod = new Map<string, string>();
  for (const p of periods) {
    labelByPeriod.set(p.id, p.period_label || (p.fiscal_year != null ? String(p.fiscal_year) : p.id));
  }

  const byConcept = new Map<string, FinancialFact[]>();
  for (const f of facts) {
    const list = byConcept.get(f.concept) ?? [];
    list.push(f);
    byConcept.set(f.concept, list);
  }

  const concepts = Array.from(byConcept.entries())
    .sort((a, b) => b[1].length - a[1].length)
    .slice(0, 5);

  const years = Array.from(
    new Set(facts.map((f) => f.fiscal_year).filter((y): y is number => y != null))
  ).sort((a, b) => a - b);

  const series = concepts.map(([concept, items]) => {
    const byYear = new Map<number, number | null>();
    for (const y of years) byYear.set(y, null);
    for (const f of items) {
      if (f.fiscal_year != null && f.value != null) byYear.set(f.fiscal_year, f.value);
    }
    return {
      name: concept,
      points: years.map((y) => ({ name: String(y), value: byYear.get(y) ?? null })),
    };
  });

  const colors = ['#1f6feb', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6'];

  return (
    <div className="h-72">
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={years.map((y) => ({ name: String(y) }))}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
          <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#6b7280' }} />
          <YAxis tickFormatter={(v) => formatCurrency(v, 0)} tick={{ fontSize: 11, fill: '#6b7280' }} />
          <Tooltip formatter={(value: unknown) => (value == null ? '—' : formatCurrency(value as number, 0))} />
          <Legend />
          <ReferenceLine y={0} stroke="#94a3b8" strokeDasharray="2 2" />
          {series.map((s, i) => (
          <Line
            key={s.name}
            data={s.points}
            type="monotone"
            dataKey="value"
            name={s.name}
            stroke={colors[i % colors.length]}
            dot={false}
            strokeWidth={2}
          />
        ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
