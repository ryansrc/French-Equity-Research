import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { DataTable } from '@/components/ui/Table';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { Badge } from '@/components/ui/Badge';
import { Spinner } from '@/components/ui/Spinner';
import { useScreener } from '@/hooks/useScreener';
import { useWatchlists } from '@/hooks/useWatchlists';
import { api } from '@/services/api';
import type { ScreenerRow } from '@/types';
import type { Column } from '@/components/ui/Table';
import { formatNumber, formatPercent } from '@/utils/format';
import { toCSV, downloadCSV } from '@/utils/csv';

const SORT_OPTIONS: { key: string | null; label: string }[] = [
  { key: null, label: 'Défaut (nom)' },
  { key: 'name', label: 'Nom' },
  { key: 'market', label: 'Marché' },
  { key: 'sector', label: 'Secteur' },
  { key: 'quality_score', label: 'Score qualité' },
  { key: 'roic', label: 'ROIC' },
  { key: 'fcf_yield', label: 'Rendement FCF' },
  { key: 'pe', label: 'Cours/Bénéfice' },
  { key: 'ev_ebitda', label: 'VE/EBITDA' },
];

function toNum(value: string): number | undefined {
  const n = Number(value);
  return value === '' || Number.isNaN(n) ? undefined : n;
}

export default function ScreenerPage() {
  const [market, setMarket] = useState('');
  const [sector, setSector] = useState('');
  const [minQuality, setMinQuality] = useState('');
  const [minRoic, setMinRoic] = useState('');
  const [minFcfYield, setMinFcfYield] = useState('');
  const [maxPe, setMaxPe] = useState('');
  const [maxEvEbitda, setMaxEvEbitda] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize] = useState(50);
  const [sortBy, setSortBy] = useState<string | null>(null);
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('asc');
  const [added, setAdded] = useState<string | null>(null);
  const [pageError, setPageError] = useState<string | null>(null);

  const filtersRef = useRef({
    market,
    sector,
    minQuality,
    minRoic,
    minFcfYield,
    maxPe,
    maxEvEbitda,
    page,
    pageSize,
    sortBy,
    sortOrder,
  });
  filtersRef.current = {
    market,
    sector,
    minQuality,
    minFcfYield,
    minRoic,
    maxPe,
    maxEvEbitda,
    page,
    pageSize,
    sortBy,
    sortOrder,
  };

  const { data, isLoading, error, run: refetch } = useScreener(
    market || null,
    sector || null,
    toNum(minQuality),
    toNum(minRoic),
    toNum(minFcfYield),
    toNum(maxPe),
    toNum(maxEvEbitda),
    page,
    pageSize,
    sortBy,
    sortOrder
  );
  const { data: watchlists } = useWatchlists();

  useEffect(() => {
    if (added) {
      const timer = setTimeout(() => setAdded(null), 3000);
      return () => clearTimeout(timer);
    }
  }, [added]);

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / pageSize));

  const onSort = (key: string | null) => {
    setSortOrder(sortBy === key && sortOrder === 'asc' ? 'desc' : 'asc');
    setSortBy(key);
  };

  const onExport = () => {
    const rows = items.map((r) => ({
      Entreprise: r.name,
      Symbole: r.symbol ?? '—',
      Marché: r.market ?? '—',
      Secteur: r.sector ?? '—',
      Qualité: formatPercent(r.quality_score),
      ROIC: formatPercent(r.roic),
      'Rendement FCF': formatPercent(r.fcf_yield),
      'Cours/Bénéfice': formatNumber(r.pe, 2),
      'VE/EBITDA': formatNumber(r.ev_ebitda, 2),
      Complétude: formatPercent(r.data_completeness),
    }));
    downloadCSV(`screener_export_${new Date().toISOString().slice(0, 10)}.csv`, toCSV(rows));
  };

  const onAddToWatchlist = async (row: ScreenerRow, watchlistId: string) => {
    try {
      await api.addToWatchlist(watchlistId, row.id);
      setAdded(row.id);
      void refetch();
    } catch (err) {
      setPageError(err instanceof Error ? err.message : String(err));
    }
  };

  const columns: Column<ScreenerRow>[] = [
    {
      key: 'name',
      label: 'Entreprise',
      cell: (row) => <Link to={`/companies/${row.id}`} className="font-medium">{row.name}</Link>,
    },
    { key: 'symbol', label: 'Symbole' },
    { key: 'market', label: 'Marché' },
    { key: 'sector', label: 'Secteur' },
    { key: 'quality_score', label: 'Qualité', align: 'right', format: 'percent' },
    { key: 'roic', label: 'ROIC', align: 'right', format: 'percent' },
    { key: 'fcf_yield', label: 'Rendement FCF', align: 'right', format: 'percent' },
    { key: 'pe', label: 'Cours/Bénéfice', align: 'right' },
    { key: 'ev_ebitda', label: 'VE/EBITDA', align: 'right' },
    { key: 'data_completeness', label: 'Complétude', align: 'right', format: 'percent' },
    {
      key: 'actions',
      label: 'Watchlist',
      align: 'center',
      cell: (row) => (
        <WatchlistAdder row={row} watchlists={watchlists} onAdd={onAddToWatchlist} added={added} />
      ),
    },
  ];

  return (
    <div className="flex flex-col lg:flex-row gap-6">
      <aside className="lg:w-72 flex-shrink-0 space-y-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Filtres</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <label className="text-xs font-medium text-muted-foreground">Marché</label>
              <Input value={market} onChange={(e) => setMarket(e.target.value)} placeholder="ex. Euronext Paris" />
            </div>
            <div className="space-y-2">
              <label className="text-xs font-medium text-muted-foreground">Secteur</label>
              <Input value={sector} onChange={(e) => setSector(e.target.value)} placeholder="ex. Technologie" />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <label className="text-xs font-medium text-muted-foreground">Score qualité min.</label>
                <Input type="number" value={minQuality} onChange={(e) => setMinQuality(e.target.value)} />
              </div>
              <div className="space-y-2">
                <label className="text-xs font-medium text-muted-foreground">ROIC min.</label>
                <Input type="number" value={minRoic} onChange={(e) => setMinRoic(e.target.value)} />
              </div>
              <div className="space-y-2">
                <label className="text-xs font-medium text-muted-foreground">Rendement FCF min.</label>
                <Input type="number" value={minFcfYield} onChange={(e) => setMinFcfYield(e.target.value)} />
              </div>
              <div className="space-y-2">
                <label className="text-xs font-medium text-muted-foreground">Cours/Bénéfice max.</label>
                <Input type="number" value={maxPe} onChange={(e) => setMaxPe(e.target.value)} />
              </div>
              <div className="space-y-2">
                <label className="text-xs font-medium text-muted-foreground">VE/EBITDA max.</label>
                <Input type="number" value={maxEvEbitda} onChange={(e) => setMaxEvEbitda(e.target.value)} />
              </div>
            </div>
            <div className="space-y-2">
              <label className="text-xs font-medium text-muted-foreground">Trier par</label>
              <Select value={sortBy ?? ''} onChange={(e) => onSort(e.target.value || null)}>
                {SORT_OPTIONS.map((o) => (
                  <option key={String(o.key)} value={o.key ?? ''}>
                    {o.label}
                  </option>
                ))}
              </Select>
              <Select value={sortOrder} onChange={(e) => setSortOrder(e.target.value as 'asc' | 'desc')}>
                <option value="asc">Croissant</option>
                <option value="desc">Décroissant</option>
              </Select>
            </div>
          </CardContent>
        </Card>
        {pageError && (
          <div className="rounded-md border border-destructive/50 bg-destructive/10 p-3 text-sm text-destructive">
            {pageError}
          </div>
        )}
      </aside>

      <section className="flex-1">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold">Screener — entreprises cotées</h2>
            <p className="text-sm text-muted-foreground">
              {total} résultat{total > 1 ? 's' : ''} — page {page} sur {pageCount}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" onClick={onExport} disabled={isLoading || items.length === 0}>
              Exporter CSV
            </Button>
          </div>
        </div>

        <div className="mt-4">
          {isLoading ? (
            <div className="flex h-[300px] items-center justify-center">
              <Spinner />
            </div>
          ) : error ? (
            <div className="rounded-md border border-destructive/50 bg-destructive/10 p-4 text-sm text-destructive">
              Erreur API : {error}
            </div>
          ) : (
            <>
              <DataTable columns={columns} data={items} emptyMessage="Aucune entreprise ne correspond aux filtres." />
              <div className="mt-4 flex items-center justify-between text-sm">
                <Button
                  size="sm"
                  disabled={page <= 1 || isLoading}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Précédent
                </Button>
                <Button
                  size="sm"
                  disabled={page >= pageCount || isLoading}
                  onClick={() => setPage((p) => Math.min(pageCount, p + 1))}
                >
                  Suivant
                </Button>
              </div>
            </>
          )}
        </div>
      </section>
    </div>
  );
}

