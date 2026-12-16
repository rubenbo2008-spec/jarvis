import hmac

import streamlit as st
from google import genai
from google.genai import types
from supabase import create_client

# Se il primo è sovraccarico, Jarvis prova i successivi
MODELLI = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
CARATTERE = (
    "Sei Jarvis, l'assistente personale dell'utente. Rispondi in italiano, "
    "con tono cortese, brillante e conciso. Se non sai qualcosa, dillo. "
    "Per ora non puoi cercare online. Hai una memoria: vedi i messaggi recenti "
    "e, se l'utente inizia un messaggio con 'ricorda', viene salvato per sempre."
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

# Memoria: un archivio su Supabase
archivio, ricordi = None, []
if "SUPABASE_URL" in st.secrets and "SUPABASE_KEY" in st.secrets:
    try:
        archivio = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

        def leggi(tipi, quanti):
            righe = (
                archivio.table("memoria").select("ruolo,testo")
                .in_("ruolo", tipi).order("id", desc=True).limit(quanti).execute()
            ).data
            return righe[::-1]

        ricordi = leggi(["ricordo"], 200)
        if "messaggi" not in st.session_state:
            st.session_state.messaggi = leggi(["user", "assistant"], 20)
    except Exception as errore:
        archivio = None
        st.warning(f"La memoria non risponde: {errore}")
else:
    st.caption("Memoria non ancora collegata")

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
                configurazione = types.GenerateContentConfig(
                    system_instruction=CARATTERE
                    + "\nCose da ricordare:\n"
                    + "\n".join(r["testo"] for r in ricordi)
                )
                for modello in MODELLI:
                    try:
                        risposta = client.models.generate_content(
                            model=modello, contents=contenuti, config=configurazione
                        )
                        break
                    except Exception as errore:
                        occupato = getattr(errore, "code", None) in (429, 500, 503)
                        if not occupato or modello == MODELLI[-1]:
                            raise
            testo = risposta.text or "Non ho una risposta. Prova a riformulare."
            st.markdown(testo)
            st.session_state.messaggi += [
                {"ruolo": "user", "testo": domanda},
                {"ruolo": "assistant", "testo": testo},
            ]
            nuove = st.session_state.messaggi[-2:]
            if domanda.lower().startswith("ricorda"):
                nuove = nuove + [{"ruolo": "ricordo", "testo": domanda}]
            if archivio:
                archivio.table("memoria").insert(nuove).execute()
        except Exception as errore:
            st.error(f"Qualcosa non ha funzionato. Copia questo messaggio a chi ti aiuta: {errore}")
