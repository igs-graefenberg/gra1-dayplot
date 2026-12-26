import streamlit as st
from obspy.clients.fdsn import Client
from obspy import UTCDateTime
import datetime
import matplotlib.pyplot as plt

st.set_page_config(page_title="GRA1 Dayplot (3-Komponenten)", layout="wide")
st.title("Seismogramm Dayplot – Station GRA1 (HHZ, HHN, HHE)")

with st.form("dayplot_form"):
    col1, col2 = st.columns([2, 1])
    with col1:
        selected_date = st.date_input(
            "Datum auswählen:",
            value=datetime.date.today() - datetime.timedelta(days=1)
        )
    with col2:
        zoom = st.slider("Vergrößerung (Zoom):", min_value=1, max_value=20, value=5)
    submitted = st.form_submit_button("Senden")

if submitted:
    with st.spinner("Lade Daten von der BGR, filtere Rauschen und erstelle Dayplots..."):
        try:
            client = Client("BGR")
            t1 = UTCDateTime(f"{selected_date}T00:00:00")
            t2 = t1 + 86400

            # Abruf aller drei Kanäle (HHZ, HHN, HHE)
            st_all = client.get_waveforms("GR", "GRA1", "", "HH?", t1, t2)
            
            # 1. Trend entfernen & Bandpassfilter (entspricht dem kurzperiodischen WWSSN-SP-Filter der BGR)
            st_all.detrend("demean")
            st_all.detrend("linear")
            st_all.taper(0.001)
            st_all.filter("bandpass", freqmin=0.7, freqmax=2.0, corners=4, zerophase=True)
            
            # 2. Auf 20 Hz herunterrechnen
            st_all.decimate(factor=5)
            
            # 3. Skalierung an den gewählten Zoom anpassen
            # Basiswert für gefilterte GRA1-Daten liegt bei ca. 5000 Counts
            scaling = 5000 / zoom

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
                    fig = st_ch.plot(
                        type="dayplot",
                        interval=60,
                        color=["black"],                 # Alle Linien dünn & schwarz wie beim Original
                        linewidth=0.35,                  # Feine Strichstärke
                        vertical_scaling_range=scaling,  # Verhindert das Überlappen der Zeilen
                        one_tick_per_line=True,          # Zeigt jede volle Stunde (00:00, 01:00...) an
                        right_vertical_labels=False,     # Entfernt doppelte Beschriftung rechts
                        show_y_UTC_label=False,          # Mehr Platz für die Grafik
                        size=(1400, 900),                # Höheres Format für größere Zeilenabstände
                        dpi=150,
                        show=False
                    )
                    st.pyplot(fig)
                    plt.close(fig)
                else:
                    st.warning(f"Keine Daten für Kanal {ch} an diesem Tag verfügbar.")
                    
        except Exception as e:
            st.error(f"Für dieses Datum konnten keine Daten geladen werden. (Fehler: {e})")
