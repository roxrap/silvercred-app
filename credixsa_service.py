import requests
import streamlit as st


def credixsa_activo() -> bool:
    """Verifica si la integración con Credixsa está habilitada en Secrets."""
    try:
        return bool(st.secrets.get("credixsa", {}).get("ENABLED", False))
    except Exception:
        return False


def _get_pos(campos: list[str], pos_excel: int, default: str = "") -> str:
    """Obtiene el valor según el número de posición del Excel (base 1)."""
    idx = pos_excel - 1
    if 0 <= idx < len(campos):
        return campos[idx].strip()
    return default


def parsear_respuesta_credixsa(raw_text: str) -> dict:
    """Mapea las 183 posiciones devueltas por ws004.php según la especificación oficial."""
    campos = [c.strip() for c in raw_text.split("|")]

    observaciones_raw = _get_pos(campos, 10)
    observaciones_lista = [
        obs.strip() for obs in observaciones_raw.split(";") if obs.strip()
    ]

    datos = {
        "total_campos": len(campos),
        "raw": raw_text,
        # Control y dictamen (Posiciones 6 a 10)
        "id_consulta": _get_pos(campos, 6),
        "existencia_validada": _get_pos(campos, 7),  # SI / NO
        "nombre_validado": _get_pos(campos, 8),      # SI / NO / vacio
        "resultado": _get_pos(campos, 9),            # Dictamen según política
        "observaciones": observaciones_lista,
        "observaciones_texto": observaciones_raw,
        # Datos personales (Posiciones 11 a 19)
        "dni": _get_pos(campos, 11),
        "cuil": _get_pos(campos, 12),
        "nombre": _get_pos(campos, 13),
        "domicilio": _get_pos(campos, 14),
        "cp": _get_pos(campos, 15),
        "localidad": _get_pos(campos, 16),
        "provincia": _get_pos(campos, 17),
        "fecha_nacimiento": _get_pos(campos, 18),
        "sexo": _get_pos(campos, 19),
        # Datos fiscales (Posiciones 20 a 33)
        "cuit": _get_pos(campos, 20),
        "ganancias": _get_pos(campos, 26),
        "iva": _get_pos(campos, 27),
        "monotributo": _get_pos(campos, 28),
        "integra_sociedades": _get_pos(campos, 29),
        "empleador": _get_pos(campos, 30),
        "actividad_principal": _get_pos(campos, 32),
        "inicio_actividades": _get_pos(campos, 33),
        # Base Credixsa (Posiciones 34 a 55)
        "atrasos_vigentes_cat2": _get_pos(campos, 34, "0"),
        "atrasos_vigentes_cat3": _get_pos(campos, 35, "0"),
        "atrasos_vigentes_cat4": _get_pos(campos, 36, "0"),
        "atrasos_vigentes_cat5": _get_pos(campos, 37, "0"),
        "moroso_entidad_vigente": _get_pos(campos, 54),      # S / N
        "moroso_entidad_no_vigente": _get_pos(campos, 55),   # S / N
        # Sistema Financiero Vigente (Posiciones 56 a 71)
        "cant_sit1_vig": _get_pos(campos, 56, "0"),
        "cant_sit2_vig": _get_pos(campos, 57, "0"),
        "cant_sit3_vig": _get_pos(campos, 58, "0"),
        "cant_sit4_vig": _get_pos(campos, 59, "0"),
        "cant_sit5_vig": _get_pos(campos, 60, "0"),
        "cant_sit6_vig": _get_pos(campos, 61, "0"),
        "cant_refin_vig": _get_pos(campos, 62, "0"),
        "cant_juridica_vig": _get_pos(campos, 63, "0"),
        "monto_sit1_vig": _get_pos(campos, 64, "0"),
        "monto_sit2_vig": _get_pos(campos, 65, "0"),
        "monto_sit3_vig": _get_pos(campos, 66, "0"),
        "monto_sit4_vig": _get_pos(campos, 67, "0"),
        "monto_sit5_vig": _get_pos(campos, 68, "0"),
        "monto_sit6_vig": _get_pos(campos, 69, "0"),
        "monto_refin_vig": _get_pos(campos, 70, "0"),
        "monto_juridica_vig": _get_pos(campos, 71, "0"),
        # Historial Sistema Financiero (6, 12 y 24 meses)
        "cant_sit2_12m": _get_pos(campos, 89, "0"),
        "cant_sit3_12m": _get_pos(campos, 90, "0"),
        "cant_sit4_12m": _get_pos(campos, 91, "0"),
        "cant_sit5_12m": _get_pos(campos, 92, "0"),
        "cant_sit2_24m": _get_pos(campos, 105, "0"),
        "cant_sit3_24m": _get_pos(campos, 106, "0"),
        "cant_sit4_24m": _get_pos(campos, 107, "0"),
        "cant_sit5_24m": _get_pos(campos, 108, "0"),
        "deudas_ex_entidades": _get_pos(campos, 120, "0"),
        # Cheques rechazados (Posiciones 121 a 162)
        "cheques_sf_impagos_12m": _get_pos(campos, 123, "0"),
        "cheques_sf_impagos_60m": _get_pos(campos, 125, "0"),
        "cheques_sf_sin_multa": _get_pos(campos, 131, "0"),
        "monto_cheques_sf_impagos_60m": _get_pos(campos, 136, "0"),
        # Consultas y alertas (Posiciones 174 a 183)
        "consultas_ult_5d": _get_pos(campos, 174, "0"),
        "consultas_ult_30d": _get_pos(campos, 175, "0"),
        "alerta_fallecido": _get_pos(campos, 180, "N"),
        "telefono_1": _get_pos(campos, 181),
        "telefono_2": _get_pos(campos, 182),
        "telefono_3": _get_pos(campos, 183),
    }
    return datos


