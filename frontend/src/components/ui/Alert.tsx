import type { ReactNode } from "react";

export function Alert({ children, tone = "error" }: { children: ReactNode; tone?: "error" | "success" }) {
  const style =
    tone === "error"
      ? "border-sev-critical/50 bg-sev-critical/10 text-sev-critical"
      : "border-accent/50 bg-accent-dim/40 text-accent";
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`rounded border px-3 py-2 text-sm ${style}`}>
      {children}
    </div>
  );
}
