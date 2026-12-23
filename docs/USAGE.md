# Usage / Uso

VIGIL **records** what you find during an *authorised* assessment. It never scans, exploits or runs
commands. / VIGIL **registra** lo que encuentras durante una auditoría *autorizada*. Nunca escanea,
explota ni ejecuta comandos.

In personal mode there is nothing to sign into: open the app and work. / En modo personal no hay
inicio de sesión: abre la app y trabaja.

Switch language (Español de España / English) from the top bar. / Cambia el idioma en la barra superior.

## Typical workflow / Flujo habitual

1. **Projects / Proyectos** — create one per engagement and make it the *active project*; everything
   else is scoped to it. Roles: owner, editor, viewer.
2. **Targets and hosts / Objetivos y hosts** — *Authorised scope* holds IPs, domains, CIDR ranges and
   URLs, marked in or out of scope. Hosts are the machines you discover; open a host to add its ports.
   **Importing an Nmap scan / Importar un escaneo de Nmap**: run Nmap yourself with XML output
   and use **Import Nmap** on the Hosts tab. The dialog lists the commands from the course notes (lab, real environment in two passes, UDP, list of IPs, network discovery), adapted to save XML (`-oX`/`-oA`), with every flag explained and a copy button; VIGIL never runs them. The XML may hold
   one or many IPs. Step 1 *Analyse* shows, per host, what is new or changed and warns about IPs outside
   your authorised scope (nothing is saved); step 2 imports the hosts you tick, all or nothing. Existing
   hosts and ports are updated without touching what you wrote by hand (names, tags, notes, references,
   flags), and every imported port adds an *Imported* entry to its history, so re-importing is safe.
   VIGIL never runs Nmap: it only reads the file. Not imported: NSE script output, traceroute, MAC;
   `sctp` ports are skipped. Only XML (`-oX`), not `-oN`/`-oG`.
3. **Ports and services / Puertos y servicios** — added from the host detail. Every save adds an
   observation: the history is never overwritten.
4. **Vulnerabilities / Vulnerabilidades** — tied to a host (and optionally a port), with CVE/CWE/CVSS.
   The severity is *yours*: CVSS only suggests one. "Active" excludes remediated and false positives.
5. **Findings / Hallazgos** — the item you would put in a report: affected assets, linked
   vulnerabilities (searchable selector), impact, reproduction steps, remediation.
6. **Evidence / Evidencias** — text snippets or files (png, jpg, gif, webp, pdf, zip, pcap, txt, log,
   md, csv, json; 25 MB by default). Images are previewed; everything else downloads.
7. **Notes / Notas** — Markdown on hosts, ports, services, vulnerabilities and findings. HTML is shown
   as text, never executed.
8. **Dashboard / Panel** — counts and charts; every bar opens the filtered list.
9. **Search / Búsqueda** — the box in the top bar (press `/`) searches the whole active project.
10. **Export** — in the dashboard: full project as JSON, or CSV for hosts, ports, vulnerabilities and
    findings (Excel-safe; spreadsheet formulas are neutralised). Attachments are not exported, only
    their metadata.
11. **Activity log / Registro de actividad** — who changed what, read-only.

## Archive, appearance, CVEs and PDF report / Archivo, apariencia, CVE e informe PDF

* **Archived projects are read-only / Los proyectos archivados son de solo lectura.** Archiving keeps
  everything and remembers the status the project had; *Unarchive* (Projects page or the banner shown
  over an archived project) puts it back there. While archived you can browse, search and export it, but
  not change it (the server refuses every write with `project.archived`). The owner can still delete it.
* **Appearance / Apariencia** (Settings): day, night or *system* mode, five accent themes (VIGIL, ocean,
  violet, amber, rose) and three text sizes. Saved in this browser and applied at once.
* **CVEs of a service / CVE de un servicio**: in a port's form, *Known CVEs* takes one or more ids (e.g.
  `CVE-2011-2523` for vsftpd 2.3.4). They appear as badges linking to NVD, are searchable and go to the
  ports CSV/JSON export. Nmap imports never remove them. For a full vulnerability (severity, CVSS,
  remediation) use the Vulnerabilities tab as before.
* **PDF report / Informe PDF** (Dashboard -> Export): *Generate PDF report* downloads a document with
  summary, scope, findings (with assets, related CVEs, evidence and remediation), vulnerabilities and the
  host/service inventory, in the current language. Meant for finished projects; any other project gets a
  *draft* marker. Images and files are listed by name, not embedded.

## Journal, commands, credentials and tool help / Diario, comandos, credenciales y ayuda

* **Journal / Diario**: a timeline of what you did (title, when, target host and port, category, tool,
  command, output, findings, attachments, tags). Filter by text, category, host, tool, tag and dates;
  click a host, port, tag or tool chip on an entry to filter. The same history appears on the host,
  port, vulnerability and finding pages. Categories are the built-in ones plus any custom text.
* **Commands / Comandos**: your library of commands with `<PLACEHOLDERS>`. Fill the parameters and copy.
  VIGIL never runs them. A port page shows the saved commands that fit its service, already filled with
  the host address and port.
* **Credentials / Credenciales**: usernames, passwords, hashes, keys found in a lab. Stored as plain text
  (see Security); masked until *Show*; excluded from exports and the report.
* The JSON export and the PDF report (section 7) include the journal and the saved commands; the JSON
  export also includes CTF flags.
* **Tools / Herramientas** and the **?** buttons: a bundled knowledge base (nmap, netcat, gobuster, nikto,
  smbclient, enum4linux-ng, hydra, john, hashcat, linpeas) with purpose, syntax, parameters, expected
  output, interpretation, next steps and references. It stays closed until you press a **?** button;
  from there *Save to my library* copies a command into your library. Works offline.

## CTF mode, flags and walkthrough / Modo CTF, flags y walkthrough

See also the illustrated guide: [docs/guide/VIGIL-User-Guide.pdf](guide/VIGIL-User-Guide.pdf).

* **CTF mode / Modo CTF** (Projects -> Edit): tick *This project is a CTF or lab machine* and fill platform,
  difficulty, OS, machine author, synopsis and skills (one per line). Enables *Record flag* on journal
  entries and fills the walkthrough header.
* **Screenshots / Capturas**: in a journal entry paste an image with **Ctrl+V** anywhere in the form, drop
  files on the *Attachments* box, or use *Add files*. Uploaded on *Save*; images show on the entry card.
* **Flags**: kind (user/root/other), value, where it was and how you got it, linked to the journal entry
  that led to it. Values are hidden until *Show*; never written to the activity log.
* **Walkthrough**: the journal laid out like a published write-up: header, synopsis, skills, ports
  overview, then Enumeration / Foothold / Lateral movement / Privilege escalation / Post-exploitation /
  Notes (chosen by each entry's category), flags and, optionally, credentials. Untick *Include in the
  walkthrough report* on an entry to leave it out. *Print / Save as PDF* -> choose "Save as PDF" (if the
  terminal blocks come out white, tick "Background graphics"). While *Show flag values* is off, a flag
  value you typed into a command, output or note is replaced by "[flag redacted]".
* Flags are included in the JSON export. Opening the walkthrough is not written to the audit log
  (it is a page view, like the journal); the PDF report download still is.

## Tips / Consejos

* Everything you type is data, never a command. Paste scanner output as text evidence if you want it
  kept.
* Deleting a host deletes its ports, vulnerabilities' links, notes and attachments: you are asked first.
* Back up before big changes: `vigil backup` ([OPERATIONS.md](OPERATIONS.md)).
