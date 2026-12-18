import { l } from "./types";
import type { TopicEntry } from "./types";

/** Methodology notes. Short and practical; links point to official or well-known references. */
export const TOPICS: TopicEntry[] = [
  {
    id: "smb-enumeration",
    title: l("SMB enumeration", "Enumeración de SMB"),
    summary: l("What to check on ports 139/445.", "Qué comprobar en los puertos 139/445."),
    phases: ["enumeration"],
    sections: [
      {
        heading: l("Order of work", "Orden de trabajo"),
        items: [
          l("Identify the OS and SMB version (Nmap smb-os-discovery).", "Identifica el SO y la versión de SMB (smb-os-discovery de Nmap)."),
          l("Try a null session: can you list shares and users without credentials?", "Prueba una sesión nula: ¿puedes listar recursos y usuarios sin credenciales?"),
          l("Read the password policy before trying any password.", "Lee la política de contraseñas antes de probar ninguna contraseña."),
          l("Browse readable shares and look for configuration files and credentials.", "Explora los recursos legibles y busca archivos de configuración y credenciales."),
        ],
      },
      {
        heading: l("Things to record", "Qué registrar"),
        items: [
          l("Shares and the access you had (read/write).", "Recursos y el acceso que tuviste (lectura/escritura)."),
          l("Users found, domain or workgroup name, and the lockout threshold.", "Usuarios encontrados, nombre de dominio o grupo de trabajo y umbral de bloqueo."),
        ],
      },
    ],
    references: [{ label: "smbclient manual", url: "https://www.samba.org/samba/docs/current/man-html/smbclient.1.html" }],
    related: ["smbclient", "enum4linux-ng", "nmap"],
  },
  {
    id: "web-enumeration",
    title: l("Web enumeration", "Enumeración web"),
    summary: l("A routine for HTTP/HTTPS services.", "Una rutina para servicios HTTP/HTTPS."),
    phases: ["enumeration", "vulnerability_assessment"],
    sections: [
      {
        heading: l("Order of work", "Orden de trabajo"),
        items: [
          l("Browse the site by hand and read the page source, robots.txt and sitemap.", "Navega por el sitio a mano y lee el código fuente, robots.txt y sitemap."),
          l("Identify the technology (server, framework, versions) from headers and errors.", "Identifica la tecnología (servidor, framework, versiones) por cabeceras y errores."),
          l("Brute-force directories and virtual hosts with a sensible wordlist.", "Aplica fuerza bruta a directorios y hosts virtuales con un diccionario razonable."),
          l("Run a known-issue scanner and verify each lead manually.", "Ejecuta un escáner de problemas conocidos y verifica cada pista a mano."),
        ],
      },
    ],
    references: [{ label: "OWASP Web Security Testing Guide", url: "https://owasp.org/www-project-web-security-testing-guide/" }],
    related: ["gobuster", "nikto", "nmap", "netcat"],
  },
  {
    id: "password-hashes",
    title: l("Working with password hashes", "Trabajar con hashes de contraseñas"),
    summary: l("Identify, store and crack hashes responsibly.", "Identificar, guardar y crackear hashes con responsabilidad."),
    phases: ["credential_discovery"],
    sections: [
      {
        heading: l("Steps", "Pasos"),
        items: [
          l("Identify the hash type from its length and prefix ($1$, $6$, $2y$, 32 hex characters…).", "Identifica el tipo de hash por su longitud y prefijo ($1$, $6$, $2y$, 32 caracteres hex…)."),
          l("Confirm the type against the Hashcat example hashes page before cracking.", "Confirma el tipo con la página de hashes de ejemplo de Hashcat antes de crackear."),
          l("Crack offline with a wordlist first, then rules.", "Crackea sin conexión primero con un diccionario y luego con reglas."),
          l("Record the credential in VIGIL with its hash type and where you found it.", "Registra la credencial en VIGIL con su tipo de hash y dónde la encontraste."),
        ],
      },
    ],
    references: [{ label: "Hashcat example hashes", url: "https://hashcat.net/wiki/doku.php?id=example_hashes" }],
    related: ["john", "hashcat", "hydra"],
  },
  {
    id: "linux-privesc",
    title: l("Linux privilege escalation", "Escalada de privilegios en Linux"),
    summary: l("Manual checks before and after running scripts.", "Comprobaciones manuales antes y después de ejecutar scripts."),
    phases: ["privilege_escalation"],
    sections: [
      {
        heading: l("Quick manual checks", "Comprobaciones manuales rápidas"),
        items: [
          l("`id` and `sudo -l`: which groups am I in and what can I run as root?", "`id` y `sudo -l`: ¿en qué grupos estoy y qué puedo ejecutar como root?"),
          l("`uname -a` and `cat /etc/os-release`: is the kernel or distribution old?", "`uname -a` y `cat /etc/os-release`: ¿es antiguo el kernel o la distribución?"),
          l("`find / -perm -4000 -type f 2>/dev/null`: SUID binaries.", "`find / -perm -4000 -type f 2>/dev/null`: binarios SUID."),
          l("Cron jobs and scripts that run as root and that you can write to.", "Tareas cron y scripts que se ejecutan como root y en los que puedes escribir."),
          l("Credentials in configuration files, history files and environment variables.", "Credenciales en archivos de configuración, historiales y variables de entorno."),
        ],
      },
    ],
    references: [{ label: "GTFOBins", url: "https://gtfobins.github.io/" }],
    related: ["linpeas"],
  },
  {
    id: "vulnerability-validation",
    title: l("Validating a vulnerability", "Validar una vulnerabilidad"),
    summary: l("Confirm it, document it and propose a fix.", "Confírmala, documéntala y propón una solución."),
    phases: ["vulnerability_assessment", "exploitation", "remediation"],
    sections: [
      {
        heading: l("Characteristics to record", "Características a registrar"),
        items: [
          l("Affected host, port and service, and the exact version.", "Host, puerto y servicio afectados, y la versión exacta."),
          l("CVE/CWE identifiers and the CVSS score and vector, when they exist.", "Identificadores CVE/CWE y puntuación y vector CVSS, cuando existan."),
          l("Preconditions: authentication, network position, user interaction.", "Condiciones previas: autenticación, posición de red, interacción del usuario."),
        ],
      },
      {
        heading: l("Validation", "Validación"),
        items: [
          l("Use the least intrusive check that proves the issue; avoid destructive proofs of concept.", "Usa la comprobación menos intrusiva que demuestre el problema; evita pruebas de concepto destructivas."),
          l("Compare the observed behaviour with the advisory before calling it confirmed.", "Compara el comportamiento observado con el aviso antes de darlo por confirmado."),
          l("Attach evidence (output, screenshot) and journal each attempt, including failures.", "Adjunta evidencias (salida, captura) y anota cada intento en el diario, incluidos los fallos."),
        ],
      },
      {
        heading: l("Remediation", "Remediación"),
        items: [
          l("Prefer the vendor patch or configuration change from the advisory.", "Prefiere el parche o cambio de configuración del fabricante indicado en el aviso."),
          l("Describe a workaround if no patch exists, and how to verify the fix.", "Describe una mitigación si no hay parche y cómo verificar la solución."),
        ],
      },
    ],
    references: [
      { label: "NVD", url: "https://nvd.nist.gov/" },
      { label: "CVSS specification", url: "https://www.first.org/cvss/" },
    ],
    related: ["nmap"],
  },
];
