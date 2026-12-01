import streamlit as st
from credixsa_service import consultar_credixsa, credixsa_activo

st.set_page_config(page_title="Prueba Web Service Credixsa", layout="wide")
st.title("Prueba de conexión - Web Service Credixsa")

st.info(f"Estado del interruptor en Secrets: **{'ACTIVO' if credixsa_activo() else 'APAGADO'}**")

with st.form("form_test_credixsa"):
    col1, col2 = st.columns(2)
    with col1:
        doc = st.text_input("DNI o CUIL (usar uno consultado en los últimos 30 días)")
    with col2:
        nombre = st.text_input("Apellido y Nombre (obligatorio si ingresás DNI)", placeholder="PEREZ JUAN CARLOS")
    submitted = st.form_submit_button("Consultar Credixsa")

if submitted:
    with st.spinner("Consultando Web Service de Credixsa..."):
        res = consultar_credixsa(documento=doc, nombre=nombre)

    if res["ok"]:
        st.success(res["mensaje"])
        datos = res["datos"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Resultado Política", datos["resultado"] or "Vacío")
        c2.metric("Existencia / Nombre", f"{datos['existencia_validada']} / {datos['nombre_validado']}")
        c3.metric("Total columnas recibidas", datos["total_campos"])

        st.subheader("Observaciones")
        st.write(datos["observaciones"] or "Sin observaciones")

        st.subheader("Texto listo para enviar al Agente IA")
        st.text_area("Salida formateada", res["texto_para_ia"], height=320)

        with st.expander("Ver JSON parseado y respuesta cruda"):
            st.json(datos)
    else:
        st.error(res["mensaje"])
        if res.get("datos"):
            st.json(res["datos"])