def formatear_para_agente(datos: dict) -> str:
    """Genera un resumen limpio del informe Credixsa para el análisis del agente."""
    obs = "\n  - ".join(datos["observaciones"]) if datos["observaciones"] else "Sin observaciones"
    return f"""=== INFORME AUTOMÁTICO CREDIXSA (Web Service) ===
ID Consulta: {datos['id_consulta']} | Existencia validada: {datos['existencia_validada']} | Nombre validado: {datos['nombre_validado']}
DICTAMEN / RESULTADO POLÍTICA: {datos['resultado'] or 'Sin resultado'}
OBSERVACIONES CREDIXSA:
  - {obs}

DATOS IDENTIFICATORIOS Y FISCALES:
- Nombre: {datos['nombre']} | DNI: {datos['dni']} | CUIL: {datos['cuil']} | Nac.: {datos['fecha_nacimiento']}
- Domicilio: {datos['domicilio']}, {datos['localidad']} ({datos['provincia']}) CP {datos['cp']}
- Monotributo: {datos['monotributo'] or 'No'} | Empleador: {datos['empleador']} | Inicio Act.: {datos['inicio_actividades'] or 'N/A'} | Fallecido: {datos['alerta_fallecido']}

DEUDAS EN BASE CREDIXSA (Comerciales/Financieras adheridas):
- Atrasos vigentes: Cat.2={datos['atrasos_vigentes_cat2'] or 0}, Cat.3={datos['atrasos_vigentes_cat3'] or 0}, Cat.4={datos['atrasos_vigentes_cat4'] or 0}, Cat.5={datos['atrasos_vigentes_cat5'] or 0}
- Moroso en Silvercred: Vigente={datos['moroso_entidad_vigente'] or 'N'} | No Vigente={datos['moroso_entidad_no_vigente'] or 'N'}

SISTEMA FINANCIERO (BCRA según Credixsa):
- Vigente (Cant / Monto): Sit.1={datos['cant_sit1_vig'] or 0} (${datos['monto_sit1_vig'] or 0}) | Sit.2={datos['cant_sit2_vig'] or 0} (${datos['monto_sit2_vig'] or 0}) | Sit.3={datos['cant_sit3_vig'] or 0} (${datos['monto_sit3_vig'] or 0}) | Sit.4={datos['cant_sit4_vig'] or 0} (${datos['monto_sit4_vig'] or 0}) | Sit.5={datos['cant_sit5_vig'] or 0} (${datos['monto_sit5_vig'] or 0}) | Sit.6={datos['cant_sit6_vig'] or 0} (${datos['monto_sit6_vig'] or 0})
- Refinanciaciones vig.: {datos['cant_refin_vig'] or 0} (${datos['monto_refin_vig'] or 0}) | Jurídicas vig.: {datos['cant_juridica_vig'] or 0} (${datos['monto_juridica_vig'] or 0})
- Últimos 12 meses (Cant): Sit.2={datos['cant_sit2_12m'] or 0}, Sit.3={datos['cant_sit3_12m'] or 0}, Sit.4={datos['cant_sit4_12m'] or 0}, Sit.5={datos['cant_sit5_12m'] or 0}
- Últimos 24 meses (Cant): Sit.2={datos['cant_sit2_24m'] or 0}, Sit.3={datos['cant_sit3_24m'] or 0}, Sit.4={datos['cant_sit4_24m'] or 0}, Sit.5={datos['cant_sit5_24m'] or 0}
- Deudas ex entidades financieras: {datos['deudas_ex_entidades'] or 0}

CHEQUES Y CONSULTAS:
- Cheques sin fondos impagos (60m): {datos['cheques_sf_impagos_60m'] or 0} (${datos['monto_cheques_sf_impagos_60m'] or 0}) | Sin pago multa: {datos['cheques_sf_sin_multa'] or 0}
- Consultas en últimos 5 días: {datos['consultas_ult_5d'] or 0} | Últimos 30 días: {datos['consultas_ult_30d'] or 0}
"""


