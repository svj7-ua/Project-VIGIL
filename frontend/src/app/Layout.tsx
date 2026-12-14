import { useTranslation } from "react-i18next";
import { NavLink, Outlet } from "react-router-dom";

import { ApiStatus } from "../components/ApiStatus";
import { LanguageSwitcher } from "../components/LanguageSwitcher";
import { NAV_ITEMS } from "./navigation";

export function Layout() {
  const { t } = useTranslation();

  return (
    <div className="flex h-full">
      <aside className="flex w-60 shrink-0 flex-col border-r border-border bg-surface">
        <div className="border-b border-border px-4 py-4">
          <div className="font-mono text-lg font-semibold tracking-widest text-accent">
            {t("app.name")}
          </div>
        </div>
        <nav aria-label={t("mainNavigation", { ns: "nav" })} className="flex-1 space-y-0.5 p-2">
          {NAV_ITEMS.map(({ to, labelKey }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `block rounded px-3 py-2 text-sm ${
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
        <div className="border-t border-border p-3">
          <ApiStatus />
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-border bg-surface px-6 py-3">
          <p className="truncate text-xs text-muted">{t("app.tagline")}</p>
          <LanguageSwitcher />
        </header>
        <main className="flex-1 overflow-auto p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
