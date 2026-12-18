import { l } from "../types";
import type { ToolEntry } from "../types";

export const nikto: ToolEntry = {
  id: "nikto",
  name: "Nikto",
  summary: l("Web server scanner for known issues and misconfigurations.", "Escáner de servidores web para problemas conocidos y malas configuraciones."),
  description: l(
    "Nikto checks a web server against a large list of dangerous files, outdated versions and common misconfigurations.",
    "Nikto comprueba un servidor web contra una gran lista de archivos peligrosos, versiones obsoletas y malas configuraciones habituales.",
  ),
  purpose: l(
    "Get a quick first picture of a web server's weak points.",
    "Obtener una primera imagen rápida de los puntos débiles de un servidor web.",
  ),
  phases: ["vulnerability_assessment", "enumeration"],
  useCases: [
    l("Spot default files, outdated server software and missing security headers.", "Detectar archivos por defecto, software de servidor obsoleto y cabeceras de seguridad ausentes."),
    l("Complement directory brute forcing with known-issue checks.", "Complementar la fuerza bruta de directorios con comprobaciones de problemas conocidos."),
  ],
  commands: [
    {
      id: "basic",
      title: l("Basic scan", "Escaneo básico"),
      syntax: "nikto -h http://<TARGET>:<PORT> -o nikto.txt -Format txt",
      purpose: l("Scans the web server and saves the report to a file.", "Escanea el servidor web y guarda el informe en un archivo."),
      params: [
        { flag: "-h", text: l("Target host or URL.", "Host o URL objetivo.") },
        { flag: "-o nikto.txt", text: l("Output file.", "Archivo de salida.") },
        { flag: "-Format txt", text: l("Report format (txt, csv, htm, xml…).", "Formato del informe (txt, csv, htm, xml…).") },
      ],
      expectedOutput: l("Lines starting with “+” such as “+ Server: Apache/2.4.x” followed by findings.", "Líneas que empiezan por «+», como «+ Server: Apache/2.4.x», seguidas de hallazgos."),
      interpretation: l(
        "Nikto is noisy and reports many informational items. Treat each line as a lead to verify, not as a confirmed vulnerability.",
        "Nikto es ruidoso e informa de muchos elementos informativos. Trata cada línea como una pista que verificar, no como una vulnerabilidad confirmada.",
      ),
      nextSteps: [
        l("Verify promising items manually or with Burp.", "Verifica a mano o con Burp los elementos prometedores."),
        l("Record confirmed ones as vulnerabilities.", "Registra los confirmados como vulnerabilidades."),
      ],
    },
    {
      id: "tuning",
      title: l("Lower-impact checks only", "Solo comprobaciones de menor impacto"),
      syntax: "nikto -h https://<TARGET> -Tuning 123b",
      purpose: l("Limits the scan to interesting files, misconfigurations, information disclosure and software identification.", "Limita el escaneo a archivos interesantes, malas configuraciones, divulgación de información e identificación de software."),
      params: [
        { flag: "-Tuning 123b", text: l("Select test groups: 1 interesting files, 2 misconfiguration, 3 information disclosure, b software identification.", "Selecciona grupos de pruebas: 1 archivos interesantes, 2 mala configuración, 3 divulgación de información, b identificación de software.") },
      ],
      expectedOutput: l("A shorter list of findings.", "Una lista más corta de hallazgos."),
      interpretation: l("Useful when the target is fragile or you want less noise.", "Útil cuando el objetivo es frágil o quieres menos ruido."),
      nextSteps: [l("Run the wider scan only if you are authorised to.", "Ejecuta el escaneo más amplio solo si estás autorizado.")],
    },
  ],
  references: [
    { label: "Nikto on GitHub", url: "https://github.com/sullo/nikto" },
    { label: "Nikto2 documentation", url: "https://cirt.net/Nikto2" },
  ],
  related: ["gobuster", "nmap", "topic:web-enumeration"],
};
