import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { DataTable } from '@/components/ui/Table';
import { Spinner } from '@/components/ui/Spinner';
import { Badge } from '@/components/ui/Badge';
import { useMarketOverview } from '@/hooks/useMarketOverview';
import { useIngestionStatus } from '@/hooks/useIngestion';
import { formatNumber, formatDate } from '@/utils/format';

interface IngestionRunWithState {
  source: string;
  status: string;
  last_run_at: string | null;
  records_processed: number;
  error_message: string | null;
}

function stateVariant(status: string): 'default' | 'secondary' | 'destructive' | 'success' | 'warning' {
  switch (status) {
    case 'completed':
      return 'success';
    case 'partial':
      return 'warning';
    case 'failed':
      return 'destructive';
    default:
      return 'secondary';
  }
}

function statusLabel(status: string): string {
  switch (status) {
    case 'started':
      return 'En cours';
    case 'completed':
      return 'Saine';
    case 'partial':
      return 'Dégradée';
    case 'failed':
      return 'Critique';
    default:
      return status;
  }
}

function stateDot(status: string) {
  const color =
    status === 'completed' ? 'var(--healthy)' :
    status === 'partial' ? 'var(--degraded)' :
    status === 'failed' ? 'var(--critical)' :
    'var(--muted-foreground)';
  return (
    <span
      aria-label={status}
      className="w-2 h-2 rounded-full border border-white/60"
      style={{ backgroundColor: color }}
    />
  );
}

function timelineRibbon(runs: IngestionRunWithState[]) {
  const ordered = [...runs].sort(
    (a, b) =>
      (a.last_run_at ?? '').localeCompare(b.last_run_at ?? '')
  ).slice(0, 8);
  if (ordered.length === 0) return null;
  const latest = ordered[ordered.length - 1];
  return (
    <Card className="lg:col-span-2">
      <CardHeader className="pb-3">
        <CardTitle className="text-sm font-semibold">Santé de la collecte — historique</CardTitle>
      </CardHeader>
      <CardContent className="pt-0 pb-6">
        <div className="flex items-end gap-2 px-2">
          {ordered.map((run, i) => {
            const isLatest = i === ordered.length - 1;
            return (
              <div
                key={run.source}
                className="flex flex-col items-center gap-1"
                title={`${run.source} — ${run.status} — ${run.last_run_at ?? '—'}`}
              >
                <div
                  className="w-2 rounded-t-sm transition-colors"
                  style={{
                    backgroundColor:
                      run.status === 'completed' ? 'var(--healthy)' :
                      run.status === 'partial' ? 'var(--degraded)' :
                      run.status === 'failed' ? 'var(--critical)' :
                      'var(--muted-foreground)',
                    height: isLatest ? 32 : 20,
                  }}
                />
                <span className="text-[10px] text-muted-foreground leading-none">
                  {run.last_run_at ? formatDate(run.last_run_at) : '—'}
                </span>
              </div>
            );
          })}
        </div>
        <div className="flex items-center justify-between mt-3 px-2 text-xs text-muted-foreground">
          <span>Dernière exécution : {latest.last_run_at ? formatDate(latest.last_run_at) : '—'}</span>
          <Badge variant={stateVariant(latest.status)}>
            {statusLabel(latest.status)}
          </Badge>
        </div>
      </CardContent>
    </Card>
  );
}

