import * as React from 'react';
import { cn } from '@/utils/cn';

interface StatProps {
  label: string;
  value: React.ReactNode;
  delta?: { text: string; positive?: boolean };
  className?: string;
}

export function Stat({ label, value, delta, className }: StatProps) {
  return (
    <div className={cn(className)}>
      <p className="text-sm text-muted-foreground">{label}</p>
      <div className="flex items-baseline space-x-1">
        <span className="text-2xl font-mono font-semibold tabular-nums">{value}</span>
        {delta && (
          <span
            className={cn(
              'text-xs font-medium',
              delta.positive !== false ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'
            )}
          >
            {delta.text}
          </span>
        )}
      </div>
    </div>
  );
}

interface KpiCardProps {
  title: string;
  value: React.ReactNode;
  delta?: { text: string; positive?: boolean };
  className?: string;
}

export function KpiCard({ title, value, delta, className }: KpiCardProps) {
  return (
    <div className={cn('rounded-xl border bg-card p-5', className)}>
      <Stat label={title} value={value} delta={delta} />
    </div>
  );
}
