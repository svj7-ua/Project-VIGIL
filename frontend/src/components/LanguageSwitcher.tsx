import { useTranslation } from "react-i18next";

import { useOptionalSession } from "../features/auth/session";
import { SUPPORTED_LOCALES, isLocale, setLocale } from "../i18n";
import { send } from "../lib/api";
import type { User } from "../lib/types";

export function LanguageSwitcher() {
  const { t, i18n } = useTranslation();
  const session = useOptionalSession();
  const id = "language-select";

  const change = async (locale: string) => {
    if (!isLocale(locale)) return;
    await setLocale(locale);
    if (session?.user) {
      // Persist the choice in the account so it follows the user to the next login.
      try {
        session.setUser(await send<User>("PATCH", "/auth/me", { locale }));
      } catch {
        /* the UI language already changed; saving is best effort */
      }
    }
  };

  return (
    <div className="flex items-center gap-2">
      <label htmlFor={id} className="text-xs text-muted">
        {t("language.label")}
      </label>
      <select
        id={id}
        value={i18n.language}
        onChange={(e) => void change(e.target.value)}
        className="rounded border border-border bg-surface-2 px-2 py-1 text-sm text-text"
      >
        {SUPPORTED_LOCALES.map((locale) => (
          <option key={locale} value={locale}>
            {t(`language.${locale}`)}
          </option>
        ))}
      </select>
    </div>
  );
}
