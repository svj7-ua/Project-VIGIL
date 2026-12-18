import { l } from "../types";
import type { ToolEntry } from "../types";

export const smbclient: ToolEntry = {
  id: "smbclient",
  name: "smbclient",
  summary: l("FTP-like client for SMB/CIFS file shares.", "Cliente tipo FTP para recursos compartidos SMB/CIFS."),
  description: l(
    "smbclient lists and browses the shares of a Windows or Samba server and transfers files, with or without credentials.",
    "smbclient lista y explora los recursos compartidos de un servidor Windows o Samba y transfiere archivos, con o sin credenciales.",
  ),
  purpose: l(
    "See what an SMB server shares and read the files you are allowed to access.",
    "Ver qué comparte un servidor SMB y leer los archivos a los que tengas acceso.",
  ),
  phases: ["enumeration", "credential_discovery", "lateral_movement"],
  useCases: [
    l("List shares with an anonymous (null) session.", "Listar recursos con una sesión anónima (nula)."),
    l("Download files from a readable share.", "Descargar archivos de un recurso legible."),
    l("Test whether discovered credentials give access.", "Probar si las credenciales descubiertas dan acceso."),
  ],
  commands: [
    {
      id: "list",
      title: l("List shares anonymously", "Listar recursos de forma anónima"),
      syntax: "smbclient -N -L //<TARGET>",
      purpose: l("Asks the server which shares it exposes, without a password.", "Pregunta al servidor qué recursos expone, sin contraseña."),
      params: [
        { flag: "-L", text: l("List the shares of the host.", "Lista los recursos del host.") },
        { flag: "-N", text: l("Do not ask for a password (null session).", "No pedir contraseña (sesión nula).") },
      ],
      expectedOutput: l("A table of Sharename / Type / Comment (for example ADMIN$, C$, IPC$ and custom shares).", "Una tabla de Sharename / Type / Comment (por ejemplo ADMIN$, C$, IPC$ y recursos propios)."),
      interpretation: l(
        "Shares ending in $ are administrative. A custom share is the interesting one; the listing working at all means null sessions are allowed.",
        "Los recursos que terminan en $ son administrativos. Un recurso propio es el interesante; que el listado funcione indica que se permiten sesiones nulas.",
      ),
      nextSteps: [l("Connect to the non-administrative shares.", "Conéctate a los recursos no administrativos."), l("Note it in the journal as a finding.", "Anótalo en el diario como hallazgo.")],
    },
    {
      id: "connect",
      title: l("Browse a share", "Explorar un recurso"),
      syntax: "smbclient //<TARGET>/<SHARE> -U <USER>",
      purpose: l("Opens an interactive session on one share.", "Abre una sesión interactiva en un recurso."),
      params: [
        { flag: "//<TARGET>/<SHARE>", text: l("Server and share name.", "Servidor y nombre del recurso.") },
        { flag: "-U <USER>", text: l("User name (it asks for the password).", "Nombre de usuario (pide la contraseña).") },
      ],
      expectedOutput: l("An `smb: \\>` prompt. Use ls, cd, get and put.", "Un prompt `smb: \\>`. Usa ls, cd, get y put."),
      interpretation: l(
        "NT_STATUS_ACCESS_DENIED means the account cannot read that share; NT_STATUS_LOGON_FAILURE means wrong credentials.",
        "NT_STATUS_ACCESS_DENIED significa que la cuenta no puede leer ese recurso; NT_STATUS_LOGON_FAILURE, que las credenciales son incorrectas.",
      ),
      nextSteps: [l("Download interesting files with get.", "Descarga los archivos interesantes con get."), l("Save any credentials you find in VIGIL.", "Guarda en VIGIL las credenciales que encuentres.")],
    },
    {
      id: "download-all",
      title: l("Download a whole share", "Descargar un recurso completo"),
      syntax: "smbclient //<TARGET>/<SHARE> -N -c 'recurse ON; prompt OFF; mget *'",
      purpose: l("Copies everything from a share that allows a null session.", "Copia todo el contenido de un recurso que permite sesión nula."),
      params: [
        { flag: "-c", text: l("Run these commands and exit.", "Ejecuta estos comandos y sale.") },
        { flag: "recurse ON; prompt OFF", text: l("Enter subfolders and do not ask for each file.", "Entra en subcarpetas y no preguntes por cada archivo.") },
        { flag: "mget *", text: l("Download everything.", "Descarga todo.") },
      ],
      expectedOutput: l("A line per file as it is copied into the current folder.", "Una línea por archivo a medida que se copia en la carpeta actual."),
      interpretation: l("Run it in an empty folder; large shares can take a long time.", "Ejecútalo en una carpeta vacía; los recursos grandes pueden tardar mucho."),
      nextSteps: [l("Search the files for passwords and configuration.", "Busca contraseñas y configuración en los archivos.")],
    },
  ],
  references: [{ label: "smbclient manual", url: "https://www.samba.org/samba/docs/current/man-html/smbclient.1.html" }],
  related: ["enum4linux-ng", "nmap", "topic:smb-enumeration"],
};
