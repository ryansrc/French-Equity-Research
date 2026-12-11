import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { Navbar } from '@/components/layout/Navbar';
import Dashboard from '@/pages/Dashboard';
import ScreenerPage from '@/pages/Screener';
import CompanyDetailPage from '@/pages/CompanyDetail';
import ComparatorPage from '@/pages/Comparator';
import WatchlistsPage from '@/pages/Watchlists';
import NotFound from '@/pages/NotFound';

interface ErrorBoundaryProps {
  children: React.ReactNode;
  fallback?: (error: Error, reset: () => void) => React.ReactNode;
}

export function ErrorBoundary({
  children,
  fallback,
}: ErrorBoundaryProps) {
  const [error, setError] = React.useState<Error | null>(null);

  const reset = () => setError(null);

  if (error) {
    const fb = fallback ? fallback(error, reset) : (
      <div style={{ padding: '2rem', color: '#b91c1c', fontFamily: 'monospace', whiteSpace: 'pre-wrap', background: '#fee2e2', border: '1px solid #ef4444', borderRadius: '.75rem' }}>
        Render error: {error.message}
      </div>
    );
    return fb;
  }

  return React.Children.only(children) as React.ReactElement;
}

// Class component error boundary (React 18 compatible)
class ReactErrorBoundary extends React.Component<
  { children: React.ReactNode; fallback?: (error: Error, reset: () => void) => React.ReactNode },
  { error: Error | null }
> {
  state: { error: Error | null } = { error: null };

  static getDerivedStateFromError(error: unknown) {
    return { error: error instanceof Error ? error : new Error(String(error)) };
  }

  componentDidCatch(error: unknown, errorInfo: React.ErrorInfo) {
    console.error('FER error boundary caught:', error, errorInfo);
  }

  reset = () => this.setState({ error: null });

  render() {
    if (this.state.error) {
      const fb = this.props.fallback ? this.props.fallback(this.state.error, this.reset) : (
        <div style={{ padding: '2rem', color: '#b91c1c', fontFamily: 'monospace', whiteSpace: 'pre-wrap', background: '#fee2e2', border: '1px solid #ef4444', borderRadius: '.75rem' }}>
          Render error: {this.state.error!.message}
        </div>
      );
      return fb;
    }
    return this.props.children;
  }
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-background text-foreground">
        <Navbar />
        <main className="container mx-auto px-4 py-6">
          <ReactErrorBoundary>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/screener" element={<ScreenerPage />} />
              <Route path="/companies/:id" element={<CompanyDetailPage />} />
              <Route path="/comparator" element={<ComparatorPage />} />
              <Route path="/watchlists" element={<WatchlistsPage />} />
              <Route path="*" element={<NotFound />} />
            </Routes>
          </ReactErrorBoundary>
        </main>
      </div>
    </BrowserRouter>
  );
}
