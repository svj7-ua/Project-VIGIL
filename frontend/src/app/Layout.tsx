import { useTranslation } from "react-i18next";
import { NavLink, Outlet } from "react-router-dom";

import { ArchivedBanner } from "../components/ArchivedBanner";
import { ApiStatus } from "../components/ApiStatus";
import { HelpProvider } from "../components/help/HelpContext";
import { HelpDrawer } from "../components/help/HelpDrawer";
import { GlobalSearch } from "../components/GlobalSearch";
import { LanguageSwitcher } from "../components/LanguageSwitcher";
import { Button } from "../components/ui/Button";
import { useSession } from "../features/auth/session";
import { useActiveProject } from "../features/projects/ActiveProject";
import { NAV_ITEMS } from "./navigation";

export function Layout() {
  const { t } = useTranslation();
  const { user, logout, authRequired } = useSession();
  const { projects, project, setProjectId } = useActiveProject();

  return (
    <HelpProvider>
    <div className="flex h-full flex-col md:flex-row print:block print:h-auto">
      <aside className="no-print flex shrink-0 flex-col border-b border-border bg-surface md:w-60 md:border-b-0 md:border-r">
        <div className="border-b border-border px-4 py-2 md:py-4">
          <div className="font-mono text-lg font-semibold tracking-widest text-accent">
            {t("app.name")}
          </div>
        </div>
        <nav aria-label={t("mainNavigation", { ns: "nav" })} className="flex gap-0.5 overflow-x-auto p-2 md:block md:flex-1 md:space-y-0.5 md:overflow-visible">
          {NAV_ITEMS.map(({ to, labelKey }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `block shrink-0 whitespace-nowrap rounded px-3 py-2 text-sm ${
                  isActive
                    ? "bg-accent-dim text-accent"
                    : "text-muted hover:bg-surface-2 hover:text-text"
                }`
              }
            >
              {t(labelKey, { ns: "nav" })}
            </NavLink>
          ))}
        </nav>
        <div className="hidden border-t border-border p-3 md:block">
          <ApiStatus />
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print flex flex-wrap items-center justify-between gap-2 border-b border-border bg-surface px-3 py-3 md:px-6">
          <div className="flex min-w-0 items-center gap-2">
            <label htmlFor="active-project" className="text-xs text-muted">
              {t("project.select")}
            </label>
            <select
              id="active-project"
              value={project?.id ?? ""}
              onChange={(e) => setProjectId(e.target.value)}
              disabled={projects.length === 0}
              className="max-w-[16rem] truncate rounded border border-border bg-surface-2 px-2 py-1 text-sm text-text"
            >
              {projects.length === 0 && <option value="">{t("project.none")}</option>}
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-wrap items-center gap-2 md:gap-4">
            <GlobalSearch />
            <LanguageSwitcher />
            {authRequired && (
              <>
                <span className="hidden text-xs text-muted lg:inline">
                  {t("userMenu.signedInAs", { name: user?.display_name || user?.username })}
                </span>
                <Button small onClick={() => void logout()}>
                  {t("userMenu.logout")}
                </Button>
              </>
            )}
          </div>
        </header>
        <main className="flex-1 overflow-auto p-3 md:p-6 print:overflow-visible print:p-0">
          {project && (
            <div className="no-print">
              <ArchivedBanner project={project} />
            </div>
          )}
          <Outlet />
        </main>
      </div>
      <HelpDrawer />
    </div>
    </HelpProvider>
  );
}
