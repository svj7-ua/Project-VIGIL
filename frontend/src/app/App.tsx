import { useTranslation } from "react-i18next";
import { Link, Route, Routes } from "react-router-dom";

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

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        {NAV_ITEMS.map(({ to, labelKey }) => (
          <Route
            key={to}
            path={to === "/" ? undefined : to}
            index={to === "/"}
            element={<Placeholder labelKey={labelKey} />}
          />
        ))}
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
