import { l } from "../types";
import type { ToolEntry } from "../types";

export const gobuster: ToolEntry = {
  id: "gobuster",
  name: "Gobuster",
  summary: l("Brute-forces web directories, virtual hosts and DNS names.", "Fuerza bruta de directorios web, hosts virtuales y nombres DNS."),
  description: l(
    "Gobuster tries every word of a list as a path, subdomain or virtual host and reports the ones that exist.",
    "Gobuster prueba cada palabra de una lista como ruta, subdominio o host virtual e informa de las que existen.",
  ),
  purpose: l(
    "Find content a web server does not link to: admin panels, backups, hidden applications.",
    "Encontrar contenido que un servidor web no enlaza: paneles de administración, copias de seguridad, aplicaciones ocultas.",
  ),
  phases: ["enumeration", "reconnaissance"],
  useCases: [
    l("Discover hidden directories and files on an HTTP service.", "Descubrir directorios y archivos ocultos en un servicio HTTP."),
    l("Find virtual hosts that share one IP.", "Encontrar hosts virtuales que comparten una IP."),
    l("Enumerate subdomains of a domain you are allowed to test.", "Enumerar subdominios de un dominio que tengas permiso para probar."),
  ],
  commands: [
    {
      id: "dir",
      title: l("Directory brute force", "Fuerza bruta de directorios"),
      syntax: "gobuster dir -u http://<TARGET>:<PORT> -w <WORDLIST> -x php,txt,html -t 20",
      purpose: l("Requests each word of the list as a path and shows the ones that exist.", "Solicita cada palabra de la lista como ruta y muestra las que existen."),
      params: [
        { flag: "dir", text: l("Directory/file mode.", "Modo directorios/archivos.") },
        { flag: "-u", text: l("Base URL of the target.", "URL base del objetivo.") },
        { flag: "-w", text: l("Wordlist to try (for example one from SecLists).", "Lista de palabras a probar (por ejemplo una de SecLists).") },
        { flag: "-x php,txt,html", text: l("Also try these file extensions.", "Prueba también estas extensiones de archivo.") },
        { flag: "-t 20", text: l("Number of concurrent threads; lower it on fragile servers.", "Número de hilos simultáneos; redúcelo en servidores frágiles.") },
      ],
      expectedOutput: l("Lines like “/admin (Status: 301) [Size: 312]”.", "Líneas como «/admin (Status: 301) [Size: 312]»."),
      interpretation: l(
        "200 means it exists, 301/302 is a redirect (often a real directory), 403 exists but is forbidden, 401 asks for authentication. Wildcard responses can create false positives.",
        "200 significa que existe, 301/302 es una redirección (a menudo un directorio real), 403 existe pero está prohibido, 401 pide autenticación. Las respuestas comodín pueden dar falsos positivos.",
      ),
      nextSteps: [
        l("Open the interesting paths in a browser or Burp.", "Abre las rutas interesantes en un navegador o Burp."),
        l("Journal the findings and attach a screenshot.", "Anota los hallazgos en el diario y adjunta una captura."),
      ],
    },
    {
      id: "vhost",
      title: l("Virtual host discovery", "Descubrimiento de hosts virtuales"),
      syntax: "gobuster vhost -u http://<DOMAIN> -w <WORDLIST> --append-domain",
      purpose: l("Finds other sites served from the same IP by varying the Host header.", "Encuentra otros sitios servidos desde la misma IP variando la cabecera Host."),
      params: [
        { flag: "vhost", text: l("Virtual host mode.", "Modo hosts virtuales.") },
        { flag: "--append-domain", text: l("Append the base domain to each word (needed in recent versions).", "Añade el dominio base a cada palabra (necesario en versiones recientes).") },
      ],
      expectedOutput: l("Entries such as “dev.example.test Status: 200”.", "Entradas como «dev.example.test Status: 200»."),
      interpretation: l(
        "Compare sizes: a server that answers everything the same produces many false hits.",
        "Compara los tamaños: un servidor que responde igual a todo produce muchos falsos positivos.",
      ),
      nextSteps: [l("Add the names to your hosts file and browse them.", "Añade los nombres a tu archivo hosts y navega por ellos.")],
    },
    {
      id: "dns",
      title: l("Subdomain enumeration", "Enumeración de subdominios"),
      syntax: "gobuster dns -d <DOMAIN> -w <WORDLIST>",
      purpose: l("Resolves each word as a subdomain of the domain.", "Resuelve cada palabra como subdominio del dominio."),
      params: [
        { flag: "dns", text: l("DNS subdomain mode.", "Modo subdominios DNS.") },
        { flag: "-d", text: l("The domain to enumerate.", "El dominio a enumerar.") },
      ],
      expectedOutput: l("“Found: sub.domain” lines.", "Líneas «Found: sub.dominio»."),
      interpretation: l("Only works for names that resolve publicly or on the DNS server you use.", "Solo funciona con nombres que resuelven públicamente o en el servidor DNS que uses."),
      nextSteps: [l("Scan the new hosts with Nmap.", "Escanea los nuevos hosts con Nmap.")],
    },
  ],
  references: [{ label: "Gobuster on GitHub", url: "https://github.com/OJ/gobuster" }],
  related: ["nikto", "nmap", "topic:web-enumeration"],
};
