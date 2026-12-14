import type { QueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

/** Delays a fast-changing value (search boxes) so we do not query on every keystroke. */
export function useDebounced<T>(value: T, ms = 300): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return debounced;
}

/**
 * Query keys of project data follow `[kind, projectId, ...]`. After any change to a project's
 * data, everything cached for that project is refetched (it is small and always consistent).
 */
export function invalidateProjectData(qc: QueryClient, projectId: string): Promise<void> {
  return qc.invalidateQueries({ predicate: (q) => q.queryKey[1] === projectId });
}

/**
 * Initial value of a list filter taken from the URL (`/vulnerabilities?severity=high`), so the
 * dashboard and the search can open a list already filtered. Read once on mount; unknown values
 * are ignored when `allowed` is given.
 */
export function useInitialParam<T extends string = string>(name: string, allowed?: readonly T[]): T | "" {
  const [params] = useSearchParams();
  const [value] = useState(() => {
    const v = params.get(name) ?? "";
    return allowed && !(allowed as readonly string[]).includes(v) ? "" : v;
  });
  return value as T | "";
}
