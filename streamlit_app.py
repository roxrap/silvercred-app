import streamlit as st
import os
import tempfile
from services import registrar_auditoria_sheet
from ai_analyzer import analizar_credito_con_fallback
from bcra_api import consultar_bcra_api
from credixsa_service import consultar_credixsa, credixsa_activo
from datetime import datetime, timedelta, timezone

# --- CONFIGURACIÓN DE ZONA HORARIA ARGENTINA (UTC-3) ---
zona_arg = timezone(timedelta(hours=-3))
f_argentina = datetime.now(zona_arg)
fecha_hora_actual = f_argentina.strftime("%d/%m/%Y %H:%M:%S")

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(
    page_title="Silvercred - Sistema de Evaluación Crediticia",
    page_icon="logo.png" if os.path.exists("logo.png") else "💳",
    layout="wide"
)

GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "")
USA_CREDIXSA_AUTO = credixsa_activo()

# --- BARRA LATERAL ---
with st.sidebar:
    if os.path.exists("logo.png"):
        st.image("logo.png", width="stretch")
    st.markdown("---")
    st.markdown("### 🏢 Sucursales operativas")
    st.markdown("- Santa Fe\n- San Javier")
    st.markdown("---")
    if USA_CREDIXSA_AUTO:
        st.info("Módulo Activo: BCRA API + Credixsa Web Service Auto + Análisis IA y Sheets")
    else:
        st.info("Módulo Activo: Validación BCRA por API + Análisis IA y Auditoría Sheets")

# --- INICIALIZAR ESTADO DE SESIÓN ---
if "bcra_resultado" not in st.session_state:
    st.session_state.bcra_resultado = None
if "credixsa_resultado" not in st.session_state:
    st.session_state.credixsa_resultado = None
if "analisis_resultado" not in st.session_state:
    st.session_state.analisis_resultado = None
if "modelo_usado" not in st.session_state:
    st.session_state.modelo_usado = None
if "tiempo_total" not in st.session_state:
    st.session_state.tiempo_total = None
if "nombre_cliente" not in st.session_state:
    st.session_state.nombre_cliente = None
if "tipo_operacion" not in st.session_state:
    st.session_state.tipo_operacion = None
if "cuil_cliente" not in st.session_state:
    st.session_state.cuil_cliente = None

# --- INTERFAZ PRINCIPAL ---
st.title("💳 Silvercred - Sistema de Evaluación Crediticia")
st.markdown("---")
st.subheader("🔍 Paso 1: Central de Deudores BCRA" + (" y Consulta Credixsa" if USA_CREDIXSA_AUTO else ""))

# ==========================================
# PASO 1: VALIDACIÓN PREVIA POR API BCRA (+ CREDIXSA AUTO)
# ==========================================
with st.form("form_bcra_previa"):
    col_dni1, col_dni2, col_dni3 = st.columns([2, 1, 1])
    with col_dni1:
        nombre_cliente_input = st.text_input(
            "Apellido y Nombre Completo del Cliente",
            placeholder="Ej: MENDEZ JUAN CARLOS",
            value=st.session_state.nombre_cliente or ""
        )
    with col_dni2:
        cuil_input = st.text_input(
            "CUIL del Cliente (11 dígitos)",
            placeholder="Ej: 27294758882",
            value=st.session_state.cuil_cliente or ""
        )
    with col_dni3:
        tipo_op_input = st.selectbox(
            "Tipo de Operación",
            ["Apertura", "Renovación"],
            index=0 if st.session_state.tipo_operacion == "Apertura" else 1
        )
        
    btn_consultar_bcra = st.form_submit_button("Consultar BCRA por API")

if btn_consultar_bcra:
    if not nombre_cliente_input.strip() or not cuil_input.strip():
        st.warning("Por favor, completa el nombre y el CUIL de 11 dígitos para realizar la consulta en el BCRA.")
    else:
        st.session_state.nombre_cliente = nombre_cliente_input.strip().upper()
        st.session_state.cuil_cliente = cuil_input.strip()
        st.session_state.tipo_operacion = tipo_op_input
        st.session_state.credixsa_resultado = None
        st.session_state.analisis_resultado = None
        
        with st.spinner("Consultando API oficial del Banco Central (BCRA)..."):
            resultado_bcra = consultar_bcra_api(st.session_state.cuil_cliente)
            st.session_state.bcra_resultado = resultado_bcra

        # Si BCRA es válido y no está rechazado, y Credixsa Auto está encendido, consultamos Credixsa
        if (
            USA_CREDIXSA_AUTO
            and resultado_bcra.get("valido")
            and not resultado_bcra.get("rechazado")
        ):
            with st.spinner("Consultando informe automático de Credixsa..."):
                st.session_state.credixsa_resultado = consultar_credixsa(
                    documento=st.session_state.cuil_cliente,
                    nombre=st.session_state.nombre_cliente,
                )

