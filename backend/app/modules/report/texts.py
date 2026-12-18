"""Report wording, in the two languages of the app."""

from __future__ import annotations

TEXTS: dict[str, dict[str, str]] = {
    "es-ES": {
        "report": "Informe de resultados",
        "draft": "BORRADOR: el proyecto aún no está finalizado.",
        "client": "Cliente",
        "period": "Periodo",
        "status": "Estado",
        "generated": "Generado el",
        "footer": "VIGIL - Informe confidencial",
        "page": "Página {n} de {total}",
        "summary": "1. Resumen ejecutivo",
        "summary_text": (
            "Se han identificado {vulns} vulnerabilidades y {findings} hallazgos sobre {hosts} "
            "hosts ({open_ports} puertos abiertos)."
        ),
        "severity": "Severidad",
        "vulns": "Vulnerabilidades",
        "findings": "Hallazgos",
        "none": "Ninguno",
        "scope": "2. Alcance",
        "type": "Tipo",
        "target": "Objetivo",
        "in_scope": "En alcance",
        "out_scope": "Fuera de alcance",
        "no_scope": "No se registraron objetivos.",
        "findings_h": "3. Hallazgos",
        "no_findings": "No se registraron hallazgos.",
        "description": "Descripción",
        "technical": "Detalles técnicos",
        "impact": "Impacto",
        "steps": "Pasos para reproducirlo",
        "remediation": "Recomendación",
        "references": "Referencias",
        "assets": "Activos afectados",
        "related": "Vulnerabilidades relacionadas",
        "evidence": "Evidencias",
        "vulns_h": "4. Vulnerabilidades",
        "no_vulns": "No se registraron vulnerabilidades.",
        "title": "Título",
        "host": "Host",
        "inventory": "5. Inventario de hosts y servicios",
        "no_hosts": "No se registraron hosts.",
        "port": "Puerto",
        "state": "Estado",
        "service": "Servicio",
        "no_ports": "Sin puertos registrados.",
        "notes": "6. Notas generales",
        "journal": "7. Diario de actividad",
        "journal_target": "Objetivo",
        "journal_tool": "Herramienta",
        "journal_command": "Comando",
        "journal_findings": "Hallazgos",
        "outdated": "desactualizado",
        "misconfigured": "mal configurado",
        "image": "imagen",
        "file": "archivo",
        "text": "texto",
        "project_status": (
            "planning=Planificación;active=Activo;completed=Completado;archived=Archivado"
        ),
        "severities": "critical=Crítica;high=Alta;medium=Media;low=Baja;info=Informativa",
        "finding_status": (
            "draft=Borrador;open=Abierto;confirmed=Confirmado;accepted_risk=Riesgo aceptado;"
            "remediated=Remediado;false_positive=Falso positivo"
        ),
        "port_states": "open=abierto;closed=cerrado;filtered=filtrado;unknown=desconocido",
    },
    "en": {
        "report": "Assessment report",
        "draft": "DRAFT: the project is not finished yet.",
        "client": "Client",
        "period": "Period",
        "status": "Status",
        "generated": "Generated on",
        "footer": "VIGIL - Confidential report",
        "page": "Page {n} of {total}",
        "summary": "1. Executive summary",
        "summary_text": (
            "{vulns} vulnerabilities and {findings} findings were recorded across {hosts} hosts "
            "({open_ports} open ports)."
        ),
        "severity": "Severity",
        "vulns": "Vulnerabilities",
        "findings": "Findings",
        "none": "None",
        "scope": "2. Scope",
        "type": "Type",
        "target": "Target",
        "in_scope": "In scope",
        "out_scope": "Out of scope",
        "no_scope": "No targets were recorded.",
        "findings_h": "3. Findings",
        "no_findings": "No findings were recorded.",
        "description": "Description",
        "technical": "Technical details",
        "impact": "Impact",
        "steps": "Steps to reproduce",
        "remediation": "Recommendation",
        "references": "References",
        "assets": "Affected assets",
        "related": "Related vulnerabilities",
        "evidence": "Evidence",
        "vulns_h": "4. Vulnerabilities",
        "no_vulns": "No vulnerabilities were recorded.",
        "title": "Title",
        "host": "Host",
        "inventory": "5. Host and service inventory",
        "no_hosts": "No hosts were recorded.",
        "port": "Port",
        "state": "State",
        "service": "Service",
        "no_ports": "No ports recorded.",
        "notes": "6. General notes",
        "journal": "7. Activity journal",
        "journal_target": "Target",
        "journal_tool": "Tool",
        "journal_command": "Command",
        "journal_findings": "Findings",
        "outdated": "outdated",
        "misconfigured": "misconfigured",
        "image": "image",
        "file": "file",
        "text": "text",
        "project_status": "planning=Planning;active=Active;completed=Completed;archived=Archived",
        "severities": "critical=Critical;high=High;medium=Medium;low=Low;info=Info",
        "finding_status": (
            "draft=Draft;open=Open;confirmed=Confirmed;accepted_risk=Accepted risk;"
            "remediated=Remediated;false_positive=False positive"
        ),
        "port_states": "open=open;closed=closed;filtered=filtered;unknown=unknown",
    },
}

LANGUAGES = tuple(TEXTS)


def lookup(lang: str, group: str, key: str) -> str:
    """Translate an enum value from one of the ``key=Label;...`` groups."""
    pairs = dict(item.split("=", 1) for item in TEXTS[lang][group].split(";"))
    return pairs.get(key, key)
