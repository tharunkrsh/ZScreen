import { lazy, Suspense } from 'react';
import { Route, Routes } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { CompanySkeleton } from './components/CompanySkeleton';
import { HealthProvider } from './lib/health';
import { HomePage } from './pages/HomePage';
import { NotFoundPage } from './pages/NotFoundPage';

// The company page carries the charting library, so load it on demand.
const CompanyPage = lazy(() => import('./pages/CompanyPage'));

export function App() {
  return (
    <HealthProvider>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<HomePage />} />
          <Route
            path="company/:ticker"
            element={
              <Suspense fallback={<CompanySkeleton />}>
                <CompanyPage />
              </Suspense>
            }
          />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </HealthProvider>
  );
}
