import streamlit as st
from obspy.clients.fdsn import Client
from obspy import UTCDateTime
import datetime
import matplotlib.pyplot as plt
import numpy as np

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
    with st.spinner("Lade Daten und Kalibrierung von der BGR und erstelle Dayplots..."):
        try:
            client = Client("BGR")
            t1 = UTCDateTime(f"{selected_date}T00:00:00")
            t2 = t1 + 86400

            # Abruf der Wellenformen INKLUSIVE Stations-Kalibrierungsdaten (attach_response=True)
            st_all = client.get_waveforms("GR", "GRA1", "", "HH?", t1, t2, attach_response=True)
            
            # Trend entfernen & verjüngen (Taper)
            st_all.detrend("demean")
            st_all.detrend("linear")
            st_all.taper(0.001)

            # Instrumenten-Antwort entfernen -> Umrechnung von Counts in Bodengeschwindigkeit (m/s)
            # pre_filt schützt vor Rauschverstärkung bei extrem tiefen/hohen Frequenzen
            st_all.remove_response(
                output="VEL",
                pre_filt=(0.05, 0.1, 30.0, 45.0),
                water_level=60
            )
            
            # Kurzperiodischer Filter wie beim BGR-Original (0.7 - 2.0 Hz)
            st_all.filter("bandpass", freqmin=0.7, freqmax=2.0, corners=4, zerophase=True)
            
            # Auf 20 Hz herunterrechnen & von m/s in mm/s umrechnen (* 1000)
            st_all.decimate(factor=5)
            for tr in st_all:
                tr.data = tr.data * 1000.0
            
            # Skalierung für ZOOM 10 in mm/s (entspricht ca. 0.0005 mm/s pro Zeile)
            zoom = 10
            scaling = 0.005 / zoom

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
                    # Maximalen absoluten Ausschlag des Tages über alle Teilabschnitte (Traces) ermitteln
                    max_vel_mms = max(np.max(np.abs(tr.data)) for tr in st_ch)
                    
                    # Ausgabe von Kanalname und Maximalwert
                    st.markdown(f"**{channel_names[ch]}** — Tagesmaximalwert (0,7–2,0 Hz): **`{max_vel_mms:.6f} mm/s`**")
                    
                    bgr_title = f"GRA1 {ch}   {bgr_date_str}   FILTER GRSN_D+G_WWSSN_SP   ZOOM {zoom}   MAX: {max_vel_mms:.5f} mm/s"
                    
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
                        ax.title.set_fontsize(9.5)
                        ax.xaxis.label.set_fontsize(9)
                        ax.tick_params(axis="both", which="major", labelsize=8)

                    st.pyplot(fig, use_container_width=False)
                    plt.close(fig)
                else:
                    st.warning(f"Keine Daten für Kanal {ch} an diesem Tag verfügbar.")
                    
        except Exception as e:
            st.error(f"Für dieses Datum konnten keine Daten geladen werden. (Fehler: {e})")
