import { l } from "../types";
import type { ToolEntry } from "../types";

export const nmap: ToolEntry = {
  id: "nmap",
  name: "Nmap",
  summary: l("Port scanner and service/OS fingerprinting.", "Escáner de puertos y huellas de servicios/SO."),
  description: l(
    "Nmap discovers hosts and open ports on a network, identifies the services and versions behind them and can run NSE scripts for deeper checks.",
    "Nmap descubre hosts y puertos abiertos en una red, identifica los servicios y versiones que hay detrás y puede ejecutar scripts NSE para comprobaciones más profundas.",
  ),
  purpose: l(
    "Map the attack surface: which hosts are alive, which ports are open and what is listening on them.",
    "Mapear la superficie de ataque: qué hosts están vivos, qué puertos están abiertos y qué escucha en ellos.",
  ),
  phases: ["reconnaissance", "scanning", "enumeration", "vulnerability_assessment"],
  useCases: [
    l("Find live hosts in a range before scanning them.", "Encontrar hosts vivos en un rango antes de escanearlos."),
    l("Identify service versions to look up known vulnerabilities.", "Identificar versiones de servicios para buscar vulnerabilidades conocidas."),
    l("Export XML and import it into VIGIL (Hosts → Import Nmap XML).", "Exportar XML e importarlo en VIGIL (Hosts → Importar XML de Nmap)."),
  ],
  commands: [
    {
      id: "discovery",
      title: l("Host discovery", "Descubrimiento de hosts"),
      syntax: "nmap -sn <TARGET>",
      purpose: l("Lists which hosts of a range answer, without scanning their ports.", "Lista qué hosts de un rango responden, sin escanear sus puertos."),
      params: [
        { flag: "-sn", text: l("Ping scan: host discovery only, no port scan.", "Ping scan: solo descubrimiento de hosts, sin escaneo de puertos.") },
        { flag: "<TARGET>", text: l("An IP, hostname or CIDR range such as 10.0.0.0/24.", "Una IP, nombre de host o rango CIDR como 10.0.0.0/24.") },
      ],
      expectedOutput: l("One “Nmap scan report for …” block per live host, with “Host is up”.", "Un bloque «Nmap scan report for …» por host vivo, con «Host is up»."),
      interpretation: l(
        "Hosts listed are alive. A host that blocks ping will be missing, so an empty result does not prove nobody is there.",
        "Los hosts listados están vivos. Un host que bloquea el ping no aparecerá, así que un resultado vacío no prueba que no haya nadie.",
      ),
      nextSteps: [
        l("Scan the live hosts' ports with a version scan.", "Escanea los puertos de los hosts vivos con un escaneo de versiones."),
        l("Add the hosts to the project.", "Añade los hosts al proyecto."),
      ],
    },
    {
      id: "version-scripts",
      title: l("Version detection and default scripts", "Detección de versiones y scripts por defecto"),
      syntax: "nmap -sC -sV <TARGET>",
      purpose: l("Scans the most common ports and identifies the service and version on each.", "Escanea los puertos más comunes e identifica servicio y versión en cada uno."),
      params: [
        { flag: "-sV", text: l("Probe open ports to determine service and version.", "Sondea los puertos abiertos para determinar servicio y versión.") },
        { flag: "-sC", text: l("Run the default NSE scripts (same as --script=default).", "Ejecuta los scripts NSE por defecto (igual que --script=default).") },
      ],
      expectedOutput: l("A table of PORT / STATE / SERVICE / VERSION plus script output under each service.", "Una tabla PORT / STATE / SERVICE / VERSION más la salida de los scripts bajo cada servicio."),
      interpretation: l(
        "open means something answered; filtered means a firewall dropped the probe. Versions can be wrong or hidden, so confirm manually.",
        "open significa que algo respondió; filtered significa que un cortafuegos descartó la sonda. Las versiones pueden ser erróneas u ocultas: confírmalas a mano.",
      ),
      nextSteps: [
        l("Look up the versions for known CVEs.", "Busca las versiones en busca de CVE conocidos."),
        l("Enumerate each service with its dedicated tool.", "Enumera cada servicio con su herramienta específica."),
      ],
    },
    {
      id: "full-tcp-xml",
      title: l("All TCP ports, saved as XML", "Todos los puertos TCP, guardado como XML"),
      syntax: "nmap -p- -sV -oX scan.xml <TARGET>",
      purpose: l("Checks all 65535 TCP ports and writes a result file VIGIL can import.", "Comprueba los 65535 puertos TCP y escribe un archivo de resultados que VIGIL puede importar."),
      params: [
        { flag: "-p-", text: l("Scan every TCP port (1–65535), not only the common ones.", "Escanea todos los puertos TCP (1–65535), no solo los comunes.") },
        { flag: "-sV", text: l("Identify service versions.", "Identifica las versiones de servicios.") },
        { flag: "-oX scan.xml", text: l("Write the results as XML to scan.xml.", "Escribe los resultados como XML en scan.xml.") },
      ],
      expectedOutput: l("The usual port table, plus a scan.xml file next to where you ran it.", "La tabla de puertos habitual y un archivo scan.xml junto a donde lo ejecutaste."),
      interpretation: l(
        "It takes much longer than a default scan. Services on unusual ports often turn out to be the interesting ones.",
        "Tarda mucho más que un escaneo por defecto. Los servicios en puertos inusuales suelen ser los interesantes.",
      ),
      nextSteps: [
        l("Import scan.xml in VIGIL (Hosts → Import Nmap XML).", "Importa scan.xml en VIGIL (Hosts → Importar XML de Nmap)."),
        l("Journal what you ran and what you found.", "Anota en el diario lo que ejecutaste y lo que encontraste."),
      ],
    },
    {
      id: "udp-top",
      title: l("Most common UDP ports", "Puertos UDP más comunes"),
      syntax: "sudo nmap -sU --top-ports 20 <TARGET>",
      purpose: l("Checks the 20 most common UDP ports, which a TCP scan never touches.", "Comprueba los 20 puertos UDP más comunes, que un escaneo TCP nunca toca."),
      params: [
        { flag: "-sU", text: l("UDP scan (needs root).", "Escaneo UDP (requiere root).") },
        { flag: "--top-ports 20", text: l("Only the 20 most frequently used ports.", "Solo los 20 puertos más usados.") },
      ],
      expectedOutput: l("Ports marked open, open|filtered or closed.", "Puertos marcados open, open|filtered o closed."),
      interpretation: l(
        "open|filtered means no answer, which for UDP is ambiguous. UDP scans are slow; keep the port list short.",
        "open|filtered significa que no hubo respuesta, lo cual en UDP es ambiguo. Los escaneos UDP son lentos; mantén corta la lista de puertos.",
      ),
      nextSteps: [
        l("Check SNMP (161) and DNS (53) more closely if they appear.", "Revisa con más detalle SNMP (161) y DNS (53) si aparecen."),
      ],
    },
    {
      id: "smb-scripts",
      title: l("SMB NSE scripts", "Scripts NSE de SMB"),
      syntax: 'nmap -p 445 --script "smb-os-discovery,smb-enum-shares" <TARGET>',
      purpose: l("Gets the OS details and the shares an SMB server exposes.", "Obtiene los detalles del SO y los recursos compartidos que expone un servidor SMB."),
      params: [
        { flag: "-p 445", text: l("Only the SMB port.", "Solo el puerto de SMB.") },
        { flag: "--script", text: l("Comma-separated NSE scripts to run.", "Scripts NSE a ejecutar, separados por comas.") },
      ],
      expectedOutput: l("OS, computer name and domain, then a list of shares with access info.", "SO, nombre del equipo y dominio, y una lista de recursos compartidos con información de acceso."),
      interpretation: l(
        "Shares reachable without credentials are worth listing and reading with smbclient.",
        "Los recursos accesibles sin credenciales merecen ser listados y leídos con smbclient.",
      ),
      nextSteps: [
        l("Browse the shares with smbclient.", "Explora los recursos con smbclient."),
        l("Run enum4linux-ng for users and policies.", "Ejecuta enum4linux-ng para usuarios y políticas."),
      ],
    },
  ],
  references: [
    { label: "Nmap reference guide", url: "https://nmap.org/book/man.html" },
    { label: "NSE script documentation", url: "https://nmap.org/nsedoc/" },
  ],
  related: ["netcat", "smbclient", "nikto", "topic:vulnerability-validation"],
};
