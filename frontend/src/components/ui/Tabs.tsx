import * as React from 'react';
import { useState } from 'react';
import { cn } from '@/utils/cn';

interface TabsProps {
  children: React.ReactNode;
  defaultValue?: string;
  value?: string;
  onValueChange?: (value: string) => void;
  className?: string;
}

const TabsContext = React.createContext<{
  value: string;
  onValueChange: (value: string) => void;
} | null>(null);

export function Tabs({
  children,
  defaultValue,
  value,
  onValueChange,
  className,
}: TabsProps) {
  const [uncontrolledValue, setUncontrolledValue] = useState(defaultValue ?? '');
  const controlled = value !== undefined;
    const current = controlled ? value : uncontrolledValue;
  const handleChange = (next: string) => {
    if (!controlled) setUncontrolledValue(next);
    onValueChange?.(next);
  };
  return (
    <TabsContext.Provider value={{ value: current, onValueChange: handleChange }}>
      <div className={cn('flex w-full border-b border-background', className)}>{children}</div>
    </TabsContext.Provider>
  );
}


function TabsList({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={cn('inline-flex', className)}>{children}</div>
  );
}

interface TabsTriggerProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  value: string;
  className?: string;
}

export function TabsTrigger({ value, className, ...props }: TabsTriggerProps) {
  const ctx = React.useContext(TabsContext);
  const active = ctx?.value === value;
  if (!ctx) throw new Error('TabsTrigger must be used within Tabs');
  return (
    <button
      type="button"
      onClick={() => ctx.onValueChange(value)}
      className={cn(
        'inline-flex items-center justify-center whitespace-nowrap rounded-t-xl px-4 py-2 text-sm font-medium transition-colors data-[state=active]:bg-background data-[state=active]:text-primary data-[state=active]:shadow-sm data-[state=inactive]:text-muted-foreground',
        className
      )}
      data-state={active ? 'active' : 'inactive'}
      {...props}
    />
  );
}

interface TabsContentProps {
  value: string;
  className?: string;
  children: React.ReactNode;
}

export function TabsContent({ value, className, children }: TabsContentProps) {
  const ctx = React.useContext(TabsContext);
  if (!ctx) throw new Error('TabsContent must be used within Tabs');
  const active = ctx.value === value;
  return (
    <div className={cn('mt-2', className)}>
      {active ? <div data-state="active" className="animate-in fade-in zoom-in duration-200">{children}</div> : null}
    </div>
  );
}

Tabs.displayName = 'Tabs';
TabsList.displayName = 'TabsList';
TabsTrigger.displayName = 'TabsTrigger';
TabsContent.displayName = 'TabsContent';

export { TabsList };
