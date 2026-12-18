import { l } from "../types";
import type { ToolEntry } from "../types";

export const enum4linuxNg: ToolEntry = {
  id: "enum4linux-ng",
  name: "enum4linux-ng",
  aliases: ["enum4linux"],
  summary: l("Automated enumeration of SMB and related Windows services.", "Enumeración automatizada de SMB y servicios Windows relacionados."),
  description: l(
    "enum4linux-ng gathers users, groups, shares, password policy and OS information from SMB/RPC in one run.",
    "enum4linux-ng reúne usuarios, grupos, recursos compartidos, política de contraseñas e información del SO desde SMB/RPC en una sola ejecución.",
  ),
  purpose: l(
    "Quickly learn what a Windows or Samba host reveals about itself.",
    "Saber rápidamente qué revela de sí mismo un host Windows o Samba.",
  ),
  phases: ["enumeration"],
  useCases: [
    l("Get user and group lists for password-attack preparation.", "Obtener listas de usuarios y grupos para preparar ataques de contraseñas."),
    l("Read the password policy before any login attempt.", "Leer la política de contraseñas antes de cualquier intento de acceso."),
  ],
  commands: [
    {
      id: "all",
      title: l("Full simple enumeration", "Enumeración simple completa"),
      syntax: "enum4linux-ng -A <TARGET>",
      purpose: l("Runs all the basic enumeration checks against the host.", "Ejecuta todas las comprobaciones básicas de enumeración contra el host."),
      params: [{ flag: "-A", text: l("All simple enumeration checks (users, groups, shares, policy, OS information…).", "Todas las comprobaciones simples de enumeración (usuarios, grupos, recursos, política, información del SO…).") }],
      expectedOutput: l("Sections for listeners, OS info, users, groups, shares and the password policy.", "Secciones de listeners, información del SO, usuarios, grupos, recursos y política de contraseñas."),
      interpretation: l(
        "A section that says access is denied does not mean the data does not exist, only that a null session cannot read it. Check the lockout threshold in the policy before guessing passwords.",
        "Una sección que indica acceso denegado no significa que los datos no existan, solo que una sesión nula no puede leerlos. Revisa el umbral de bloqueo de la política antes de adivinar contraseñas.",
      ),
      nextSteps: [l("Use the user list with Hydra only if the policy allows it and you are authorised.", "Usa la lista de usuarios con Hydra solo si la política lo permite y estás autorizado."), l("Browse the shares with smbclient.", "Explora los recursos con smbclient.")],
    },
    {
      id: "authenticated",
      title: l("Authenticated enumeration", "Enumeración autenticada"),
      syntax: "enum4linux-ng -A -u <USER> -p <PASSWORD> <TARGET>",
      purpose: l("Repeats the enumeration with credentials, which usually reveals much more.", "Repite la enumeración con credenciales, lo que suele revelar mucho más."),
      params: [
        { flag: "-u", text: l("User name.", "Nombre de usuario.") },
        { flag: "-p", text: l("Password.", "Contraseña.") },
      ],
      expectedOutput: l("The same sections with more users, groups and share details.", "Las mismas secciones con más usuarios, grupos y detalles de recursos."),
      interpretation: l("Compare with the anonymous run to see what the credentials unlock.", "Compáralo con la ejecución anónima para ver qué desbloquean las credenciales."),
      nextSteps: [l("Record which credential worked and on which service.", "Anota qué credencial funcionó y en qué servicio.")],
    },
  ],
  references: [{ label: "enum4linux-ng on GitHub", url: "https://github.com/cddmp/enum4linux-ng" }],
  related: ["smbclient", "nmap", "topic:smb-enumeration"],
};
