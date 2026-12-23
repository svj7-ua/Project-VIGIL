import { useTranslation } from "react-i18next";
import { Link, Route, Routes } from "react-router-dom";

import { Loading, QueryError } from "../components/ui/States";
import { LoginPage } from "../features/auth/LoginPage";
import { SetupPage } from "../features/auth/SetupPage";
import { SessionProvider, useSession } from "../features/auth/session";
import { DashboardPage } from "../features/dashboard/DashboardPage";
import { SearchPage } from "../features/search/SearchPage";
import { ActivityPage } from "../features/activity/ActivityPage";
import { CommandsPage } from "../features/commands/CommandsPage";
import { CredentialsPage } from "../features/credentials/CredentialsPage";
import { JournalPage } from "../features/journal/JournalPage";
import { FlagsPage } from "../features/ctf/FlagsPage";
import { WalkthroughPage } from "../features/ctf/WalkthroughPage";
import { ToolsPage } from "../features/knowledge/ToolsPage";
import { PortDetailPage } from "../features/ports/PortDetailPage";
import { FindingDetailPage } from "../features/findings/FindingDetailPage";
import { FindingsPage } from "../features/findings/FindingsPage";
import { VulnerabilitiesPage } from "../features/vulnerabilities/VulnerabilitiesPage";
import { VulnerabilityDetailPage } from "../features/vulnerabilities/VulnerabilityDetailPage";
import { HostsPage } from "../features/hosts/HostsPage";
import { ActiveProjectProvider } from "../features/projects/ActiveProject";
import { ProjectsPage } from "../features/projects/ProjectsPage";
import { HostDetailPage } from "../features/ports/HostDetailPage";
import { PortsPage } from "../features/ports/PortsPage";
import { SettingsPage } from "../features/settings/SettingsPage";
import { Layout } from "./Layout";
import { NAV_ITEMS } from "./navigation";

function Placeholder({ labelKey }: { labelKey: string }) {
  const { t } = useTranslation();
  return (
    <section>
      <h1 className="mb-2 text-xl font-semibold">{t(labelKey, { ns: "nav" })}</h1>
      <p className="text-muted">{t("placeholder.comingSoon")}</p>
    </section>
  );
}

function NotFound() {
  const { t } = useTranslation();
  return (
    <section>
      <h1 className="mb-2 text-xl font-semibold">{t("notFound.title")}</h1>
      <Link to="/" className="text-accent underline">
        {t("notFound.back")}
      </Link>
    </section>
  );
}

/** Routes with a real screen in this phase; the rest are placeholders until their phase. */
const IMPLEMENTED: Record<string, JSX.Element> = {
  "/": <DashboardPage />,
  "/projects": <ProjectsPage />,
  "/hosts": <HostsPage />,
  "/ports": <PortsPage />,
  "/vulnerabilities": <VulnerabilitiesPage />,
  "/findings": <FindingsPage />,
  "/journal": <JournalPage />,
  "/flags": <FlagsPage />,
  "/walkthrough": <WalkthroughPage />,
  "/credentials": <CredentialsPage />,
  "/commands": <CommandsPage />,
  "/tools": <ToolsPage />,
  "/activity": <ActivityPage />,
  "/settings": <SettingsPage />,
};

function AuthenticatedRoutes() {
  return (
    <ActiveProjectProvider>
      <Routes>
        <Route element={<Layout />}>
          {NAV_ITEMS.map(({ to, labelKey }) => (
            <Route
              key={to}
              path={to === "/" ? undefined : to}
              index={to === "/"}
              element={IMPLEMENTED[to] ?? <Placeholder labelKey={labelKey} />}
            />
          ))}
          <Route path="/hosts/:hostId" element={<HostDetailPage />} />
          <Route path="/ports/:portId" element={<PortDetailPage />} />
          <Route path="/tools/topic/:topicId" element={<ToolsPage />} />
          <Route path="/tools/:toolId" element={<ToolsPage />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="/vulnerabilities/:id" element={<VulnerabilityDetailPage />} />
          <Route path="/findings/:id" element={<FindingDetailPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </ActiveProjectProvider>
  );
}

/** Decides what to show from the session: loading, first-run setup, login or the app. */
function Gate() {
  const { user, loading, error, retry, authRequired, setupRequired } = useSession();
  if (loading) return <Loading />;
  // Never fall back to a login form that cannot work (personal mode) because of a failed request.
  if (error || (!user && !authRequired)) return <QueryError error={error} onRetry={retry} />;
  if (!user) return setupRequired ? <SetupPage /> : <LoginPage />;
  return <AuthenticatedRoutes />;
}

export function App() {
  return (
    <SessionProvider>
      <Gate />
    </SessionProvider>
  );
}
