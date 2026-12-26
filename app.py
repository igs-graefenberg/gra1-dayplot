import streamlit as st
from obspy.clients.fdsn import Client
from obspy import UTCDateTime
import datetime
import matplotlib.pyplot as plt

st.set_page_config(page_title="GRA1 Dayplot (3-Komponenten)", layout="wide")
st.title("Seismogramm Dayplot – Station GRA1 (HHZ, HHN, HHE)")

with st.form("dayplot_form"):
    selected_date = st.date_input(
        "Datum auswählen:",
        value=datetime.date.today() - datetime.timedelta(days=1)
    )
    submitted = st.form_submit_button("Senden")

if submitted:
    with st.spinner("Lade 3-Komponenten-Daten von der BGR und erstelle Dayplots..."):
        try:
            client = Client("BGR")
            t1 = UTCDateTime(f"{selected_date}T00:00:00")
            t2 = t1 + 86400

            st_all = client.get_waveforms("GR", "GRA1", "", "HH?", t1, t2)
            st_all.decimate(factor=5)
            
            channels = ["HHZ", "HHN", "HHE"]
            channel_names = {
                "HHZ": "Vertikal (HHZ)",
                "HHN": "Nord-Süd (HHN)",
                "HHE": "Ost-West (HHE)"
            }

            for ch in channels:
                st_ch = st_all.select(channel=ch)
                if len(st_ch) > 0:
                    st.subheader(channel_names[ch])
                    fig = st_ch.plot(type="dayplot", interval=60, show=False)
                    st.pyplot(fig)
                    plt.close(fig)
                else:
                    st.warning(f"Keine Daten für Kanal {ch} an diesem Tag verfügbar.")
                    
        except Exception as e:
            st.error(f"Für dieses Datum konnten keine Daten geladen werden. (Fehler: {e})")
