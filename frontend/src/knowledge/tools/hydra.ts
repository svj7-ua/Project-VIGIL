import { l } from "../types";
import type { ToolEntry } from "../types";

export const hydra: ToolEntry = {
  id: "hydra",
  name: "Hydra",
  summary: l("Online password guessing against network services.", "Adivinación de contraseñas en línea contra servicios de red."),
  description: l(
    "Hydra tries many user/password combinations against a live service (SSH, FTP, HTTP forms, RDP…) in parallel.",
    "Hydra prueba muchas combinaciones usuario/contraseña contra un servicio activo (SSH, FTP, formularios HTTP, RDP…) en paralelo.",
  ),
  purpose: l(
    "Check whether a service accepts weak or default credentials, only where you are authorised to test it.",
    "Comprobar si un servicio acepta credenciales débiles o por defecto, solo donde estés autorizado a probarlo.",
  ),
  phases: ["credential_discovery", "exploitation"],
  useCases: [
    l("Test a short list of default or leaked passwords against a login.", "Probar una lista corta de contraseñas por defecto o filtradas contra un acceso."),
    l("Audit a lab service for weak passwords.", "Auditar un servicio de laboratorio en busca de contraseñas débiles."),
  ],
  commands: [
    {
      id: "ssh",
      title: l("SSH login guessing", "Adivinación de acceso SSH"),
      syntax: "hydra -l <USER> -P <WORDLIST> -t 4 ssh://<TARGET>",
      purpose: l("Tries each password of the list for one user on SSH.", "Prueba cada contraseña de la lista para un usuario por SSH."),
      params: [
        { flag: "-l <USER>", text: l("A single login name (-L takes a file of names).", "Un único nombre de usuario (-L toma un archivo de nombres).") },
        { flag: "-P <WORDLIST>", text: l("File with the passwords to try (-p for a single one).", "Archivo con las contraseñas a probar (-p para una sola).") },
        { flag: "-t 4", text: l("Parallel connections; keep it low to avoid lockouts and bans.", "Conexiones en paralelo; mantenlo bajo para evitar bloqueos y baneos.") },
        { flag: "ssh://<TARGET>", text: l("Service and target.", "Servicio y objetivo.") },
      ],
      expectedOutput: l("“[22][ssh] host: … login: … password: …” for each valid pair.", "«[22][ssh] host: … login: … password: …» por cada par válido."),
      interpretation: l(
        "A hit means the credential is valid. Account lockouts and rate limiting are real: check the policy first, and keep the lists short.",
        "Un acierto significa que la credencial es válida. Los bloqueos de cuenta y los límites de tasa existen: revisa antes la política y mantén las listas cortas.",
      ),
      nextSteps: [l("Save the credential in VIGIL and mark it validated.", "Guarda la credencial en VIGIL y márcala como validada."), l("Journal the attempt, including failed ones.", "Anota el intento en el diario, incluidos los fallidos.")],
    },
    {
      id: "http-form",
      title: l("HTTP login form", "Formulario de login HTTP"),
      syntax: 'hydra -l <USER> -P <WORDLIST> <TARGET> http-post-form "/login:username=^USER^&password=^PASS^:F=Invalid"',
      purpose: l("Guesses passwords against a web login form.", "Adivina contraseñas contra un formulario de login web."),
      params: [
        { flag: "http-post-form", text: l("Module for POST forms; its argument is path:body:failure-condition.", "Módulo para formularios POST; su argumento es ruta:cuerpo:condición-de-fallo.") },
        { flag: "^USER^ ^PASS^", text: l("Where Hydra inserts each login and password.", "Donde Hydra inserta cada usuario y contraseña.") },
        { flag: "F=Invalid", text: l("Text that appears when the login fails.", "Texto que aparece cuando el login falla.") },
      ],
      expectedOutput: l("The same “[80][http-post-form] …” hit line.", "La misma línea de acierto «[80][http-post-form] …»."),
      interpretation: l(
        "If the failure text is wrong every guess looks like a success. Test the form manually first to learn the exact field names and error message.",
        "Si el texto de fallo es incorrecto, cada intento parece un éxito. Prueba el formulario a mano antes para conocer los nombres de campo y el mensaje de error exactos.",
      ),
      nextSteps: [l("Verify the hit by logging in manually.", "Verifica el acierto iniciando sesión a mano.")],
    },
  ],
  references: [{ label: "THC-Hydra on GitHub", url: "https://github.com/vanhauser-thc/thc-hydra" }],
  related: ["john", "hashcat", "topic:password-hashes"],
};
