import streamlit as st
from obspy import read, UTCDateTime
import datetime
import matplotlib.pyplot as plt
import numpy as np
import urllib.request
import io
import traceback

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

def draw_clean_dayplot(data_24h, sampling_rate, title_str, scaling_mms):
    fig, ax = plt.subplots(figsize=(8.5, 6.5), dpi=180)
    samples_per_hour = int(3600 * sampling_rate)
    total_samples = 24 * samples_per_hour
    if len(data_24h) < total_samples:
        padded = np.zeros(total_samples, dtype=np.float64)
        padded[:len(data_24h)] = data_24h
        data_24h = padded
    else:
        data_24h = data_24h[:total_samples]

    time_mins = np.linspace(0, 60, samples_per_hour, endpoint=False)

    for hour in range(24):
        start_idx = hour * samples_per_hour
        end_idx = start_idx + samples_per_hour
        segment = data_24h[start_idx:end_idx]
        normalized = np.clip(segment / scaling_mms, -24.0, 24.0)
        ax.plot(time_mins, hour - normalized, color="black", linewidth=0.25)

    ax.set_ylim(23.8, -0.8)
    ax.set_xlim(0, 60)
    ax.set_yticks(range(24))
    ax.set_yticklabels([f"{h:02d}:00" for h in range(24)], fontsize=8)
    ax.set_xticks([0, 10, 20, 30, 40, 50, 60])
    ax.set_xticklabels(["0.0", "10.0", "20.0", "30.0", "40.0", "50.0", "60.0 min"], fontsize=8)
    ax.set_xticks(range(0, 61, 2), minor=True)
    ax.tick_params(axis="x", which="minor", length=3, color="black")
    ax.grid(axis="x", linestyle=":", color="gray", alpha=0.4)
    ax.set_title(title_str, fontsize=9, loc="left", pad=8)
    plt.tight_layout()
    return fig

