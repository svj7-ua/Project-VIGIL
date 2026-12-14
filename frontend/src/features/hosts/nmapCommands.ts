/**
 * Nmap commands taught in the "Enumeración de Servicios" course notes, adapted for VIGIL: they save
 * XML (-oX / -oA) because that is the only format VIGIL reads. They are shown as text to copy and
 * explained flag by flag; VIGIL never runs them. The explanations live in the `hosts` i18n
 * namespace under `nmap.help.flags.<key>`.
 */
export const FLAG_KEYS: Record<string, string> = {
  "-p-": "allPorts",
  "--open": "open",
  "-sSCV": "sSCV",
  "-sCV": "sCV",
  "-sS": "sS",
  "-sUCV": "sUCV",
  "-vvv": "vvv",
  "-n": "n",
  "-Pn": "Pn",
  "-T5": "T5",
  "-oX": "oX",
  "-oA": "oA",
  "--max-retries 2": "maxRetries",
  "--min-rate 2000": "minRate",
  "-p $ports": "pList",
  "grep -oP": "grepPorts",
  "paste -sd,": "pasteJoin",
  "--top-ports 1000": "topPorts",
  "-iL": "iL",
  "-sn": "sn",
};

export interface NmapStep {
  id: string;
  command: string;
  flags: string[];
}

export interface NmapPreset {
  id: string;
  steps: NmapStep[];
}

export const NMAP_PRESETS: NmapPreset[] = [
  {
    id: "lab",
    steps: [
      {
        id: "scan",
        command: "sudo nmap <IP> -p- --open -sSCV -vvv -n -Pn -T5 -oX <nombre>",
        flags: ["-p-", "--open", "-sSCV", "-vvv", "-n", "-Pn", "-T5", "-oX"],
      },
    ],
  },
  {
    id: "real",
    steps: [
      {
        id: "pass1",
        command: "sudo nmap <IP> -p- -sS --max-retries 2 --min-rate 2000 -n -Pn -oA <salida>",
        flags: ["-p-", "-sS", "--max-retries 2", "--min-rate 2000", "-n", "-Pn", "-oA"],
      },
      {
        id: "extract",
        command: "ports=$(grep -oP '\\d+(?=/open)' <salida>.gnmap | paste -sd,)",
        flags: ["grep -oP", "paste -sd,"],
      },
      {
        id: "pass2",
        command: "sudo nmap <IP> -p $ports -sCV -n -Pn -oX <final>",
        flags: ["-p $ports", "-sCV", "-n", "-Pn", "-oX"],
      },
    ],
  },
  {
    id: "udp",
    steps: [
      {
        id: "scan",
        command: "sudo nmap <IP> -sUCV --top-ports 1000 -n -Pn -oX <salida>",
        flags: ["-sUCV", "--top-ports 1000", "-n", "-Pn", "-oX"],
      },
    ],
  },
  {
    id: "multi",
    steps: [
      {
        id: "scan",
        command: "sudo nmap -iL ips.txt -p- --open -sSCV -vvv -n -Pn -T5 -oX <nombre>",
        flags: ["-iL", "-p-", "--open", "-sSCV", "-vvv", "-n", "-Pn", "-T5", "-oX"],
      },
    ],
  },
  {
    id: "discovery",
    steps: [
      {
        id: "scan",
        command: "nmap -sn 192.168.1.0/24 -oX <red>",
        flags: ["-sn", "-oX"],
      },
    ],
  },
];
