import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { DataTable } from '@/components/ui/Table';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { Spinner } from '@/components/ui/Spinner';
import { useWatchlists } from '@/hooks/useWatchlists';
import { useWatchlistCompanies } from '@/hooks/useWatchlistCompanies';
import { useCompanies } from '@/hooks/useCompanies';
import { api } from '@/services/api';
import type { WatchlistCompany } from '@/types';

export default function WatchlistsPage() {
  const [view, setView] = useState<'list' | 'detail'>('list');
  const [watchlistId, setWatchlistId] = useState<string | null>(null);
  const [newName, setNewName] = useState('');
  const [addCompanyId, setAddCompanyId] = useState('');
  const [error, setError] = useState<string | null>(null);

  const navigate = useNavigate();
  const { data: watchlists, isLoading: loadingLists, run: refreshLists } =
    useWatchlists();
  const {
    data: members,
    isLoading: loadingMembers,
    run: refreshMembers,
  } = useWatchlistCompanies(watchlistId);
  const { data: allCompanies } = useCompanies(1, 200);

  const currentWatchlist = watchlists?.find((w) => w.id === watchlistId);
  const memberIds = new Set((members ?? []).map((m) => m.id));
  const selectableCompanies = (allCompanies?.items ?? []).filter(
    (c) => !memberIds.has(c.id)
  );

  if (loadingLists) {
    return (
      <div className="flex h-[60vh] items-center justify-center">
        <Spinner size="lg" />
      </div>
    );
  }

  if (view === 'detail') {
    return (
      <div className="flex flex-col lg:flex-row gap-6">
        <div className="lg:w-72 flex-shrink-0">
          <Button
            type="button"
            onClick={() => {
              setView('list');
              setWatchlistId(null);
              navigate('/watchlists');
            }}
          >
            ← Listes de surveillance
          </Button>
          {currentWatchlist && (
            <Card className="mt-4">
              <CardHeader>
                <CardTitle className="text-base">{currentWatchlist.name}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                <p className="text-sm text-muted-foreground">
                  {currentWatchlist.name} contient {(members ?? []).length} entreprise{(members ?? []).length > 1 ? 's' : ''}.
                </p>
              </CardContent>
            </Card>
          )}
        </div>
        <div className="flex-1">
          <Card>
            <CardHeader>
              <CardTitle>
                Membres{currentWatchlist ? ` — ${currentWatchlist.name}` : ''}
              </CardTitle>
            </CardHeader>
            <CardContent>
              {loadingMembers ? (
                <div className="flex h-[300px] items-center justify-center">
                  <Spinner />
                </div>
              ) : (
                <>
                  <DataTable
                    columns={[
                      { key: 'name', label: 'Entreprise' },
                      { key: 'market', label: 'Marché' },
                      { key: 'sector', label: 'Secteur' },
                      { key: 'isin', label: 'ISIN' },
                    ]}
                    data={(members ?? []) as WatchlistCompany[]}
                    emptyMessage="Aucune entreprise dans cette watchlist."
                  />
                </>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Ajouter une entreprise</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-end gap-4">
                <Select
                  value={addCompanyId}
                  onChange={(e) => setAddCompanyId(e.target.value)}
                  className="flex-1 sm:w-96"
                >
                  <option></option>
                  {selectableCompanies.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                      </option>
                      ))}
                </Select>
                <Button
                  disabled={!addCompanyId || loadingMembers}
                  onClick={async () => {
                    if (!watchlistId || !addCompanyId) return;
                    try {
                      await api.addToWatchlist(watchlistId, addCompanyId);
                      setAddCompanyId('');
                      await refreshMembers();
                    } catch (err) {
                      setError(err instanceof Error ? err.message : String(err));
                    }
                  }}
                >
                  Ajouter
                </Button>
              </div>
              {error && (
                <div className="rounded-md border border-destructive/50 bg-destructive/10 p-3 text-sm text-destructive">
                  {error}
                </div>
              )}
              {selectableCompanies.length === 0 && (
                <p className="text-sm text-muted-foreground">
                  Toutes les entreprises référencées sont déjà dans cette watchlist.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">Watchlists</h2>
        <Link to="/screener" className="text-sm text-muted-foreground underline underline-offset-4">
          Ajouter des entreprises depuis le screener
        </Link>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Créer une watchlist</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-end gap-4">
            <Input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Nom de la watchlist"
              className="flex-1"
            />
            <Button
              disabled={!newName.trim() || loadingLists}
              onClick={async () => {
                if (!newName.trim()) return;
                try {
                  await api.createWatchlist(newName.trim());
                  setNewName('');
                  setError(null);
                  await refreshLists();
                } catch (err) {
                  setError(err instanceof Error ? err.message : String(err));
                }
              }}
            >
              Créer
            </Button>
          </div>
          {error && (
            <div className="rounded-md border border-destructive/50 bg-destructive/10 p-3 text-sm text-destructive">
              {error}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Vos watchlists</CardTitle>
        </CardHeader>
        <CardContent>
          {(watchlists ?? []).length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Aucune watchlist créée pour l'instant.
            </p>
          ) : (
            <DataTable
              columns={[
                { key: 'name', label: 'Nom' },
                {
                  key: 'actions',
                  label: '',
                  align: 'center',
                  cell: (row: { id: string; name: string }) => (
                    <Button
                      size="sm"
                      onClick={() => {
                        setView('detail');
                        setWatchlistId(row.id);
                      }}
                    >
                      Ouvrir
                    </Button>
                  ),
                },
              ]}
              data={(watchlists ?? [])}
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
