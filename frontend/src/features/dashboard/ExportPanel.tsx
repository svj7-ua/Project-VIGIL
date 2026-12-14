import { useTranslation } from "react-i18next";

const ENTITIES = ["hosts", "ports", "vulnerabilities", "findings"] as const;
const link =
  "rounded border border-border bg-surface-2 px-2 py-1 text-xs hover:border-accent hover:text-accent";

/**
 * Plain same-origin GET links: the session cookie authenticates them, they change nothing and the
 * server answers with `Content-Disposition: attachment`.
 */
export function ExportPanel({ projectId }: { projectId: string }) {
  const { t } = useTranslation("dashboard");
  const base = `/api/projects/${projectId}`;
  return (
    <section aria-label={t("export.title")} className="rounded-lg border border-border bg-surface p-4">
      <h2 className="mb-1 font-semibold">{t("export.title")}</h2>
      <p className="mb-3 text-xs text-muted">{t("export.hint")}</p>
      <div className="flex flex-wrap items-center gap-2">
        <a className={link} href={`${base}/export.json`} download>
          {t("export.json")}
        </a>
        <span className="mx-1 text-xs text-muted">{t("export.csv")}:</span>
        {ENTITIES.map((e) => (
          <a key={e} className={link} href={`${base}/export/${e}.csv`} download>
            {t(`export.entities.${e}`)}
          </a>
        ))}
      </div>
    </section>
  );
}
