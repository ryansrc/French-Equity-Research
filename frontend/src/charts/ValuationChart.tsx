import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import type { DCFScenario } from '@/types';
import { formatCurrency, valueOrMissing } from '@/utils/format';

export function ValuationChart({ scenarios }: { scenarios: DCFScenario[] }) {
  if (!scenarios.length) return null;

  const data = scenarios.map((s) => ({
    name: s.name.charAt(0).toUpperCase() + s.name.slice(1),
    value: s.value_per_share,
  }));

  return (
    <div className="h-72">
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" horizontal={false} />
          <XAxis dataKey="name" tick={{ fontSize: 12 }} />
          <YAxis tickFormatter={(v) => valueOrMissing(v)} tick={{ fontSize: 11, fill: '#6b7280' }} />
          <Tooltip
            formatter={(value: unknown) => (value == null ? '—' : formatCurrency(value as number, 2))}
          />
          <Bar dataKey="value" fill="#1f6feb" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
