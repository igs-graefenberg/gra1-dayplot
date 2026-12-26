import streamlit as st
from obspy.clients.fdsn import Client
from obspy import UTCDateTime
import datetime
import matplotlib.pyplot as plt

# "centered" verhindert, dass die Grafik auf riesige Monitorbreiten aufgeblasen wird
st.set_page_config(page_title="GRA1 Dayplot (3-Komponenten)", layout="centered")

# Schriftgröße der gesamten Eingabemaske leicht vergrößern, damit sie zur Grafik passt
st.markdown("""
    <style>
    html, body, [class*="css"] {
        font-size: 16px;
    }
    </style>
    """, unsafe_allow_html=True)

st.subheader("Seismogramm Dayplot – Station GRA1 (HHZ, HHN, HHE)")

with st.form("dayplot_form"):
    col1, col2 = st.columns([1, 1])
    with col1:
        selected_date = st.date_input(
            "Datum auswählen:",
            value=datetime.date.today() - datetime.timedelta(days=1)
        )
    with col2:
        zoom = st.slider("Vergrößerung (Zoom):", min_value=1, max_value=20, value=5)
    submitted = st.form_submit_button("Senden")

if submitted:
    with st.spinner("Lade Daten von der BGR und erstelle Dayplots..."):
        try:
            client = Client("BGR")
            t1 = UTCDateTime(f"{selected_date}T00:00:00")
            t2 = t1 + 86400

            st_all = client.get_waveforms("GR", "GRA1", "", "HH?", t1, t2)
            
            # Filterung wie beim BGR-Original
            st_all.detrend("demean")
            st_all.detrend("linear")
            st_all.taper(0.001)
            st_all.filter("bandpass", freqmin=0.7, freqmax=2.0, corners=4, zerophase=True)
            st_all.decimate(factor=5)
            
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
                    st.markdown(f"**{channel_names[ch]}**")
                    
                    # Kompakte Grafikgröße mit passender, normaler Schriftgröße (9 pt)
                    fig = st_ch.plot(
                        type="dayplot",
                        interval=60,
                        color=["black"],
                        linewidth=0.45,
                        vertical_scaling_range=scaling,
                        one_tick_per_line=True,
                        right_vertical_labels=False,
                        show_y_UTC_label=False,
                        size=(800, 620),
                        dpi=120,
                        show=False
                    )
                    
                    # Dezente, einheitliche Schriftgröße in der Grafik
                    for ax in fig.axes:
                        ax.title.set_fontsize(10)
                        ax.xaxis.label.set_fontsize(9)
                        ax.tick_params(axis="both", which="major", labelsize=8)

                    # Feste Breite statt Strecken auf den ganzen Bildschirm
                    st.pyplot(fig, use_container_width=False)
                    plt.close(fig)
                else:
                    st.warning(f"Keine Daten für Kanal {ch} an diesem Tag verfügbar.")
                    
        except Exception as e:
            st.error(f"Für dieses Datum konnten keine Daten geladen werden. (Fehler: {e})")
