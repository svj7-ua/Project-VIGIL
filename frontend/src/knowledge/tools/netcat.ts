import { l } from "../types";
import type { ToolEntry } from "../types";

export const netcat: ToolEntry = {
  id: "netcat",
  name: "Netcat / Ncat",
  aliases: ["nc", "ncat", "netcat"],
  summary: l("Read and write raw TCP/UDP connections.", "Leer y escribir conexiones TCP/UDP en bruto."),
  description: l(
    "Netcat opens a TCP or UDP connection (or listens for one) and moves bytes both ways. Ncat is the Nmap project's version, with TLS support.",
    "Netcat abre una conexión TCP o UDP (o escucha una) y mueve bytes en ambos sentidos. Ncat es la versión del proyecto Nmap, con soporte TLS.",
  ),
  purpose: l(
    "Talk to a service by hand: grab banners, test a port, receive a connection.",
    "Hablar con un servicio a mano: leer banners, probar un puerto, recibir una conexión.",
  ),
  phases: ["reconnaissance", "enumeration", "exploitation", "post_exploitation"],
  useCases: [
    l("Read the banner a service sends when you connect.", "Leer el banner que envía un servicio al conectar."),
    l("Check quickly whether a port is reachable.", "Comprobar rápido si un puerto es alcanzable."),
    l("Listen on a port to receive a connection in a lab.", "Escuchar en un puerto para recibir una conexión en un laboratorio."),
  ],
  commands: [
    {
      id: "banner",
      title: l("Banner grabbing", "Lectura de banner"),
      syntax: "nc -nv <TARGET> <PORT>",
      purpose: l("Connects to a port and shows what the service says first.", "Conecta a un puerto y muestra lo primero que dice el servicio."),
      params: [
        { flag: "-n", text: l("Do not resolve DNS names (faster, quieter).", "No resolver nombres DNS (más rápido y discreto).") },
        { flag: "-v", text: l("Verbose: report whether the connection succeeded.", "Verboso: informa de si la conexión tuvo éxito.") },
      ],
      expectedOutput: l("A line such as “(UNKNOWN) [10.0.0.5] 21 (ftp) open” followed by the banner.", "Una línea como «(UNKNOWN) [10.0.0.5] 21 (ftp) open» seguida del banner."),
      interpretation: l(
        "Many services print product and version immediately. A silent port may expect you to send something first (for example an HTTP request).",
        "Muchos servicios imprimen producto y versión al instante. Un puerto silencioso puede esperar que envíes algo primero (por ejemplo una petición HTTP).",
      ),
      nextSteps: [
        l("Record the version in the service and look for known CVEs.", "Anota la versión en el servicio y busca CVE conocidos."),
      ],
    },
    {
      id: "port-check",
      title: l("Check a port range", "Comprobar un rango de puertos"),
      syntax: "nc -zv <TARGET> 20-100",
      purpose: l("Tests which ports in a range accept a connection, without sending data.", "Prueba qué puertos de un rango aceptan conexión, sin enviar datos."),
      params: [
        { flag: "-z", text: l("Zero-I/O mode: only check that the port is open.", "Modo sin E/S: solo comprueba que el puerto esté abierto.") },
        { flag: "20-100", text: l("The port range to test.", "El rango de puertos a probar.") },
      ],
      expectedOutput: l("“succeeded!” (or “open”) for each reachable port.", "«succeeded!» (u «open») por cada puerto alcanzable."),
      interpretation: l("It is slow and basic; use Nmap for serious scans.", "Es lento y básico; usa Nmap para escaneos serios."),
      nextSteps: [l("Switch to Nmap for versions and scripts.", "Pasa a Nmap para versiones y scripts.")],
    },
    {
      id: "listener",
      title: l("Listen on a port", "Escuchar en un puerto"),
      syntax: "nc -lvnp <PORT>",
      purpose: l("Waits for an incoming connection on your own machine (lab exercises, file transfers).", "Espera una conexión entrante en tu propia máquina (ejercicios de laboratorio, transferencias)."),
      params: [
        { flag: "-l", text: l("Listen mode.", "Modo escucha.") },
        { flag: "-p <PORT>", text: l("Local port to listen on (some versions take it without -p).", "Puerto local en el que escuchar (algunas versiones lo aceptan sin -p).") },
        { flag: "-v -n", text: l("Verbose, no DNS.", "Verboso, sin DNS.") },
      ],
      expectedOutput: l("“listening on [any] <PORT> …” and then the remote address when something connects.", "«listening on [any] <PORT> …» y luego la dirección remota cuando algo conecta."),
      interpretation: l(
        "Flags differ between the traditional, OpenBSD and Ncat versions: check `nc -h` on your system.",
        "Las opciones difieren entre las versiones tradicional, OpenBSD y Ncat: revisa `nc -h` en tu sistema.",
      ),
      nextSteps: [l("Close the listener when the exercise ends.", "Cierra el listener cuando termine el ejercicio.")],
    },
    {
      id: "tls",
      title: l("Connect over TLS (Ncat)", "Conectar por TLS (Ncat)"),
      syntax: "ncat --ssl <TARGET> <PORT>",
      purpose: l("Opens a TLS connection so you can talk to HTTPS, IMAPS and similar services by hand.", "Abre una conexión TLS para hablar a mano con HTTPS, IMAPS y servicios similares."),
      params: [{ flag: "--ssl", text: l("Use TLS for the connection.", "Usa TLS en la conexión.") }],
      expectedOutput: l("An open session; type a request (for example GET / HTTP/1.1) to see the answer.", "Una sesión abierta; escribe una petición (por ejemplo GET / HTTP/1.1) para ver la respuesta."),
      interpretation: l("If the handshake fails the port may not speak TLS.", "Si el handshake falla, puede que el puerto no hable TLS."),
      nextSteps: [l("Inspect the certificate with Nmap's ssl-cert script.", "Inspecciona el certificado con el script ssl-cert de Nmap.")],
    },
  ],
  references: [
    { label: "Ncat users' guide", url: "https://nmap.org/ncat/guide/" },
    { label: "OpenBSD nc manual", url: "https://man.openbsd.org/nc.1" },
  ],
  related: ["nmap", "topic:web-enumeration"],
};
