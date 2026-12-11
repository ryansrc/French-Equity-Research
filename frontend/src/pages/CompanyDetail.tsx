import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { Link } from 'react-router-dom';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { DataTable } from '@/components/ui/Table';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Badge } from '@/components/ui/Badge';
import { Spinner } from '@/components/ui/Spinner';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/Tabs';
import { useCompany } from '@/hooks/useCompany';
import { useFinancials } from '@/hooks/useFinancials';
import { useDocuments } from '@/hooks/useDocuments';
import { useValuation } from '@/hooks/useValuation';
import { FinancialsChart } from '@/charts/FinancialsChart';
import { ValuationChart } from '@/charts/ValuationChart';
import type { FinancialFact, FinancialPeriod } from '@/types';
import {
  formatCurrency,
  formatDate,
  formatPercent,
  valueOrMissing,
  MISSING,
} from '@/utils/format';

const GROUP_KEYWORDS: Record<string, string[]> = {
  growth: ['revenue', 'sales', 'chiffre', 'croissance', 'growth', 'ca '],
  profitability: ['margin', 'profit', 'income', 'ebit', 'ebitda', 'roic', 'roe', 'rentabilit'],
  'balance-sheet': ['asset', 'liability', 'equity', 'cash', 'debt', 'capital', 'actif', 'passif'],
  'cash-flow': ['cash flow', 'flux de trésorerie', 'operating', 'investing', 'financing'],
};

function periodLabelFor(fact: FinancialFact, periods: FinancialPeriod[]): string {
  const match = periods.find(
    (p) =>
      p.fiscal_year != null &&
      fact.fiscal_year != null &&
      p.fiscal_year === fact.fiscal_year &&
      p.period_type === fact.period_type
  );
  if (match?.period_label) return match.period_label;
  if (fact.fiscal_year != null) return String(fact.fiscal_year);
  return fact.period_type ?? '—';
}

function matchesGroup(concept: string, keywords: string[]): boolean {
  const c = concept.toLowerCase();
  return keywords.some((k) => c.includes(k));
}

