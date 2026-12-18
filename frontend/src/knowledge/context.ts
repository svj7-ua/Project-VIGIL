/** What the user is looking at; the resolver turns it into optional suggestions. */
export interface ContextInfo {
  service?: string | null;
  port?: number | null;
  product?: string | null;
  os?: string | null;
  /** Journal category or pentest phase. */
  category?: string | null;
  /** The user is dealing with a password hash. */
  hash?: boolean;
  /** The user is looking at a vulnerability. */
  vulnerability?: boolean;
  /** Free-text tool name already chosen (journal form). */
  tool?: string | null;
}

export interface Suggestions {
  tools: string[];
  topics: string[];
}

const WEB_SERVICES = /^(ssl\/)?(https?|http-proxy|http-alt|https-alt|www)$/i;
const SMB_SERVICES = /^(microsoft-ds|netbios-ssn|smb|samba|cifs)$/i;
const LOGIN_SERVICES = /^(ssh|ftp|telnet|rdp|ms-wbt-server|mysql|postgresql|ms-sql-s|vnc|smtp|imap|pop3)$/i;
const WEB_PORTS = new Set([80, 443, 8000, 8008, 8080, 8443]);
const SMB_PORTS = new Set([139, 445]);
const LOGIN_PORTS = new Set([21, 22, 23, 25, 110, 143, 1433, 3306, 3389, 5432, 5900]);
const LINUX = /linux|ubuntu|debian|centos|fedora|red ?hat|kali|unix|alpine/i;

/** Pure rules, no network: an ordered, de-duplicated list of tool ids and topic ids. */
export function suggest(ctx: ContextInfo): Suggestions {
  const tools: string[] = [];
  const topics: string[] = [];
  const addTool = (...ids: string[]) => ids.forEach((id) => tools.includes(id) || tools.push(id));
  const addTopic = (...ids: string[]) => ids.forEach((id) => topics.includes(id) || topics.push(id));

  const service = (ctx.service ?? "").trim();
  const port = ctx.port ?? null;
  const hasService = !!service || port !== null;

  if (WEB_SERVICES.test(service) || (port !== null && WEB_PORTS.has(port))) {
    addTool("gobuster", "nikto", "nmap");
    addTopic("web-enumeration");
  }
  if (SMB_SERVICES.test(service) || (port !== null && SMB_PORTS.has(port))) {
    addTool("smbclient", "enum4linux-ng", "nmap");
    addTopic("smb-enumeration");
  }
  if (LOGIN_SERVICES.test(service) || (port !== null && LOGIN_PORTS.has(port))) {
    addTool("hydra", "netcat", "nmap");
  }
  if (hasService) addTool("nmap", "netcat");

  if (ctx.os && LINUX.test(ctx.os)) {
    addTool("linpeas");
    addTopic("linux-privesc");
  }
  if (ctx.hash) {
    addTool("john", "hashcat");
    addTopic("password-hashes");
  }
  if (ctx.vulnerability) {
    addTopic("vulnerability-validation");
    addTool("nmap");
  }

  switch (ctx.category) {
    case "reconnaissance":
    case "scanning":
    case "enumeration":
      addTool("nmap");
      break;
    case "vulnerability_assessment":
    case "exploitation":
      addTopic("vulnerability-validation");
      addTool("nmap");
      break;
    case "privilege_escalation":
      addTool("linpeas");
      addTopic("linux-privesc");
      break;
    case "credential_discovery":
      addTool("john", "hashcat", "hydra");
      addTopic("password-hashes");
      break;
    case "remediation":
      addTopic("vulnerability-validation");
      break;
  }
  return { tools, topics };
}
