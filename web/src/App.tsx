import { lazy, Suspense } from 'react';
import { Route, Routes } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { CompanySkeleton } from './components/CompanySkeleton';
import { HealthProvider } from './lib/health';
import { HomePage } from './pages/HomePage';
import { NotFoundPage } from './pages/NotFoundPage';
import { TermsPage } from './pages/TermsPage';

// The company page carries the charting library, so load it on demand.
const CompanyPage = lazy(() => import('./pages/CompanyPage'));
const CompaniesPage = lazy(() => import('./pages/CompaniesPage'));
const PracticeListPage = lazy(() => import('./pages/PracticeListPage'));
const PracticeCasePage = lazy(() => import('./pages/PracticeCasePage'));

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
          <Route
            path="companies"
            element={
              <Suspense fallback={null}>
                <CompaniesPage />
              </Suspense>
            }
          />
          <Route
            path="practice"
            element={
              <Suspense fallback={null}>
                <PracticeListPage />
              </Suspense>
            }
          />
          <Route
            path="practice/:id"
            element={
              <Suspense fallback={<CompanySkeleton />}>
                <PracticeCasePage />
              </Suspense>
            }
          />
          <Route path="terms" element={<TermsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </HealthProvider>
  );
}
