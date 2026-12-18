import { l } from "../types";
import type { ToolEntry } from "../types";

export const john: ToolEntry = {
  id: "john",
  name: "John the Ripper",
  aliases: ["john", "jtr"],
  summary: l("Offline password hash cracker.", "Crackeador de hashes de contraseñas sin conexión."),
  description: l(
    "John tries candidate passwords against a captured hash on your own machine and detects many hash formats automatically.",
    "John prueba contraseñas candidatas contra un hash capturado en tu propia máquina y detecta automáticamente muchos formatos de hash.",
  ),
  purpose: l(
    "Recover the password behind a hash, or audit how strong a password is.",
    "Recuperar la contraseña que hay detrás de un hash, o auditar lo fuerte que es una contraseña.",
  ),
  phases: ["credential_discovery", "post_exploitation"],
  useCases: [
    l("Crack hashes found in /etc/shadow or in a database dump.", "Crackear hashes encontrados en /etc/shadow o en un volcado de base de datos."),
    l("Crack protected archives and keys after converting them to hashes.", "Crackear archivos y claves protegidos tras convertirlos en hashes."),
  ],
  commands: [
    {
      id: "wordlist",
      title: l("Crack with a wordlist", "Crackear con diccionario"),
      syntax: "john --wordlist=<WORDLIST> <HASHFILE>",
      purpose: l("Tries each word of the list against the hashes in the file.", "Prueba cada palabra de la lista contra los hashes del archivo."),
      params: [
        { flag: "--wordlist=<WORDLIST>", text: l("Dictionary of candidate passwords.", "Diccionario de contraseñas candidatas.") },
        { flag: "--format=<FORMAT>", text: l("Optional: force the hash format when auto-detection is wrong.", "Opcional: fuerza el formato del hash cuando la autodetección falla.") },
      ],
      expectedOutput: l("Each cracked password printed with its user, then a session summary.", "Cada contraseña crackeada impresa con su usuario y un resumen de la sesión."),
      interpretation: l(
        "“No password hashes loaded” means the format was not recognised; pass --format explicitly. No result only means the password is not in your list.",
        "«No password hashes loaded» significa que no se reconoció el formato; indica --format explícitamente. Que no haya resultado solo implica que la contraseña no está en tu lista.",
      ),
      nextSteps: [l("Show the cracked passwords with --show.", "Muestra las contraseñas crackeadas con --show."), l("Try rules or another wordlist.", "Prueba reglas u otro diccionario.")],
    },
    {
      id: "show",
      title: l("Show cracked passwords", "Mostrar contraseñas crackeadas"),
      syntax: "john --show <HASHFILE>",
      purpose: l("Prints what John has already cracked for that file.", "Imprime lo que John ya ha crackeado de ese archivo."),
      params: [{ flag: "--show", text: l("Display the cracked passwords stored in John's pot file.", "Muestra las contraseñas crackeadas guardadas en el pot file de John.") }],
      expectedOutput: l("user:password lines and a count of cracked and remaining hashes.", "Líneas usuario:contraseña y un recuento de hashes crackeados y restantes."),
      interpretation: l("Results persist between runs, so you can stop and resume.", "Los resultados persisten entre ejecuciones, así que puedes parar y reanudar."),
      nextSteps: [l("Save the cracked credentials in VIGIL.", "Guarda en VIGIL las credenciales crackeadas.")],
    },
    {
      id: "convert",
      title: l("Convert a file to a hash", "Convertir un archivo en hash"),
      syntax: "zip2john <FILE>.zip > hash.txt",
      purpose: l("Extracts a crackable hash from a password-protected ZIP (similar tools exist for ssh keys, PDFs and more).", "Extrae un hash crackeable de un ZIP protegido con contraseña (existen herramientas similares para claves ssh, PDF y más)."),
      params: [{ flag: "> hash.txt", text: l("Save the hash to a file for John.", "Guarda el hash en un archivo para John.") }],
      expectedOutput: l("A single line starting with the file name and a $pkzip$ (or similar) hash.", "Una línea que empieza por el nombre del archivo y un hash $pkzip$ (o similar)."),
      interpretation: l("These *2john helpers come with the jumbo version of John.", "Estos ayudantes *2john vienen con la versión jumbo de John."),
      nextSteps: [l("Crack hash.txt with a wordlist.", "Crackea hash.txt con un diccionario.")],
    },
  ],
  references: [{ label: "John the Ripper documentation", url: "https://www.openwall.com/john/doc/" }],
  related: ["hashcat", "hydra", "topic:password-hashes"],
};
