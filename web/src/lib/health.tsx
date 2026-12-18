import { createContext, useContext, type ReactNode } from 'react';
import type { Health } from '../types';
import { getHealth } from './api';
import { useAsync } from './useAsync';

const HealthContext = createContext<Health | null>(null);

export function HealthProvider({ children }: { children: ReactNode }) {
  const health = useAsync(getHealth, 'health');
  return <HealthContext.Provider value={health.status === 'success' ? health.data : null}>{children}</HealthContext.Provider>;
}

/** Server health, or null while loading or if the server is unreachable. */
export function useHealth(): Health | null {
  return useContext(HealthContext);
}
