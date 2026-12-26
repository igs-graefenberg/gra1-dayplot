import streamlit as st
from obspy.clients.fdsn import Client
from obspy import UTCDateTime
import datetime
import matplotlib.pyplot as plt

st.set_page_config(page_title="GRA1 Dayplot (3-Komponenten)", layout="centered")

st.markdown("""
    <style>
    html, body, [class*="css"] {
        font-size: 16px;
    }
    </style>
    """, unsafe_allow_html=True)

st.subheader("Seismogramm Dayplot – Station GRA1 (HHZ, HHN, HHE)")
st.caption("Hinweis: Alle Zeitangaben auf den Achsen sind in UTC (Weltzeit: MEZ − 1 Std. / MESZ − 2 Std.).")

with st.form("dayplot_form"):
    selected_date = st.date_input(
        "Datum auswählen (UTC):",
        value=datetime.date.today() - datetime.timedelta(days=1)
    )
    submitted = st.form_submit_button("Senden")

if submitted:
    with st.spinner("Lade Daten von der BGR und erstelle Dayplots..."):
        try:
            client = Client("BGR")
            t1 = UTCDateTime(f"{selected_date}T00:00:00")
            t2 = t1 + 86400

            st_all = client.get_waveforms("GR", "GRA1", "", "HH?", t1, t2)
            
            # Filterung wie beim BGR-Original (WWSSN-SP)
            st_all.detrend("demean")
            st_all.detrend("linear")
            st_all.taper(0.001)
            st_all.filter("bandpass", freqmin=0.7, freqmax=2.0, corners=4, zerophase=True)
            st_all.decimate(factor=5)
            
            # Fester Zoom 10 (5000 / 10 = 500 Counts Skalierung)
            zoom = 10
            scaling = 5000 / zoom

            # Datum im BGR-Stil formatieren (z. B. 26-DEC-2026)
            bgr_date_str = selected_date.strftime("%d-%b-%Y").upper()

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
                    
                    # Titelzeile im Stil des alten BGR-Systems generieren
                    bgr_title = f"GRA1 {ch}   {bgr_date_str}   FILTER GRSN_D+G_WWSSN_SP   ZOOM {zoom}   (ZEIT IN UTC)"
                    
                    fig = st_ch.plot(
                        type="dayplot",
                        interval=60,
                        title=bgr_title,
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
                    
                    for ax in fig.axes:
                        ax.title.set_fontsize(10)
                        ax.xaxis.label.set_fontsize(9)
                        ax.tick_params(axis="both", which="major", labelsize=8)

                    st.pyplot(fig, use_container_width=False)
                    plt.close(fig)
                else:
                    st.warning(f"Keine Daten für Kanal {ch} an diesem Tag verfügbar.")
                    
        except Exception as e:
            st.error(f"Für dieses Datum konnten keine Daten geladen werden. (Fehler: {e})")
