import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Spinner } from "./components/ui";
import { I18nProvider } from "./i18n";
import { AppStateProvider } from "./lib/app-state";

// Chargement paresseux : Monaco, Three.js et Plotly ne sont chargés que sur les pages qui les utilisent.
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Projects = lazy(() => import("./pages/Projects"));
const Simulations = lazy(() => import("./pages/Simulations"));
const Lab3D = lazy(() => import("./pages/Lab3D"));
const IDE = lazy(() => import("./pages/IDE"));
const Assistant = lazy(() => import("./pages/Assistant"));
const Research = lazy(() => import("./pages/Research"));
const Reports = lazy(() => import("./pages/Reports"));
const SettingsPage = lazy(() => import("./pages/Settings"));

function Loading() {
  return (
    <div className="h-full flex items-center justify-center">
      <Spinner className="size-6" />
    </div>
  );
}

export function App() {
  return (
    <I18nProvider>
      <AppStateProvider>
        <BrowserRouter>
          <Suspense fallback={<Loading />}>
            <Routes>
              <Route element={<Layout />}>
                <Route index element={<Dashboard />} />
                <Route path="projects/*" element={<Projects />} />
                <Route path="simulations/*" element={<Simulations />} />
                <Route path="lab3d/*" element={<Lab3D />} />
                <Route path="ide/*" element={<IDE />} />
                <Route path="assistant" element={<Assistant />} />
                <Route path="research/*" element={<Research />} />
                <Route path="reports/*" element={<Reports />} />
                <Route path="settings" element={<SettingsPage />} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AppStateProvider>
    </I18nProvider>
  );
}
