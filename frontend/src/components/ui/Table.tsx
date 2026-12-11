import * as React from 'react';
import { cn } from '@/utils/cn';
import {
  formatCurrency,
  formatDate,
  formatNumber,
  formatPercent,
  MISSING,
} from '@/utils/format';

export type ColumnAlign = 'left' | 'center' | 'right';

export interface Column<T extends Record<string, unknown>> {
  key: string;
  label: string;
  align?: ColumnAlign;
  format?: 'number' | 'currency' | 'percent' | 'date' | 'raw';
  decimals?: number;
  cell?: (row: T, value: unknown) => React.ReactNode;
}

export interface DataTableProps<T extends Record<string, unknown>> {
  columns: Column<T>[];
  data: T[];
  emptyMessage?: string;
  className?: string;
}

function renderCell<T extends Record<string, unknown>>(
  column: Column<T>,
  row: T
): React.ReactNode {
  const raw = row[column.key];
  if (column.cell) return column.cell(row, raw);
  if (raw === null || raw === undefined) return MISSING;
  switch (column.format) {
    case 'currency':
      return formatCurrency(raw as number, column.decimals);
    case 'percent':
      return formatPercent(raw as number, column.decimals);
    case 'date':
      return formatDate(raw as string);
    case 'number':
      return formatNumber(raw as number, column.decimals);
    default:
      return typeof raw === 'number' ? formatNumber(raw) : String(raw);
  }
}

export function DataTable<T extends Record<string, unknown>>({
  columns,
  data,
  emptyMessage = 'Aucune donnée.',
  className,
}: DataTableProps<T>) {
  if (data.length === 0) {
    return (
      <div className={cn('rounded-xl border bg-card p-4 text-center text-sm text-muted-foreground', className)}>
        {emptyMessage}
      </div>
    );
  }
  return (
    <div className={cn('rounded-xl border bg-card overflow-hidden', className)}>
      <table className="w-full text-sm text-left">
        <thead>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                className={cn(
                  'border-b border-border bg-muted px-4 py-3 font-medium text-muted-foreground',
                  column.align === 'right' ? 'text-right' : column.align === 'center' ? 'text-center' : ''
                )}
              >
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y">
          {data.map((row, i) => (
            <tr key={i}>
              {columns.map((column) => (
                <td
                  key={column.key}
                  className={cn(
                    'border-b border-background p-4',
                    column.align === 'right' ? 'text-right font-mono' : column.align === 'center' ? 'text-center' : ''
                  )}
                >
                  {renderCell(column, row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
