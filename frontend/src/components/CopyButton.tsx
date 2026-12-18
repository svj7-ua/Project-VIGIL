import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { copyText } from "../lib/clipboard";
import { Button } from "./ui/Button";

/** Copy-to-clipboard button. It only copies: VIGIL never runs commands. */
export function CopyButton({ text, label, className }: { text: string; label?: string; className?: string }) {
  const { t } = useTranslation();
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  const timer = useRef<ReturnType<typeof setTimeout>>();
  useEffect(() => () => clearTimeout(timer.current), []);

  async function copy() {
    setState((await copyText(text)) ? "copied" : "failed");
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setState("idle"), 1800);
  }

  return (
    <Button small variant="ghost" className={className} onClick={() => void copy()} aria-live="polite">
      {state === "copied" ? t("actions.copied") : state === "failed" ? t("actions.copyFailed") : (label ?? t("actions.copy"))}
    </Button>
  );
}