export default function CompanyDetailPage() {
  const { id } = useParams<{ id: string }>();
  const companyId = id ?? null;

  const { data: company, isLoading: loadingCompany, error: companyError } =
    useCompany(companyId);
  const { data: financials } = useFinancials(companyId);
  const { data: documents } = useDocuments(companyId);
  const {
    data: valuation,
    isLoading: valuing,
    error: valuationError,
    run: runValuation,
  } = useValuation();
  const [tab, setTab] = useState('overview');
  const [hypotheses, setHypotheses] = useState<Record<string, string>>({});
  const [valError, setValError] = useState<string | null>(null);

  if (loadingCompany) {
    return (
      <div className="flex h-[60vh] items-center justify-center">
        <Spinner size="lg" />
      </div>
    );
  }
  if (companyError || !company) {
    return (
      <div className="rounded-md border border-destructive/50 bg-destructive/10 p-4 text-sm text-destructive">
        {companyError || 'Entreprise introuvable.'}{' '}
        <Link to="/" className="underline underline-offset-4">
          Retour à la liste
        </Link>
      </div>
    );
  }

  const facts = financials?.facts ?? [];
  const periods = financials?.periods ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">{company.name}</h1>
          <p className="text-sm text-muted-foreground">
            {company.market}{company.sector ? ` • ${company.sector}` : ''}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={company.is_delisted ? 'destructive' : 'default'}>
            {company.is_delisted ? 'Retirée de la cote' : 'Cotée'}
          </Badge>
          {company.sector && <Badge variant="outline">{company.sector}</Badge>}
          {company.market && <Badge variant="outline">{company.market}</Badge>}
        </div>
      </div>

      <Card className="lg:col-span-12">
        <CardHeader>
          <CardTitle>Vue d'ensemble</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 md:grid-cols-4">
          <div className="col-span-4 md:col-span-2 space-y-1">
            <p className="text-xs text-muted-foreground">Dénomination légale</p>
            <p className="font-medium">{company.legal_name ?? MISSING}</p>
          </div>
          <div className="space-y-1">
            <p className="text-xs text-muted-foreground">SIREN</p>
            <p className="font-mono text-sm">{valueOrMissing(company.siren)}</p>
          </div>
          <div className="space-y-1">
            <p className="text-xs text-muted-foreground">ISIN</p>
            <p className="font-mono text-sm">{valueOrMissing(company.isin)}</p>
          </div>
          <div className="space-y-1">
            <p className="text-xs text-muted-foreground">LEI</p>
            <p className="font-mono text-sm">{valueOrMissing(company.lei)}</p>
          </div>
          <div className="space-y-1">
            <p className="text-xs text-muted-foreground">Code NAF</p>
            <p className="font-mono text-sm">{valueOrMissing(company.naf_code)}</p>
          </div>
          <div className="space-y-1">
            <p className="text-xs text-muted-foreground">Adresse</p>
            <p className="text-sm">{valueOrMissing(company.address)}</p>
          </div>
          <div className="space-y-1">
            <p className="text-xs text-muted-foreground">Site web</p>
            <p className="text-sm">
              {company.website ? (
                <a href={company.website} target="_blank" rel="noopener noreferrer" className="text-primary underline underline-offset-4 hover:text-primary/80">
                  {company.website}
                </a>
              ) : (
                MISSING
              )}
            </p>
          </div>
          <div className="space-y-1">
            <p className="text-xs text-muted-foreground">Introduction en bourse</p>
            <p className="text-sm">{formatDate(company.ipo_date)}</p>
          </div>
          <div className="space-y-1">
            <p className="text-xs text-muted-foreground">Données disponibles</p>
            <p className="text-sm font-mono">
              {company.data_completeness == null ? MISSING : `${company.data_completeness}%`}
            </p>
          </div>
        </CardContent>
      </Card>

      {company.securities.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Titres</CardTitle>
          </CardHeader>
          <CardContent>
            <DataTable
              columns={[
                { key: 'symbol', label: 'Symbole' },
                { key: 'isin', label: 'ISIN' },
                { key: 'currency', label: 'Devise' },
                { key: 'market', label: 'Marché' },
                { key: 'listing_date', label: 'Introduction', format: 'date' },
              ]}
              data={company.securities}
            />
          </CardContent>
        </Card>
      )}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="overview">Aperçu</TabsTrigger>
          <TabsTrigger value="financials">Données financières</TabsTrigger>
          <TabsTrigger value="valuation">Valorisation (DCF)</TabsTrigger>
          <TabsTrigger value="growth">Croissance</TabsTrigger>
          <TabsTrigger value="profitability">Rentabilité</TabsTrigger>
          <TabsTrigger value="balance-sheet">Bilan</TabsTrigger>
          <TabsTrigger value="cash-flow">Flux de trésorerie</TabsTrigger>
          <TabsTrigger value="stock">Performance boursière</TabsTrigger>
          <TabsTrigger value="documents">Documents</TabsTrigger>
        </TabsList>

        <TabsContent value="overview">
          <p className="text-sm text-muted-foreground">
            Données de référence telles que retournées par l'API. Les valeurs
            manquantes affichent '—'.
          </p>
        </TabsContent>

        <TabsContent value="financials">
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <FinancialsChart facts={facts} periods={periods} />
            </div>
            <div className="lg:col-span-1">
              <Card>
                <CardHeader>
                  <CardTitle>Détail des faits comptables</CardTitle>
                </CardHeader>
                <CardContent>
                  <DataTable
                    columns={[
                      {
                        key: 'period',
                        label: 'Période',
                        cell: (row: FinancialFact) => periodLabelFor(row, periods),
                      },
                      { key: 'concept', label: 'Concept' },
                      {
                        key: 'value',
                        label: 'Valeur',
                        align: 'right',
                        cell: (row: FinancialFact) =>
                          row.value == null
                            ? MISSING
                            : formatCurrency(row.value, row.currency === 'EUR' ? 0 : 2),
                      },
                      { key: 'unit', label: 'Unité' },
                      { key: 'currency', label: 'Devise' },
                    ]}
                    data={facts}
                    emptyMessage="Aucun fait comptable disponible."
                  />
                </CardContent>
              </Card>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="valuation">
          <div className="grid gap-6 lg:grid-cols-4">
            <div className="lg:col-span-2 space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>Hypothèses DCF</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="grid gap-3 sm:grid-cols-2">
                    {HYPOTHESIS_FIELDS.map(({ key, label, unit }) => (
                      <div key={key} className="space-y-1">
                        <label className="text-xs font-medium text-muted-foreground">
                          {label}{unit ? ` (${unit})` : ''}
                        </label>
                        <Input
                          type="number"
                          step="any"
                          value={hypotheses[key] ?? ''}
                          onChange={(e) =>
                            setHypotheses({ ...hypotheses, [key]: e.target.value })
                          }
                          placeholder="—"
                        />
                      </div>
                    ))}
                  </div>
                  <Button
                    onClick={() => {
                      setValError(null);
                      runValuation(company.id, {
                        revenue_start: toNum(hypotheses.revenue_start),
                        growth_rate: toNum(hypotheses.growth_rate),
                        operating_margin: toNum(hypotheses.operating_margin),
                        tax_rate: toNum(hypotheses.tax_rate),
                        capex: toNum(hypotheses.capex),
                        working_capital_change: toNum(
                          hypotheses.working_capital_change
                        ),
                        wacc: toNum(hypotheses.wacc),
                        terminal_growth: toNum(hypotheses.terminal_growth),
                        net_debt: toNum(hypotheses.net_debt),
                        shares_outstanding: toNum(hypotheses.shares_outstanding),
                        current_price: toNum(hypotheses.current_price),
                      });
                    }}
                    disabled={valuing}
                  >
                    {valuing ? 'Calcul…' : 'Exécuter la valorisation'}
                  </Button>
                  {valError && (
                    <div className="rounded-md border border-destructive/50 bg-destructive/10 p-3 text-sm text-destructive">
                      {valError}
                    </div>
                  )}
                  {valuationError && (
                    <div className="rounded-md border border-destructive/50 bg-destructive/10 p-3 text-sm text-destructive">
                      {valuationError}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
            <div className="lg:col-span-2">
              {valuation && (
                <>
                  <ValuationChart scenarios={valuation.scenarios} />
                  <Card className="mt-4">
                    <CardHeader>
                      <CardTitle>Scénarios</CardTitle>
                    </CardHeader>
                    <CardContent>
                      {valuation.scenarios.length === 0 ? (
                        <p className="text-sm text-muted-foreground">
                          Données insuffisantes pour construire un scénario (CA de
                          départ, WACC et nombre d'actions requis).
                        </p>
                      ) : (
                        <DataTable
                          columns={[
                            {
                              key: 'name',
                              label: 'Scénario',
                              cell: (row) =>
                                row.name.charAt(0).toUpperCase() + row.name.slice(1),
                            },
                            {
                              key: 'ev',
                              label: 'Valeur d\'entreprise',
                              align: 'right',
                              cell: (row) => formatCurrency(row.enterprise_value, 0),
                            },
                            {
                              key: 'eq',
                              label: 'Valeur des capitaux propres',
                              align: 'right',
                              cell: (row) => formatCurrency(row.equity_value, 0),
                            },
                            {
                              key: 'vps',
                              label: 'Valeur/action',
                              align: 'right',
                              cell: (row) => formatCurrency(row.value_per_share, 2),
                            },
                            {
                              key: 'mos',
                              label: 'Marge de sécurité',
                              align: 'right',
                              cell: (row) => formatPercent(row.margin_of_safety),
                            },
                          ]}
                          data={valuation.scenarios as { name: string; enterprise_value: number | null; equity_value: number | null; value_per_share: number | null; margin_of_safety: number | null }[]}
                        />
                      )}
                    </CardContent>
                  </Card>
                </>
              )}
              {!valuation && !valuing && (
                <p className="text-sm text-muted-foreground mt-4">
                  Saisissez les hypothèses ci-dessus et exécutez la valorisation.
                  Les scénarios manquants affichent '—'.
                </p>
              )}
            </div>
          </div>
        </TabsContent>

        <TabsContent value="growth">
          <FactsGroup facts={facts} periods={periods} keywords={GROUP_KEYWORDS.growth} />
        </TabsContent>
        <TabsContent value="profitability">
          <FactsGroup facts={facts} periods={periods} keywords={GROUP_KEYWORDS.profitability} />
        </TabsContent>
        <TabsContent value="balance-sheet">
          <FactsGroup facts={facts} periods={periods} keywords={GROUP_KEYWORDS['balance-sheet']} />
        </TabsContent>
        <TabsContent value="cash-flow">
          <FactsGroup facts={facts} periods={periods} keywords={GROUP_KEYWORDS['cash-flow']} />
        </TabsContent>

        <TabsContent value="stock">
          <Card>
            <CardHeader>
              <CardTitle>Données de marché</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground">
                L'API FER n'expose pas de cours de bourse historique. Cet onglet
                présente les données de référence du titre ; aucun cours n'est
                reconstruit ni affiché.
              </p>
              {company.securities.length > 0 ? (
                <DataTable
                  columns={[
                    { key: 'symbol', label: 'Symbole' },
                    { key: 'isin', label: 'ISIN' },
                    { key: 'currency', label: 'Devise' },
                    { key: 'market', label: 'Marché' },
                    { key: 'listing_date', label: 'Introduction', format: 'date' },
                  ]}
                  data={company.securities}
                />
              ) : (
                <p className="text-sm text-muted-foreground">Aucun titre référencé.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="documents">
          <DataTable
            columns={[
              { key: 'title', label: 'Titre' },
              { key: 'document_type', label: 'Type' },
              { key: 'source', label: 'Source' },
              { key: 'published_at', label: 'Publié le', format: 'date' },
              { key: 'collected_at', label: 'Collecté le', format: 'date' },
              { key: 'file_format', label: 'Format' },
              { key: 'sha256', label: 'Empreinte SHA-256', cell: (row) => <span className="text-xs font-mono truncate">{row.sha256}</span> },
            ]}
            data={documents ?? []}
            emptyMessage="Aucun document disponible."
          />
        </TabsContent>
      </Tabs>
    </div>
  );
}

const HYPOTHESIS_FIELDS: { key: string; label: string; unit: string }[] = [
  { key: 'revenue_start', label: 'CA de départ', unit: '€' },
  { key: 'growth_rate', label: 'Taux de croissance', unit: '%' },
  { key: 'operating_margin', label: 'Marge opérationnelle', unit: '%' },
  { key: 'tax_rate', label: 'Taux d\'imposition', unit: '%' },
  { key: 'capex', label: 'CapEx', unit: '€' },
  { key: 'working_capital_change', label: 'Variation BFR', unit: '€' },
  { key: 'wacc', label: 'WACC', unit: '%' },
  { key: 'terminal_growth', label: 'Croissance perpétuelle', unit: '%' },
  { key: 'net_debt', label: 'Dette nette', unit: '€' },
  { key: 'shares_outstanding', label: 'Nombre d\'actions', unit: '' },
  { key: 'current_price', label: 'Cours actuel', unit: '€' },
];

function toNum(value: string): number | null {
  const n = Number(value);
  return value === '' || Number.isNaN(n) ? null : n;
}

function FactsGroup({
  facts,
  periods,
  keywords,
}: {
  facts: FinancialFact[];
  periods: FinancialPeriod[];
  keywords: string[];
}) {
  const filtered = facts.filter((f) => matchesGroup(f.concept, keywords));
  if (filtered.length === 0) {
    return (
      <div className="rounded-xl border bg-card p-4 text-center text-sm text-muted-foreground">
        Aucun élément publié pour ce périmètre.
      </div>
    );
  }
  return (
    <DataTable
      columns={[
        {
          key: 'period',
          label: 'Période',
          cell: (row: FinancialFact) => periodLabelFor(row, periods),
        },
        { key: 'concept', label: 'Concept' },
        {
          key: 'value',
          label: 'Valeur',
          align: 'right',
          cell: (row: FinancialFact) =>
            row.value == null
              ? MISSING
              : formatCurrency(row.value, row.currency === 'EUR' ? 0 : 2),
        },
        { key: 'unit', label: 'Unité' },
        { key: 'currency', label: 'Devise' },
      ]}
      data={filtered}
    />
  );
}