# Mostrar resultado del BCRA si ya fue consultado
if st.session_state.bcra_resultado:
    res_bcra = st.session_state.bcra_resultado
    
    if not res_bcra.get("valido"):
        st.error(f"❌ {res_bcra.get('mensaje')}")
    else:
        st.info(f"📋 **Titular BCRA:** {res_bcra.get('denominacion')} | **Estado:** {res_bcra.get('mensaje')}")
        
        items_bcra = res_bcra.get("items_tabla", [])
        if items_bcra:
            st.markdown("##### Detalle Central de Deudores BCRA")
            st.table(items_bcra)
        else:
            st.info("Sin deudas o entidades informantes registradas en el período actual.")
        
        # SI ESTÁ RECHAZADO POR EL BCRA (Ej: Situación 4 o 5)
        if res_bcra.get("rechazado"):
            st.error("🚨 **CRÉDITO RECHAZADO EN INSTANCIA BCRA:** El cliente registra antecedentes en situaciones críticas (Sit 4 o 5). No es necesario cargar más documentación.")
            
            if st.session_state.analisis_resultado is None:
                dictamen_rechazo = f"""1. Datos Identificatorios:
- Apellido y Nombre: {st.session_state.nombre_cliente}
- CUIL: {st.session_state.cuil_cliente}
- Tipo de Operación: {st.session_state.tipo_operacion}

5. Resolución Crediticia:
DICTAMEN: RECHAZADO
Fundamento Técnico: Rechazado de manera directa por la API del BCRA debido a registros en situación crediticia deficiente ({res_bcra.get('mensaje')})."""
                
                with st.spinner("Registrando rechazo en Google Sheets..."):
                    registrar_auditoria_sheet(
                        st.session_state.nombre_cliente,
                        st.session_state.tipo_operacion,
                        "API BCRA",
                        0.1,
                        dictamen_rechazo
                    )
                st.session_state.analisis_resultado = dictamen_rechazo
                st.success("📝 Rechazo registrado correctamente en la auditoría de Google Sheets.")

        # SI ESTÁ APTO PARA CONTINUAR (BCRA OK)
        else:
            st.success("✅ **BCRA Aprobado / Viable:** El cliente se encuentra en condiciones de continuar con el análisis.")

            # --- BLOQUE VISUAL CREDIXSA AUTOMÁTICO ---
            res_cx = st.session_state.credixsa_resultado
            credixsa_ok = bool(USA_CREDIXSA_AUTO and res_cx and res_cx.get("ok"))

            if USA_CREDIXSA_AUTO and res_cx:
                if credixsa_ok:
                    datos_cx = res_cx.get("datos", {})
                    dictamen_cx = datos_cx.get("resultado") or "Sin dictamen"
                    obs_cx = datos_cx.get("observaciones", [])
                    obs_str = " | ".join(obs_cx) if obs_cx else "Sin observaciones"

                    if dictamen_cx.lower() == "rojo":
                        st.warning(f"🟠 **Credixsa Automático — Resultado Política: {dictamen_cx}** | Observaciones: {obs_str}")
                    else:
                        st.info(f"🟢 **Credixsa Automático — Resultado Política: {dictamen_cx}** | Observaciones: {obs_str}")

                    with st.expander("Ver detalle completo del informe Credixsa obtenido automáticamente"):
                        st.text(res_cx.get("texto_para_ia", ""))
                else:
                    st.warning(
                        f"⚠️ **Credixsa Automático no disponible:** {res_cx.get('mensaje')} "
                        "Podés adjuntar el PDF de Credixsa manualmente abajo."
                    )

            st.markdown("---")
            if credixsa_ok:
                st.subheader("📂 Paso 2: Carga de Documentación Restante (Recibos y Veraz)")
            else:
                st.subheader("📂 Paso 2: Carga de Documentación Restante (Recibos, Veraz y Credixsa)")
            
            with st.form("form_legajo_completo"):
                if credixsa_ok:
                    col_a, col_b = st.columns(2)
                    col_c = None
                else:
                    col_a, col_b, col_c = st.columns(3)

                with col_a:
                    archivos_recibo = st.file_uploader(
                        "1. Recibo(s) de Sueldo / Haberes (PDF o Imagen)",
                        type=["pdf", "png", "jpg", "jpeg"],
                        accept_multiple_files=True,
                        help="Podés subir 1 o más archivos (ej. 1.ª y 2.ª quincena, o jubilación + pensión)."
                    )
                with col_b:
                    archivo_veraz = st.file_uploader("2. Informe Veraz (PDF)", type=["pdf"])

                archivo_credixsa = None
                if col_c is not None:
                    with col_c:
                        archivo_credixsa = st.file_uploader("3. Reporte Credixsa (PDF)", type=["pdf"])
                
                submitted_legajo = st.form_submit_button("Procesar Dictamen Integral con Gemini")

            if submitted_legajo:
                tiene_credixsa = credixsa_ok or bool(archivo_credixsa)
                if not (archivos_recibo or archivo_veraz or tiene_credixsa):
                    st.warning("Por favor, adjunta al menos la documentación correspondiente para el análisis analítico.")
                else:
                    with st.status("🚀 Ejecutando protocolo de análisis crediticio Silvercred...", expanded=True) as status:
                        paths_dict = {}
                        st.write("📥 Preparando archivos temporales...")
                        
                        if archivos_recibo:
                            paths_recibos = []
                            for idx, rec in enumerate(archivos_recibo, start=1):
                                suffix = os.path.splitext(rec.name)[1]
                                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                                    tmp.write(rec.getvalue())
                                    paths_recibos.append(tmp.name)
                            paths_dict['recibos'] = paths_recibos
                            st.write(f"📄 Se cargaron {len(paths_recibos)} comprobante(s) de ingresos.")

                        if archivo_veraz:
                            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                                tmp.write(archivo_veraz.getvalue())
                                paths_dict['veraz'] = tmp.name

                        texto_credixsa_ia = ""
                        if credixsa_ok:
                            texto_credixsa_ia = res_cx.get("texto_para_ia", "")
                            st.write("🔗 Incluyendo informe automático de Credixsa en el análisis...")
                        elif archivo_credixsa:
                            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                                tmp.write(archivo_credixsa.getvalue())
                                paths_dict['credixsa'] = tmp.name

                        st.write("🧠 Conectando con Gemini para procesamiento analítico optimizado...")
                        
                        res, mod, tiempo = analizar_credito_con_fallback(
                            GEMINI_API_KEY,
                            paths_dict,
                            st.session_state.tipo_operacion,
                            st.session_state.nombre_cliente,
                            informe_credixsa_texto=texto_credixsa_ia,
                        )
                        
                        st.session_state.analisis_resultado = res
                        st.session_state.modelo_usado = mod
                        st.session_state.tiempo_total = tiempo

                        st.write("📊 Registrando datos estructurados en Google Sheets (17 columnas)...")
                        registrar_auditoria_sheet(
                            st.session_state.nombre_cliente,
                            st.session_state.tipo_operacion,
                            st.session_state.modelo_usado,
                            st.session_state.tiempo_total,
                            st.session_state.analisis_resultado
                        )

                        # Limpieza segura de archivos temporales (soporta rutas individuales y listas)
                        for item in paths_dict.values():
                            rutas = item if isinstance(item, list) else [item]
                            for p in rutas:
                                if os.path.exists(p):
                                    try:
                                        os.unlink(p)
                                    except Exception:
                                        pass
                                    
                        status.update(label="✅ ¡Análisis completado y registrado en Sheets con éxito!", state="complete", expanded=False)

# Mostrar resultados si ya fueron generados por la IA
if st.session_state.analisis_resultado and not (st.session_state.bcra_resultado and st.session_state.bcra_resultado.get("rechazado")):
    st.success("¡Operación finalizada y registrada correctamente!")
    
    st.info(f"📊 **Información de Rendimiento e IA:** Modelo utilizado: **{st.session_state.modelo_usado}** | Tiempo: **{st.session_state.tiempo_total} segundos** | Procesado el: **{fecha_hora_actual}**")
    
    st.markdown("---")
    col_tit, col_btn = st.columns([3, 1])
    with col_tit:
        st.subheader(f"🤖 Dictamen Técnico de Riesgo Crediticio ({st.session_state.tipo_operacion})")
    with col_btn:
        st.download_button(
            label="📥 Descargar Dictamen (TXT)",
            data=st.session_state.analisis_resultado,
            file_name=f"Dictamen_{st.session_state.nombre_cliente.replace(', ', '_')}.txt",
            mime="text/plain"
        )
        
    st.markdown(st.session_state.analisis_resultado)
