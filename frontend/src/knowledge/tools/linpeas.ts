import { l } from "../types";
import type { ToolEntry } from "../types";

export const linpeas: ToolEntry = {
  id: "linpeas",
  name: "LinPEAS",
  aliases: ["linpeas.sh", "peass"],
  summary: l("Linux local privilege-escalation enumeration script.", "Script de enumeración local de escalada de privilegios en Linux."),
  description: l(
    "LinPEAS runs on a Linux host you already have a shell on and highlights likely privilege-escalation paths: SUID files, sudo rights, writable scripts, kernel version, credentials in files.",
    "LinPEAS se ejecuta en un host Linux donde ya tienes una shell y resalta posibles vías de escalada: archivos SUID, permisos sudo, scripts modificables, versión del kernel, credenciales en archivos.",
  ),
  purpose: l("Find the quickest way from a low-privileged user to root.", "Encontrar el camino más rápido de un usuario sin privilegios a root."),
  phases: ["privilege_escalation", "post_exploitation"],
  useCases: [
    l("First enumeration after getting a foothold on a Linux lab machine.", "Primera enumeración tras conseguir acceso a una máquina Linux de laboratorio."),
  ],
  commands: [
    {
      id: "run",
      title: l("Run and keep the output", "Ejecutar y conservar la salida"),
      syntax: "chmod +x linpeas.sh && ./linpeas.sh | tee linpeas.out",
      purpose: l("Runs all checks and saves the colourful output so you can read it later.", "Ejecuta todas las comprobaciones y guarda la salida con colores para leerla después."),
      params: [
        { flag: "chmod +x", text: l("Make the script executable.", "Hace el script ejecutable.") },
        { flag: "| tee linpeas.out", text: l("Show the output and also save it to a file.", "Muestra la salida y también la guarda en un archivo.") },
      ],
      expectedOutput: l("Long, sectioned output; red/yellow lines are the strongest leads.", "Salida larga dividida en secciones; las líneas rojas/amarillas son las pistas más fuertes."),
      interpretation: l(
        "Read it with `less -R linpeas.out` to keep the colours. Highlighted items are leads, not guarantees: confirm each one by hand.",
        "Léela con `less -R linpeas.out` para conservar los colores. Los elementos resaltados son pistas, no garantías: confirma cada uno a mano.",
      ),
      nextSteps: [l("Check sudo rights, SUID binaries, cron jobs and kernel version first.", "Revisa primero permisos sudo, binarios SUID, tareas cron y versión del kernel."), l("Journal what you tried, even failed attempts.", "Anota en el diario lo que probaste, incluso los intentos fallidos.")],
    },
  ],
  references: [{ label: "PEASS-ng on GitHub", url: "https://github.com/peass-ng/PEASS-ng" }],
  related: ["topic:linux-privesc"],
};
