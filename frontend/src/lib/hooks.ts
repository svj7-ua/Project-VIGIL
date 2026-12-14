import type { QueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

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
