import hmac

import streamlit as st
from google import genai
from google.genai import types

MODELLO = "gemini-3.8-flash"
CARATTERE = (
    "Sei Jarvis, l'assistente personale dell'utente. Rispondi in italiano, "
    "con tono cortese, brillante e conciso. Se non sai qualcosa, dillo. "
    "Per ora non puoi cercare online né ricordare le conversazioni passate."
)

st.set_page_config(page_title="Jarvis", page_icon="🔵")

st.markdown(
    """
    <style>
    .nucleo {width:96px; height:96px; margin:0 auto 8px; border-radius:50%;
        border:3px solid #5fd4ff;
        background:radial-gradient(circle, #e8fbff 0 18%, #2bb8f0 35%, transparent 70%);
        box-shadow:0 0 30px #2bb8f0, inset 0 0 18px #2bb8f0;}
    h1 {text-align:center; letter-spacing:.3em;}
    </style>
    <div class="nucleo"></div>
    """,
    unsafe_allow_html=True,
)
st.title("JARVIS")

# Porta d'ingresso: senza password nessuno usa la tua chiave
if not st.session_state.get("dentro"):
    password = st.text_input("Password", type="password")
    if password:
        if hmac.compare_digest(password.encode(), st.secrets["APP_PASSWORD"].encode()):
            st.session_state.dentro = True
            st.rerun()
        else:
            st.error("Password errata. Riprova.")
    st.stop()

if "messaggi" not in st.session_state:
    st.session_state.messaggi = []

for m in st.session_state.messaggi:
    with st.chat_message(m["ruolo"]):
        st.markdown(m["testo"])

domanda = st.chat_input("Scrivi a Jarvis")
if domanda:
    with st.chat_message("user"):
        st.markdown(domanda)

    storia = st.session_state.messaggi[-20:] + [{"ruolo": "user", "testo": domanda}]
    contenuti = [
        types.Content(
            role="user" if m["ruolo"] == "user" else "model",
            parts=[types.Part.from_text(text=m["testo"])],
        )
        for m in storia
    ]

    with st.chat_message("assistant"):
        try:
            with st.spinner("Sto elaborando..."):
                client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                risposta = client.models.generate_content(
                    model=MODELLO,
                    contents=contenuti,
                    config=types.GenerateContentConfig(system_instruction=CARATTERE),
                )
            testo = risposta.text or "Non ho una risposta. Prova a riformulare."
            st.markdown(testo)
            st.session_state.messaggi += [
                {"ruolo": "user", "testo": domanda},
                {"ruolo": "assistant", "testo": testo},
            ]
        except Exception as errore:
            st.error(f"Il cervello non risponde. Copia questo messaggio a chi ti aiuta: {errore}")