interface WatchlistAdderProps {
  row: ScreenerRow;
  watchlists: { id: string; name: string }[] | null;
  onAdd: (row: ScreenerRow, watchlistId: string) => Promise<void>;
  added: string | null;
}

function WatchlistAdder({ row, watchlists, onAdd, added }: WatchlistAdderProps) {
  const [watchlistId, setWatchlistId] = useState('');
  const [busy, setBusy] = useState(false);

  const onClick = async () => {
    if (!watchlistId) return;
    setBusy(true);
    try {
      await onAdd(row, watchlistId);
    } finally {
      setBusy(false);
    }
  };

  if (!watchlists?.length) {
    return (
      <span className="text-xs text-muted-foreground">
        Aucune watchlist — créez-en une dans l'onglet Watchlists.
      </span>
    );
  }

  return (
    <div className="flex items-center gap-2">
      <Select
        value={watchlistId}
        onChange={(e) => setWatchlistId(e.target.value)}
        className="w-40"
      >
        <option></option>
        {watchlists.map((w) => (
          <option key={w.id} value={w.id}>
            {w.name}
          </option>
        ))}
      </Select>
      <Button size="sm" disabled={!watchlistId || busy} onClick={onClick}>
        {busy ? '…' : 'Ajouter'}
      </Button>
      {added === row.id && <Badge variant="success" className="ml-2">Ajouté</Badge>}
    </div>
  );
}
