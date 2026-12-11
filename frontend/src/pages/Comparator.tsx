import { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { Spinner } from '@/components/ui/Spinner';
import { useCompanies } from '@/hooks/useCompanies';
import { api } from '@/services/api';
import type { Metrics } from '@/types';
import { formatNumber, formatLabel } from '@/utils/format';

export default function ComparatorPage() {
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState<string[]>([]);
  const [metricsByCompany, setMetricsByCompany] = useState<Record<string, Metrics>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [loadingIds, setLoadingIds] = useState<string[]>([]);

  const { data: allCompanies, isLoading: loadingCompanies } = useCompanies(1, 200);

  const matches = (allCompanies?.items ?? [])
    .filter((c) => c.name.toLowerCase().includes(query.toLowerCase()))
    .slice(0, 12);

  useEffect(() => {
    let cancelled = false;
    const ids = selected.filter((id) => !(id in metricsByCompany));
    (async () => {
      for (const id of ids) {
        setLoadingIds((prev) => (prev.includes(id) ? prev : [...prev, id]));
        try {
          const data = await api.getMetrics(id);
          if (cancelled) return;
          setMetricsByCompany((prev) => ({ ...prev, [id]: data }));
        } catch (err) {
          if (cancelled) return;
          setErrors((prev) => ({ ...prev, [id]: err instanceof Error ? err.message : String(err) }));
        } finally {
          if (!cancelled) setLoadingIds((prev) => prev.filter((x) => x !== id));
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [selected, metricsByCompany]);

  const addCompany = (id: string) => {
    if (selected.length >= 5 || selected.includes(id)) return;
    setSelected([...selected, id]);
  };
  const removeCompany = (id: string) => {
    setSelected(selected.filter((x) => x !== id));
    setMetricsByCompany((prev) => {
      const next = { ...prev };
      delete next[id];
      return next;
    });
    setErrors((prev) => {
      const next = { ...prev };
      delete next[id];
      return next;
    });
  };
  const clearAll = () => {
    setSelected([]);
    setMetricsByCompany({});
    setErrors({});
  };

  const metricNames = Array.from(
    new Set(
      Object.values(metricsByCompany).flatMap((m) =>
        m.metrics.map((x) => x.metric_name)
      )
    )
  ).sort();

  if (loadingCompanies) {
    return (
      <div className="flex h-[60vh] items-center justify-center">
        <Spinner size="lg" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold">Comparator d'entreprises</h2>
          <p className="text-sm text-muted-foreground">
            Jusqu'à 5 entreprises. Les données proviennent des métriques calculées
            par l'API ; les valeurs manquantes affichent '—'.
          </p>
        </div>
        <Button onClick={clearAll} disabled={selected.length === 0}>
          Tout effacer
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Sélection d'entreprises</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-end gap-2">
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Rechercher une entreprise…"
              className="flex-1"
            />
            <Select
              value=""
              onChange={(e) => {
                const id = e.target.value;
                if (id) addCompany(id);
              }}
              className="w-64 sm:w-auto"
            >
              <option></option>
              {matches.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>
          <div className="flex flex-wrap gap-2">
            {selected.map((id) => {
              const company = (allCompanies?.items ?? []).find((c) => c.id === id);
              const err = errors[id];
              const loading = loadingIds.includes(id);
              return (
                <div key={id} className="flex items-center gap-2 rounded-md border bg-secondary px-3 py-1.5 text-sm">
                  <span className="font-medium">{company?.name ?? id}</span>
                  {err ? (
                    <span className="text-xs text-destructive">{err}</span>
                  ) : loading ? (
                    <span className="text-xs text-muted-foreground">Chargement…</span>
                  ) : null}
                  <Button type="button" size="sm" variant="outline" onClick={() => removeCompany(id)}>
                    ×
                  </Button>
                </div>
              );
            })}
            {selected.length >= 5 && (
              <span className="text-xs text-muted-foreground">
                Limite atteinte (5 entreprises maximum).
              </span>
            )}
          </div>
        </CardContent>
      </Card>

      {selected.length === 0 ? (
        <div className="rounded-xl border bg-card p-8 text-center text-sm text-muted-foreground">
          Sélectionnez des entreprises pour commencer la comparaison.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-background">
                <th className="sticky left-0 z-10 bg-background/80 border-r border-background pb-3 pt-3 text-sm font-medium text-muted-foreground w-48">
                  Métrique
                </th>
                <th className="pb-3 pt-3 text-sm font-medium text-muted-foreground w-20">
                  Unité
                </th>
                {selected.map((id) => {
                  const company = (allCompanies?.items ?? []).find((c) => c.id === id);
                  return (
                    <th
                      key={id}
                      className="sticky inset-auto right-0 z-10 bg-background/80 border-l border-background pb-3 pt-3 text-right text-sm font-medium text-muted-foreground w-32"
                    >
                      {company?.name}
                      </th>
                  );
                })}
              </tr>
            </thead>
            <tbody className="divide-y divide-background">
              {metricNames.map((name) => {
                const unit = Object.values(metricsByCompany)
                  .flatMap((m) => m.metrics)
                  .find((m) => m.metric_name === name)?.unit;
                return (
                  <tr key={name} className="group">
                    <td className="sticky left-0 z-20 bg-background border-r border-background py-4 pl-4 font-mono text-sm">
                      {formatLabel(name)}
                    </td>
                    <td className="py-4 pl-2 text-xs text-muted-foreground">
                      {unit ?? '—'}
                    </td>
                    {selected.map((id) => {
                      const entry = metricsByCompany[id]?.metrics.find((m) => m.metric_name === name);
                      return (
                        <td key={id} className="sticky inset-auto right-0 z-10 bg-background border-l border-background py-4 pr-4 text-right font-mono text-sm tabular-nums">
                          {entry == null || entry.value == null ? (
                            MISSING_EL
                          ) : (
                            <>
                              {formatNumber(entry.value, entry.unit === '%' ? 2 : undefined)}{entry.fiscal_year != null ? (
                                <span className="text-xs text-muted-foreground ml-1 block">{entry.fiscal_year}</span>
                              ) : null}
                            </>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const MISSING_EL = <span className="text-muted-foreground">—</span>;
