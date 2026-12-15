import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useInitialParam } from "../../lib/hooks";
import { RequireProject } from "../../components/RequireProject";
import { PageHeader } from "../../components/ui/States";
import { HostsPanel } from "./HostsPanel";
import { TargetsPanel } from "./TargetsPanel";
import { canEditProject } from "../../lib/permissions";

type Tab = "hosts" | "scope";

export function HostsPage() {
  const { t } = useTranslation("hosts");
  const [tab, setTab] = useState<Tab>(useInitialParam("tab", ["hosts", "scope"] as const) || "hosts");

  return (
    <section>
      <PageHeader title={t("title")} />
      <RequireProject>
        {(project) => {
          const canEdit = canEditProject(project);
          return (
            <>
              <div role="tablist" className="mb-4 flex gap-1 border-b border-border">
                {(["hosts", "scope"] as const).map((id) => (
                  <button
                    key={id}
                    role="tab"
                    type="button"
                    aria-selected={tab === id}
                    onClick={() => setTab(id)}
                    className={`-mb-px border-b-2 px-3 py-2 text-sm ${
                      tab === id ? "border-accent text-accent" : "border-transparent text-muted hover:text-text"
                    }`}
                  >
                    {t(`tabs.${id}`)}
                  </button>
                ))}
              </div>
              {tab === "hosts" ? (
                <HostsPanel projectId={project.id} canEdit={canEdit} />
              ) : (
                <TargetsPanel projectId={project.id} canEdit={canEdit} />
              )}
            </>
          );
        }}
      </RequireProject>
    </section>
  );
}