if submitted:
    with st.spinner("Lade MiniSEED-Daten direkt vom BGR-Server und berechne WWSSN_SP-Simulation... (Dauer ca. 1 Minute)"):
        try:
            t1 = UTCDateTime(f"{selected_date}T00:00:00")
            t2 = t1 + 86400

            host = "https://" + "eida.bgr.de"
            endpoint = "/fdsnws/dataselect/1/query?"
            params = (
                f"net=GR&sta=GRA1&loc=*&cha=HH?&"
                f"starttime={t1.strftime('%Y-%m-%dT%H:%M:%S')}&"
                f"endtime={t2.strftime('%Y-%m-%dT%H:%M:%S')}&nodata=404"
            )
            full_url = host + endpoint + params
            
            req = urllib.request.urlopen(full_url, timeout=30)
            mseed_bytes = req.read()
            st_all = read(io.BytesIO(mseed_bytes))

            st_all.merge(method=1, fill_value=0)
            for tr in st_all:
                tr.stats.location = ""
                if isinstance(tr.data, np.ma.MaskedArray):
                    tr.data = tr.data.filled(0.0)
                tr.data = np.asarray(tr.data, dtype=np.float64)

            st_all.detrend("demean")
            st_all.detrend("linear")
            st_all.taper(0.001)
            
            # Auf 20 Hz herunterrechnen (entspricht exakt den alten BH-Daten)
            for tr in st_all:
                if tr.stats.sampling_rate >= 100:
                    tr.decimate(factor=5, no_filter=True)

            # 1. Echte Bodengeschwindigkeit in mm/s berechnen (für den Tagesmaximalwert)
            # und für den Plot die originale WWSSN_SP-Seismometer-Kennlinie simulieren
            paz_wwssn_sp = {
                "poles": [
                    -3.725 + 6.220j,
                    -3.725 - 6.220j,
                    -5.612 + 0.0j,
                    -13.24 + 0.0j,
                    -21.08 + 0.0j
                ],
                "zeros": [0j, 0j, 0j],
                "gain": 1.0,
                "sensitivity": 1.0
            }

            # Offizielle Empfindlichkeit (Sensitivity) direkt vom BGR-Server abrufen
            sensitivity = 6.29e8  # Fallback
            try:
                sta_url = (
                    f"https://bgr.de?"
                    f"net=GR&sta=GRA1&cha=HHZ&starttime={t1.strftime('%Y-%m-%dT%H:%M:%S')}&"
                    f"endtime={t2.strftime('%Y-%m-%dT%H:%M:%S')}&level=channel&format=text"
                )
                sta_text = urllib.request.urlopen(sta_url, timeout=15).read().decode("utf-8")
                for line in sta_text.splitlines():
                    if line.startswith("GR|GRA1"):
                        parts = line.split("|")
                        if len(parts) > 11 and parts[11]:
                            sensitivity = float(parts[11])
                            break
            except Exception:
                pass

            # Stream für die physikalische mm/s-Messung (breitbandig 0.1 - 8.0 Hz wie beim BGR-Maximalwert)
            st_vel = st_all.copy()
            st_vel.filter("bandpass", freqmin=0.1, freqmax=8.0, corners=4, zerophase=True)
            for tr in st_vel:
                tr.data = (tr.data / sensitivity) * 1000.0

            # Stream für die originale WWSSN_SP-Darstellung
            st_plot = st_all.copy()
            st_plot.simulate(paz_remove=None, paz_simulate=paz_wwssn_sp, pre_filt=(0.2, 0.4, 8.0, 9.5))
            for tr in st_plot:
                tr.data = (tr.data / sensitivity) * 1000.0
            
            # Skalierung abgestimmt auf das linke Originalbild (07.08.2025)
            zoom = 10
            scaling = 0.00014 / zoom
            bgr_date_str = selected_date.strftime("%d-%b-%Y").upper()

            channels = ["HHZ", "HHN", "HHE"]
            channel_names = {
                "HHZ": "Vertikal (HHZ)",
                "HHN": "Nord-Süd (HHN)",
                "HHE": "Ost-West (HHE)"
            }

            for ch in channels:
                st_ch_plot = st_plot.select(channel=ch)
                st_ch_vel = st_vel.select(channel=ch)
                if len(st_ch_plot) > 0:
                    st_ch_plot.trim(starttime=t1, endtime=t2, pad=True, fill_value=0.0)
                    st_ch_vel.trim(starttime=t1, endtime=t2, pad=True, fill_value=0.0)
                    
                    tr_plot = st_ch_plot[0]
                    tr_vel = st_ch_vel[0]
                    
                    data_plot = tr_plot.data.filled(0.0) if isinstance(tr_plot.data, np.ma.MaskedArray) else np.asarray(tr_plot.data, dtype=np.float64)
                    data_vel = tr_vel.data.filled(0.0) if isinstance(tr_vel.data, np.ma.MaskedArray) else np.asarray(tr_vel.data, dtype=np.float64)
                    
                    max_vel_mms = float(np.max(np.abs(data_vel)))
                    st.markdown(f"**{channel_names[ch]}** — Tagesmaximalwert (0,1–8,0 Hz): **`{max_vel_mms:.6f} mm/s`**")
                    
                    bgr_title = f"GRA1 {ch}   {bgr_date_str}   FILTER GRSN_D+G_WWSSN_SP   ZOOM {zoom}   MAX: {max_vel_mms:.5f} mm/s"
                    fig = draw_clean_dayplot(data_plot, tr_plot.stats.sampling_rate, bgr_title, scaling)
                    st.pyplot(fig, use_container_width=False)
                    plt.close(fig)
                else:
                    st.warning(f"Keine Daten für Kanal {ch} an diesem Tag verfügbar.")
                    
        except urllib.error.HTTPError as he:
            if he.code == 204 or he.code == 404:
                st.warning("Für dieses Datum liegen im BGR-Archiv noch keine Daten vor.")
            else:
                st.error(f"HTTP-Fehler beim Abruf vom BGR-Server: {he.code}")
        except Exception as e:
            st.error(f"Fehler bei der Verarbeitung: {e}")
            st.code(traceback.format_exc())

# --- Fußzeile: Datenquelle & Impressum ---
st.divider()
st.caption(
    "**Datenquelle:** Seismologische Rohdaten (Netzwerk GR, Station GRA1 – Gräfenberg-Array) "
    "bereitgestellt über den FDSN-Webservice der [Bundesanstalt für Geowissenschaften und Rohstoffe (BGR)]"
    "(https://bund.de). Darstellung und WWSSN_SP-Simulation erfolgen automatisiert "
    "ohne Gewähr auf Vollständigkeit oder Echtzeitverfügbarkeit."
)

with st.expander("Impressum & Kontakt"):
    st.markdown("""
    **Angaben gemäß § 5 DDG:**<br>
    *Jochen Gundelfinger / IGS Gräfenberg*<br>
    *Bahnhofstr. 30*<br>
    *91322 Gräfenberg*<br><br>
    **Kontakt:**<br>
    E-Mail: *graefenberg-info@web.de*<br><br>
    **Haftungsausschluss:**<br>
    Diese Web-Anwendung dient ausschließlich zu Informations- und Demonstrationszwecken. 
    Für amtliche Erdbebeninformationen wenden Sie sich bitte direkt an den [Erdbebendienst der BGR](https://bund.de).
    """, unsafe_allow_html=True)
