export interface NavItem {
  /** Route path. */
  to: string;
  /** Key in the `nav` i18n namespace. */
  labelKey: string;
}

export const NAV_ITEMS: readonly NavItem[] = [
  { to: "/", labelKey: "dashboard" },
  { to: "/projects", labelKey: "projects" },
  { to: "/hosts", labelKey: "hosts" },
  { to: "/ports", labelKey: "ports" },
  { to: "/vulnerabilities", labelKey: "vulnerabilities" },
  { to: "/findings", labelKey: "findings" },
  { to: "/journal", labelKey: "journal" },
  { to: "/flags", labelKey: "flags" },
  { to: "/walkthrough", labelKey: "walkthrough" },
  { to: "/credentials", labelKey: "credentials" },
  { to: "/commands", labelKey: "commands" },
  { to: "/tools", labelKey: "tools" },
  { to: "/activity", labelKey: "activity" },
  { to: "/settings", labelKey: "settings" },
];
