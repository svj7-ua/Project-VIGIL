/** Domain types, taken from the schema generated from the backend (`npm run api:types`). */
import type { components } from "./api-types";

type S = components["schemas"];

export type User = S["UserOut"];
export type AuthStatus = S["AuthStatus"];
export type Project = S["ProjectOut"];
export type Target = S["TargetOut"];
export type Host = S["HostOut"];
export type Tag = S["TagOut"];
export type Port = S["PortOut"];
export type ProjectPort = S["ProjectPortOut"];
export type Service = S["ServiceOut"];
export type Observation = S["ObservationOut"];
export type Vulnerability = S["VulnerabilityOut"];
export type VulnerabilityRef = S["VulnerabilityRef"];
export type Finding = S["FindingOut"];
export type FindingAsset = S["AssetOut"];
export type Evidence = S["EvidenceOut"];
export type Note = S["NoteOut"];
export type Activity = S["ActivityOut"];

export type Severity = Vulnerability["severity"];
export type VulnerabilityStatus = Vulnerability["status"];
export type FindingStatus = Finding["status"];

export type ProjectStatus = Project["status"];
export type TargetType = Target["type"];
export type HostStatus = Host["status"];
export type PortState = Port["state"];
export type PortProtocol = Port["protocol"];

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export const PROJECT_STATUSES: ProjectStatus[] = ["planning", "active", "completed", "archived"];
export const TARGET_TYPES: TargetType[] = ["ipv4", "ipv6", "domain", "hostname", "cidr", "url"];
export const HOST_STATUSES: HostStatus[] = ["up", "down", "unknown"];
export const PORT_STATES: PortState[] = ["open", "closed", "filtered", "unknown"];
export const PORT_PROTOCOLS: PortProtocol[] = ["tcp", "udp"];
export const SEVERITIES: Severity[] = ["critical", "high", "medium", "low", "info"];
export const VULNERABILITY_STATUSES: VulnerabilityStatus[] = [
  "open",
  "confirmed",
  "accepted_risk",
  "remediated",
  "false_positive",
];
export const FINDING_STATUSES: FindingStatus[] = [
  "draft",
  "open",
  "confirmed",
  "accepted_risk",
  "remediated",
  "false_positive",
];

export type Dashboard = S["DashboardOut"];
export type SearchResult = S["SearchOut"];
export type SearchHit = S["SearchHit"];

export type JournalEntry = S["JournalOut"];
export type JournalAttachment = S["JournalAttachmentOut"];
export type JournalCategories = S["CategoriesOut"];
export type SavedCommand = S["CommandOut"];
export type Credential = S["CredentialOut"];

/** Built-in journal categories (also the pentest phases of the knowledge base). */
export const JOURNAL_CATEGORIES = [
  "reconnaissance",
  "enumeration",
  "scanning",
  "vulnerability_assessment",
  "exploitation",
  "privilege_escalation",
  "lateral_movement",
  "post_exploitation",
  "credential_discovery",
  "persistence",
  "remediation",
  "other",
] as const;
export type JournalCategory = (typeof JOURNAL_CATEGORIES)[number];

export const CREDENTIAL_KINDS = ["password", "hash", "key", "token", "other"] as const;
export type CredentialKind = (typeof CREDENTIAL_KINDS)[number];

export type CtfFlag = S["FlagOut"];
export type Walkthrough = S["WalkthroughOut"];
export type WalkthroughHost = S["HostRow"];

export const FLAG_KINDS = ["user", "root", "other"] as const;
export type FlagKind = (typeof FLAG_KINDS)[number];
export const CTF_DIFFICULTIES = ["easy", "medium", "hard", "insane"] as const;
export type CtfDifficulty = (typeof CTF_DIFFICULTIES)[number];
/** Suggestions only: the platform is free text. */
export const CTF_PLATFORMS = ["HackTheBox", "TryHackMe", "VulnHub", "Proving Grounds", "PortSwigger Academy", "picoCTF"] as const;
