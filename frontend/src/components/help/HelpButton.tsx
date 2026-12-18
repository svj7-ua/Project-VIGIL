import { useTranslation } from "react-i18next";

import type { HelpTarget } from "./HelpContext";
import { useHelp } from "./HelpContext";

interface Props {
  target: HelpTarget;
  /** Short name of what the help is about; used for the accessible name. */
  subject: string;
}

/** Small “?” next to a field or title. Help is never shown until this is pressed. */
export function HelpButton({ target, subject }: Props) {
  const { t } = useTranslation("help");
  const { open } = useHelp();
  const label = t("openFor", { subject });
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={() => open(target)}
      className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-border text-xs text-muted transition hover:border-accent hover:text-accent"
    >
      ?
    </button>
  );
}
