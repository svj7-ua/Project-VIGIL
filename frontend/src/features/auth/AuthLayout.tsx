import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { LanguageSwitcher } from "../../components/LanguageSwitcher";

export function AuthLayout({ title, children }: { title: string; children: ReactNode }) {
  const { t } = useTranslation();
  return (
    <main className="flex min-h-full flex-col items-center justify-center gap-6 p-6">
      <div className="text-center">
        <div className="font-mono text-3xl font-semibold tracking-widest text-accent">{t("app.name")}</div>
        <p className="mt-1 max-w-sm text-xs text-muted">{t("app.tagline")}</p>
      </div>
      <section className="w-full max-w-sm rounded-lg border border-border bg-surface p-5">
        <h1 className="mb-4 text-lg font-semibold">{title}</h1>
        {children}
      </section>
      <LanguageSwitcher />
    </main>
  );
}
