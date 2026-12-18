import type { ToolEntry } from "../types";
import { enum4linuxNg } from "./enum4linux-ng";
import { gobuster } from "./gobuster";
import { hashcat } from "./hashcat";
import { hydra } from "./hydra";
import { john } from "./john";
import { linpeas } from "./linpeas";
import { netcat } from "./netcat";
import { nikto } from "./nikto";
import { nmap } from "./nmap";
import { smbclient } from "./smbclient";

/** Add a tool by creating its file and listing it here. */
export const TOOLS: ToolEntry[] = [
  nmap,
  netcat,
  gobuster,
  nikto,
  smbclient,
  enum4linuxNg,
  hydra,
  john,
  hashcat,
  linpeas,
];
