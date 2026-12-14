import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { useDebounced } from "../../lib/hooks";
import { Input, Select } from "./Field";

export interface SelectOption {
  id: string;
  label: string;
}

interface Props {
  id: string;
  ariaLabel: string;
  value: string;
  onChange: (id: string, option?: SelectOption) => void;
  /** Text of the empty option. */
  emptyLabel: string;
  searchPlaceholder: string;
  /** Query key prefix; must start with `[kind, projectId, ...]` so project data invalidation hits it. */
  queryKey: readonly unknown[];
  /** Loads the options matching the typed text (the server does the filtering and the limit). */
  fetchOptions: (q: string) => Promise<SelectOption[]>;
  /** The currently chosen option, shown even when it is not among the search results. */
  selected?: SelectOption | null;
  /** Ids that cannot be chosen (already added). */
  exclude?: readonly string[];
  disabled?: boolean;
}

/**
 * A select backed by server-side search: a small box filters the options, so it keeps working
 * with thousands of rows instead of loading a fixed first page.
 */
export function AsyncSelect({
  id,
  ariaLabel,
  value,
  onChange,
  emptyLabel,
  searchPlaceholder,
  queryKey,
  fetchOptions,
  selected,
  exclude = [],
  disabled,
}: Props) {
  const [text, setText] = useState("");
  const q = useDebounced(text.trim());
  const query = useQuery({
    queryKey: [...queryKey, "search", q],
    queryFn: () => fetchOptions(q),
    placeholderData: (previous) => previous,
  });

  const options = (query.data ?? []).filter((o) => !exclude.includes(o.id));
  const shown = selected && value === selected.id && !options.some((o) => o.id === selected.id) ? [selected, ...options] : options;

  return (
    <div className="space-y-1">
      <Input
        type="search"
        aria-label={searchPlaceholder}
        placeholder={searchPlaceholder}
        value={text}
        disabled={disabled}
        maxLength={100}
        onChange={(e) => setText(e.target.value)}
      />
      <Select id={id} aria-label={ariaLabel} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value, shown.find((o) => o.id === e.target.value))}>
        <option value="">{emptyLabel}</option>
        {shown.map((o) => (
          <option key={o.id} value={o.id}>
            {o.label}
          </option>
        ))}
      </Select>
    </div>
  );
}
