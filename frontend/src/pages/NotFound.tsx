import { Link } from 'react-router-dom';

export default function NotFound() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center py-20">
      <h1 className="text-6xl font-mono text-muted-foreground">404</h1>
      <h2 className="mt-2 text-xl font-semibold">Page introuvable</h2>
      <p className="mt-4 text-muted-foreground">La page demandée n'existe pas.</p>
      <div className="mt-8">
        <Link to="/" className="rounded-md border border-input bg-secondary px-4 py-2 text-sm font-secondary-foreground hover:bg-secondary/80">
          Retour au tableau de bord
        </Link>
      </div>
    </div>
  );
}