export default function Dashboard() {
  const {
    data: overview,
    isLoading: loadingOverview,
    error: overviewError,
  } = useMarketOverview();
  const {
    data: runs,
    isLoading: loadingRuns,
    error: runsError,
  } = useIngestionStatus();

  const isLoading = loadingOverview || loadingRuns;
  const hasData = overview != null || runs != null;

  if (isLoading && !hasData) {
    return (
      <div className="flex h-[60vh] items-center justify-center">
        <Spinner size="lg" />
      </div>
    );
  }

  const companies = overview?.companies_count ?? 0;
  const markets = overview ? Object.entries(overview.by_market) : [];
  const sectors = overview ? Object.entries(overview.by_sector) : [];
  const ingestionRuns: IngestionRunWithState[] = (runs ?? []).map((run) => ({
    ...run,
  }));

  const hasError = !!overviewError || !!runsError;
  const allHealthy = ingestionRuns.every((r) => r.status === 'completed') && ingestionRuns.length > 0;
  const hasFailure = ingestionRuns.some((r) => r.status === 'failed');

  let stateText = '—';
  let stateVariant: 'default' | 'secondary' | 'destructive' | 'success' | 'warning' = 'secondary';
  if (hasFailure) {
    stateText = 'Collecte en échec';
    stateVariant = 'destructive';
  } else if (!allHealthy && ingestionRuns.length > 0) {
    stateText = 'Collecte dégradée';
    stateVariant = 'warning';
  } else if (allHealthy) {
    stateText = 'Collecte saine';
    stateVariant = 'success';
  } else if (ingestionRuns.length === 0) {
    stateText = 'Aucune collecte';
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">
            Tableau de bord du marché
          </h2>
          {hasError ? (
            <p className="text-sm text-destructive mt-1">
              Certaines données sont indisponibles ({[overviewError, runsError]
                .filter(Boolean)
                .join(' ; ')}).
            </p>
          ) : null}
        </div>
        <div className="flex items-center gap-3">
          <span className="text-sm text-muted-foreground">
            {companies === 0 ? 'Aucune entreprise' : formatNumber(companies, 0)}
          </span>
          <span className="text-muted-foreground text-sm">•</span>
          <span className="text-sm text-muted-foreground">
            {markets.length} marché{markets.length > 1 ? 's' : ''} •
            {sectors.length} secteur{sectors.length > 1 ? 's' : ''}
          </span>
          <Badge variant={stateVariant}>{stateText}</Badge>
        </div>
      </div>

      {companies === 0 && (
        <Card className="lg:col-span-12">
          <CardContent className="p-8 text-center">
            <p className="text-muted-foreground">
              Aucune entreprise référencée. Lancez une collecte pour importer le référentiel.
            </p>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
        {overview && (
          <>
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Répartition par marché</CardTitle>
              </CardHeader>
              <CardContent>
                <DataTable
                  columns={[
                    { key: 'market', label: 'Marché' },
                    { key: 'count', label: 'Entreprises', align: 'right', format: 'number', decimals: 0 },
                  ]}
                  data={markets.map(([market, count]) => ({ market, count }))}
                />
              </CardContent>
            </Card>
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Répartition par secteur</CardTitle>
              </CardHeader>
              <CardContent>
                <DataTable
                  columns={[
                    { key: 'sector', label: 'Secteur' },
                    { key: 'count', label: 'Entreprises', align: 'right', format: 'number', decimals: 0 },
                  ]}
                  data={sectors.map(([sector, count]) => ({ sector, count }))}
                />
              </CardContent>
            </Card>
          </>
        )}
        <Card>
          <CardHeader>
            <CardTitle>Statut d'ingestion des données</CardTitle>
          </CardHeader>
          <CardContent>
            <DataTable
              columns={[
                { key: 'source', label: 'Source' },
                {
                  key: 'status',
                  label: 'État',
                  cell: (_row, value) => (
                    <span className="flex items-center gap-1.5">
                      {stateDot(value as string)}
                      {statusLabel(value as string)}
                    </span>
                  ),
                },
                { key: 'last_run_at', label: 'Dernière exécution', format: 'date' },
                { key: 'records_processed', label: 'Enregistrements', align: 'right', format: 'number', decimals: 0 },
                { key: 'error_message', label: 'Erreur' },
              ]}
              data={ingestionRuns as unknown as Record<string, unknown>[]}
              emptyMessage="Aucune campagne d'ingestion."
            />
          </CardContent>
        </Card>
        {ingestionRuns.length > 0 && timelineRibbon(ingestionRuns)}
      </div>
    </div>
  );
}
