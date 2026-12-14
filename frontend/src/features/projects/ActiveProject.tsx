import { useQuery } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { api } from "../../lib/api";
import type { Project } from "../../lib/types";

const STORAGE_KEY = "vigil.project";

interface ActiveProjectValue {
  projects: Project[];
  /** The selected project, or null when there are none / still loading. */
  project: Project | null;
  loading: boolean;
  setProjectId: (id: string) => void;
}

const ActiveProjectContext = createContext<ActiveProjectValue | null>(null);

function readStored(): string | null {
  try {
    return globalThis.localStorage?.getItem(STORAGE_KEY) ?? null;
  } catch {
    return null;
  }
}

export const projectsQueryKey = ["projects"] as const;

export function ActiveProjectProvider({ children }: { children: ReactNode }) {
  const query = useQuery({ queryKey: projectsQueryKey, queryFn: () => api<Project[]>("/projects") });
  const [selected, setSelected] = useState<string | null>(readStored);

  const projects = useMemo(() => query.data ?? [], [query.data]);
  const project = useMemo(
    () =>
      projects.find((p) => p.id === selected) ??
      projects.find((p) => p.status !== "archived") ??
      projects[0] ??
      null,
    [projects, selected],
  );

  const setProjectId = useCallback((id: string) => {
    setSelected(id);
    try {
      globalThis.localStorage?.setItem(STORAGE_KEY, id);
    } catch {
      /* ignore */
    }
  }, []);

  const value = useMemo(
    () => ({ projects, project, loading: query.isPending, setProjectId }),
    [projects, project, query.isPending, setProjectId],
  );
  return <ActiveProjectContext.Provider value={value}>{children}</ActiveProjectContext.Provider>;
}

export function useActiveProject(): ActiveProjectValue {
  const value = useContext(ActiveProjectContext);
  if (!value) throw new Error("useActiveProject must be used inside <ActiveProjectProvider>");
  return value;
}
