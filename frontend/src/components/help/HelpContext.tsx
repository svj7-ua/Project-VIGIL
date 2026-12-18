import { createContext, useCallback, useContext, useMemo, useState } from "react";
import type { ReactNode } from "react";

import type { ContextInfo } from "../../knowledge/context";

/** What the help drawer shows. It only ever opens because the user asked for it. */
export type HelpTarget =
  | { kind: "tool"; toolId: string; commandId?: string }
  | { kind: "topic"; topicId: string }
  | { kind: "context"; subject: string; info: ContextInfo };

interface HelpState {
  current: HelpTarget | null;
  canGoBack: boolean;
  /** Opens the drawer on a target, forgetting where it was before. */
  open: (target: HelpTarget) => void;
  /** Moves to another target inside the open drawer, keeping a way back. */
  push: (target: HelpTarget) => void;
  back: () => void;
  close: () => void;
}

const Ctx = createContext<HelpState | null>(null);

export function HelpProvider({ children }: { children: ReactNode }) {
  const [stack, setStack] = useState<HelpTarget[]>([]);
  const open = useCallback((target: HelpTarget) => setStack([target]), []);
  const push = useCallback((target: HelpTarget) => setStack((s) => [...s, target]), []);
  const back = useCallback(() => setStack((s) => s.slice(0, -1)), []);
  const close = useCallback(() => setStack([]), []);
  const value = useMemo<HelpState>(
    () => ({ current: stack[stack.length - 1] ?? null, canGoBack: stack.length > 1, open, push, back, close }),
    [stack, open, push, back, close],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

const NOOP: HelpState = { current: null, canGoBack: false, open: () => {}, push: () => {}, back: () => {}, close: () => {} };

/** Outside a provider (isolated tests) the help is simply inert. */
export function useHelp(): HelpState {
  return useContext(Ctx) ?? NOOP;
}
