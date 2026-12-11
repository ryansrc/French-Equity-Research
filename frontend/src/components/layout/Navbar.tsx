import { useState, useEffect } from 'react';
import { Moon, Sun } from 'lucide-react';
import { Link, NavLink } from 'react-router-dom';
import { Button } from '@/components/ui/Button';
import { cn } from '@/utils/cn';

const NAV = [
  { name: 'Tableau de bord', href: '/' },
  { name: 'Screener', href: '/screener' },
  { name: 'Comparator', href: '/comparator' },
  { name: 'Watchlists', href: '/watchlists' },
];

export function Navbar() {
  const [open, setOpen] = useState(false);
  const [dark, setDark] = useState(false);

  useEffect(() => {
    if (dark) document.documentElement.classList.add('dark');
    else document.documentElement.classList.remove('dark');
  }, [dark]);

  return (
    <>
      <nav className="sticky top-0 z-20 border-b border-background bg-background/80 backdrop-blur-backdrop">
        <div className="container mx-auto px-4">
          <div className="flex h-14 items-center justify-between">
            <Link to="/" className="font-semibold tracking-tight">
              FER
            </Link>
            <div className="flex items-center gap-3">
              <Button variant="ghost" size="sm" onClick={() => setDark((d) => !d)} aria-label="Basculer le thème">
                {dark ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
              </Button>
              <button
                className="md:hidden inline-flex items-center justify-center p-2 rounded-md text-foreground hover:bg-accent"
                onClick={() => setOpen((o) => !o)}
                aria-label="Menu"
              >
                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16m-7 6h7" />
                </svg>
              </button>
            </div>
          </div>
          <div
            className={cn(
              'flex flex-col gap-1 pb-4 md:flex md:flex-row md:items-center md:justify-end md:pb-0',
              open ? 'md:hidden' : 'hidden'
            )}
          >
            {NAV.map((item) => (
              <NavLink
                key={item.name}
                to={item.href}
                className={({ isActive }) =>
                  cn(
                    'px-3 py-2 rounded-md text-sm font-medium transition-colors',
                    isActive ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent'
                  )
                }
              >
                {item.name}
              </NavLink>
            ))}
          </div>
        </div>
      </nav>
      {open && (
        <div className="fixed inset-0 z-50 bg-background/95 backdrop-blur md:hidden">
          <div className="absolute right-4 top-4">
            <Button onClick={() => setOpen(false)}>Fermer</Button>
          </div>
          <nav className="px-6 space-y-2">
            {NAV.map((item) => (
              <NavLink
                key={item.name}
                to={item.href}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  cn(
                    'block px-4 py-3 rounded-lg text-base',
                    isActive ? 'bg-primary text-primary-foreground' : 'text-foreground hover:bg-accent'
                  )
                }
              >
                {item.name}
              </NavLink>
            ))}
          </nav>
        </div>
      )}
    </>
  );
}