def consultar_credixsa(
    documento: str,
    nombre: str = "",
    id_politica: str | None = None,
    timeout: int = 15,
) -> dict:
    """
    Consulta el Web Service de Credixsa (ws004.php) por POST.
    Importante: si 'documento' es DNI (7 u 8 dígitos), enviar 'nombre' (APELLIDO NOMBRE).
    """
    if not credixsa_activo():
        return {
            "activo": False,
            "ok": False,
            "mensaje": "Consulta automática de Credixsa desactivada por configuración.",
            "datos": None,
            "texto_para_ia": "",
        }

    cfg = st.secrets.get("credixsa", {})
    url = cfg.get("URL", "https://webservice.credixsa.com/ws004.php")
    usuario = str(cfg.get("USUARIO", "")).strip()
    clave = str(cfg.get("CLAVE", "")).strip()
    politica = (
        str(id_politica).strip()
        if id_politica is not None
        else str(cfg.get("ID_POLITICA", "")).strip()
    )

    if not usuario or not clave:
        return {
            "activo": True,
            "ok": False,
            "mensaje": "Faltan credenciales de Credixsa en st.secrets['credixsa'].",
            "datos": None,
            "texto_para_ia": "",
        }

    doc_limpio = "".join(filter(str.isdigit, str(documento)))
    if not doc_limpio:
        return {
            "activo": True,
            "ok": False,
            "mensaje": "Documento inválido para consulta en Credixsa.",
            "datos": None,
            "texto_para_ia": "",
        }

    payload = {
        "wscx_id": doc_limpio,
        "wscx_usu": usuario,
        "wscx_pas": clave,
        "wscx_nom": str(nombre or "").strip().upper(),
    }
    if politica:
        payload["wscx_idpol"] = politica

    try:
        response = requests.post(url, data=payload, timeout=timeout)
        response.raise_for_status()
        response.encoding = response.apparent_encoding or "latin-1"
        raw_text = response.text.strip()

        if not raw_text:
            return {
                "activo": True,
                "ok": False,
                "mensaje": "Credixsa devolvió una respuesta vacía.",
                "datos": None,
                "texto_para_ia": "",
            }

        datos = parsear_respuesta_credixsa(raw_text)

        if datos["existencia_validada"].upper() == "NO":
            return {
                "activo": True,
                "ok": False,
                "mensaje": f"Credixsa no encontró registros para el documento {doc_limpio}.",
                "datos": datos,
                "texto_para_ia": formatear_para_agente(datos),
            }

        return {
            "activo": True,
            "ok": True,
            "mensaje": "Consulta Credixsa exitosa.",
            "datos": datos,
            "texto_para_ia": formatear_para_agente(datos),
        }

    except requests.exceptions.Timeout:
        return {
            "activo": True,
            "ok": False,
            "mensaje": "Tiempo de espera agotado al conectar con Credixsa.",
            "datos": None,
            "texto_para_ia": "",
        }
    except requests.exceptions.RequestException as e:
        return {
            "activo": True,
            "ok": False,
            "mensaje": f"Error de conexión con Credixsa: {e}",
            "datos": None,
            "texto_para_ia": "",
        }
