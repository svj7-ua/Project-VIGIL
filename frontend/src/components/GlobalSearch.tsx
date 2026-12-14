import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router-dom";

/** Header search box: Enter opens `/search?q=`; `/` focuses it from anywhere outside a field. */
export function GlobalSearch() {
  const { t } = useTranslation("search");
  const navigate = useNavigate();
  const location = useLocation();
  const ref = useRef<HTMLInputElement>(null);
  const [value, setValue] = useState(
    () => (location.pathname === "/search" ? (new URLSearchParams(location.search).get("q") ?? "") : ""),
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
      const el = e.target as HTMLElement | null;
      if (el && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName))) return;
      e.preventDefault();
      ref.current?.focus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <form
      role="search"
      onSubmit={(e) => {
        e.preventDefault();
        const q = value.trim();
        if (q.length >= 2) navigate(`/search?q=${encodeURIComponent(q)}`);
      }}
    >
      <input
        ref={ref}
        type="search"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        maxLength={100}
        aria-label={t("label")}
        placeholder={t("placeholder")}
        className="w-40 rounded md:w-56 border border-border bg-surface-2 px-2 py-1 text-sm text-text placeholder:text-muted"
      />
    </form>
  );
}
