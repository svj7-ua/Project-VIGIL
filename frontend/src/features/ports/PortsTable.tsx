import { useTranslation } from "react-i18next";

import { Badge, EnumBadge } from "../../components/ui/Badge";
import { DataTable } from "../../components/ui/DataTable";
import type { Column } from "../../components/ui/DataTable";
import { formatDateTime } from "../../lib/format";
import type { Port } from "../../lib/types";

/** Service summary cell: "name product version" plus warning badges. */
export function ServiceCell({ port }: { port: Port }) {
  const { t } = useTranslation("ports");
  const s = port.service;
  if (!s) return <span className="text-muted">{t("service.none")}</span>;
  return (
    <div>
      <span>{[s.name, s.product, s.version].filter(Boolean).join(" ")}</span>
      <div className="mt-1 flex flex-wrap gap-1">
        {s.is_outdated && <Badge tone="warn">{t("flags.outdated")}</Badge>}
        {s.is_misconfigured && <Badge tone="bad">{t("flags.misconfigured")}</Badge>}
      </div>
    </div>
  );
}

export function portColumns(t: (key: string) => string): Column<Port>[] {
  return [
    {
      key: "port",
      header: t("ports:fields.number"),
      cell: (p) => (
        <span className="font-mono">
          {p.number}/{p.protocol}
        </span>
      ),
    },
    { key: "state", header: t("ports:fields.state"), cell: (p) => <EnumBadge kind="portState" value={p.state} /> },
    { key: "service", header: t("ports:fields.service"), cell: (p) => <ServiceCell port={p} /> },
    {
      key: "seen",
      header: t("ports:fields.lastSeen"),
      cell: (p) => <span className="text-xs text-muted">{formatDateTime(p.last_seen_at)}</span>,
    },
  ];
}

export { DataTable };
