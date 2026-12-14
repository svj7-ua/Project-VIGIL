import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { EnumBadge } from "../../components/ui/Badge";
import { DataTable, Pagination } from "../../components/ui/DataTable";
import type { Column } from "../../components/ui/DataTable";
import { Modal } from "../../components/ui/Modal";
import { Loading, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import { formatDateTime } from "../../lib/format";
import type { Observation, Page } from "../../lib/types";

const LIMIT = 15;

interface Props {
  projectId: string;
  portId: string;
  label: string;
  onClose: () => void;
}

export function PortHistory({ projectId, portId, label, onClose }: Props) {
  const { t } = useTranslation(["ports", "enums"]);
  const [offset, setOffset] = useState(0);
  const query = useQuery({
    queryKey: ["port-history", projectId, portId, offset],
    queryFn: () =>
      api<Page<Observation>>(`/projects/${projectId}/ports/${portId}/observations${qs({ limit: LIMIT, offset })}`),
  });

  const columns: Column<Observation>[] = [
    { key: "at", header: t("ports:history.observedAt"), cell: (o) => formatDateTime(o.observed_at) },
    { key: "state", header: t("ports:fields.state"), cell: (o) => <EnumBadge kind="portState" value={o.state} /> },
    {
      key: "service",
      header: t("ports:fields.service"),
      cell: (o) =>
        [o.service_name, o.service_product, o.service_version].filter(Boolean).join(" ") || (
          <span className="text-muted">{t("ports:service.none")}</span>
        ),
    },
    { key: "source", header: t("ports:history.source"), cell: (o) => <span className="text-xs text-muted">{t(`enums:source.${o.source}`)}</span> },
  ];

  return (
    <Modal title={`${t("ports:history.title")} — ${label}`} onClose={onClose} wide>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <>
          <DataTable columns={columns} rows={query.data.items} rowKey={(o) => o.id} empty={t("ports:history.empty")} />
          <Pagination total={query.data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </>
      )}
    </Modal>
  );
}
