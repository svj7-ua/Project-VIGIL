import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "./Button";

export interface Column<T> {
  key: string;
  header: ReactNode;
  cell: (row: T) => ReactNode;
  className?: string;
}

interface Props<T> {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  onRowClick?: (row: T) => void;
  empty?: ReactNode;
  caption?: string;
}

export function DataTable<T>({ columns, rows, rowKey, onRowClick, empty, caption }: Props<T>) {
  const { t } = useTranslation();
  if (rows.length === 0) {
    return (
      <div className="rounded border border-dashed border-border p-6 text-center text-sm text-muted">
        {empty ?? t("labels.noResults")}
      </div>
    );
  }
  return (
    <div className="overflow-x-auto rounded border border-border">
      <table className="w-full border-collapse text-left text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead className="bg-surface text-xs uppercase tracking-wide text-muted">
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col" className={`px-3 py-2 font-medium ${c.className ?? ""}`}>
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
              className={`border-t border-border ${onRowClick ? "cursor-pointer hover:bg-surface-2" : ""}`}
            >
              {columns.map((c) => (
                <td key={c.key} className={`px-3 py-2 align-top ${c.className ?? ""}`}>
                  {c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface PaginationProps {
  total: number;
  limit: number;
  offset: number;
  onChange: (offset: number) => void;
}

export function Pagination({ total, limit, offset, onChange }: PaginationProps) {
  const { t } = useTranslation();
  if (total <= limit) return null;
  const from = offset + 1;
  const to = Math.min(offset + limit, total);
  return (
    <div className="mt-3 flex items-center justify-between text-xs text-muted">
      <span>{t("labels.page", { from, to, total })}</span>
      <div className="flex gap-2">
        <Button small disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - limit))}>
          {t("labels.previous")}
        </Button>
        <Button small disabled={to >= total} onClick={() => onChange(offset + limit)}>
          {t("labels.next")}
        </Button>
      </div>
    </div>
  );
}
