import { l } from "../types";
import type { ToolEntry } from "../types";

export const hashcat: ToolEntry = {
  id: "hashcat",
  name: "Hashcat",
  summary: l("GPU-accelerated offline hash cracker.", "Crackeador de hashes sin conexión acelerado por GPU."),
  description: l(
    "Hashcat cracks hashes very fast using the GPU. You must tell it the hash type (mode) explicitly.",
    "Hashcat crackea hashes muy rápido usando la GPU. Debes indicarle explícitamente el tipo de hash (modo).",
  ),
  purpose: l(
    "Recover passwords from large sets of hashes or from slow hash types.",
    "Recuperar contraseñas de grandes conjuntos de hashes o de tipos de hash lentos.",
  ),
  phases: ["credential_discovery", "post_exploitation"],
  useCases: [
    l("Crack NTLM hashes dumped from a Windows lab machine.", "Crackear hashes NTLM volcados de una máquina Windows de laboratorio."),
    l("Crack Kerberos tickets captured during an Active Directory exercise.", "Crackear tickets Kerberos capturados en un ejercicio de Active Directory."),
  ],
  commands: [
    {
      id: "wordlist",
      title: l("Dictionary attack", "Ataque por diccionario"),
      syntax: "hashcat -m <MODE> -a 0 <HASHFILE> <WORDLIST>",
      purpose: l("Tries every word of the list against the hashes.", "Prueba cada palabra de la lista contra los hashes."),
      params: [
        { flag: "-m <MODE>", text: l("Hash type number, e.g. 0 MD5, 1000 NTLM, 1800 sha512crypt, 13100 Kerberoast, 18200 AS-REP.", "Número del tipo de hash, p. ej. 0 MD5, 1000 NTLM, 1800 sha512crypt, 13100 Kerberoast, 18200 AS-REP.") },
        { flag: "-a 0", text: l("Attack mode 0: straight dictionary.", "Modo de ataque 0: diccionario directo.") },
      ],
      expectedOutput: l("A status screen ending with “Status: Cracked” or “Exhausted”.", "Una pantalla de estado que termina en «Status: Cracked» o «Exhausted»."),
      interpretation: l(
        "“Token length exception” usually means the wrong mode or a malformed hash line. Check the example hashes page for the exact format.",
        "«Token length exception» suele indicar un modo incorrecto o una línea de hash mal formada. Consulta la página de hashes de ejemplo para el formato exacto.",
      ),
      nextSteps: [l("Show the results with --show.", "Muestra los resultados con --show."), l("Add rules to widen the search.", "Añade reglas para ampliar la búsqueda.")],
      references: [{ label: "Example hashes", url: "https://hashcat.net/wiki/doku.php?id=example_hashes" }],
    },
    {
      id: "show",
      title: l("Show cracked hashes", "Mostrar hashes crackeados"),
      syntax: "hashcat -m <MODE> <HASHFILE> --show",
      purpose: l("Prints the hash:password pairs already stored in the potfile.", "Imprime los pares hash:contraseña ya guardados en el potfile."),
      params: [{ flag: "--show", text: l("Display the cracked results from the potfile.", "Muestra los resultados crackeados del potfile.") }],
      expectedOutput: l("One hash:password per line.", "Un hash:contraseña por línea."),
      interpretation: l("Use the same -m as when cracking.", "Usa el mismo -m que al crackear."),
      nextSteps: [l("Save the credentials in VIGIL.", "Guarda las credenciales en VIGIL.")],
    },
    {
      id: "rules",
      title: l("Dictionary with rules", "Diccionario con reglas"),
      syntax: "hashcat -m <MODE> -a 0 <HASHFILE> <WORDLIST> -r best64.rule",
      purpose: l("Mutates each word (capitals, numbers, suffixes) to cover common password habits.", "Muta cada palabra (mayúsculas, números, sufijos) para cubrir hábitos comunes de contraseñas."),
      params: [{ flag: "-r best64.rule", text: l("Rule file; use the path of the rules shipped with your Hashcat.", "Archivo de reglas; usa la ruta de las reglas que trae tu Hashcat.") }],
      expectedOutput: l("Same status screen, with many more candidates tried.", "La misma pantalla de estado, con muchos más candidatos probados."),
      interpretation: l("Rules multiply the work, so the run takes longer.", "Las reglas multiplican el trabajo, así que la ejecución tarda más."),
      nextSteps: [l("Try a larger wordlist if this fails.", "Prueba un diccionario mayor si esto falla.")],
    },
  ],
  references: [
    { label: "Hashcat wiki", url: "https://hashcat.net/wiki/doku.php?id=hashcat" },
    { label: "Example hashes", url: "https://hashcat.net/wiki/doku.php?id=example_hashes" },
  ],
  related: ["john", "hydra", "topic:password-hashes"],
};
