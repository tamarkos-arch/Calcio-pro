import streamlit as st
import pandas as pd
import numpy as np
import requests
import math
from datetime import datetime, timedelta
from itertools import combinations

st.set_page_config(page_title="Pronostici Pro AI", page_icon="⚽", layout="wide")

LEGHE = {
    "Serie A": "ita.1",
    "Serie B": "ita.2",
    "Premier League": "eng.1",
    "La Liga": "esp.1",
    "Bundesliga": "ger.1",
    "Ligue 1": "fra.1",
    "Eredivisie": "ned.1",
    "Champions League": "uefa.champions",
    "Europa League": "uefa.europa",
    "Conference League": "uefa.europa.conf"
}

HEADERS = {"User-Agent": "Mozilla/5.0"}
P = chr(46)
HOST = f"site{P}api{P}espn{P}com"
BASE_SITE = f"https://{HOST}/apis/site/v2/sports/soccer"
BASE_API = f"https://{HOST}/apis/v2/sports/soccer"

@st.cache_data(ttl=1800)
def get_standings(slug):
    url = f"{BASE_API}/{slug}/standings"
    stats = {}
    try:
        r = requests.get(url, headers=HEADERS, timeout=8)
        if r.status_code == 200:
            for child in r.json().get("children", list()):
                for entry in child.get("standings", {}).get("entries", list()):
                    name = entry["team"]["displayName"]
                    s_map = {s["name"]: s.get("value", 0) for s in entry.get("stats", list())}
                    gp = max(1, s_map.get("gamesPlayed", 1))
                    gf = s_map.get("pointsFor", gp * 1.3)
                    ga = s_map.get("pointsAgainst", gp * 1.2)
                    stats[name] = {"gf": gf / gp, "ga": ga / gp}
    except Exception:
        pass
    return stats

@st.cache_data(ttl=1800)
def get_scorers(slug, team_id):
    url = f"{BASE_SITE}/{slug}/teams/{team_id}/roster"
    names = list()
    try:
        r = requests.get(url, headers=HEADERS, timeout=6)
        if r.status_code == 200:
            for a in r.json().get("athletes", list()):
                pos = a.get("position", {}).get("name", "")
                if any(k in pos.lower() for k in ["forward", "striker", "midfielder"]):
                    names.append(a.get("displayName", ""))
    except Exception:
        pass
    return names[:3]

@st.cache_data(ttl=900)
def fetch_all_matches(selected_names, start_d, end_d):
    matches = list()
    curr = start_d
    dates_list = list()
    while curr <= end_d:
        dates_list.append(curr.strftime("%Y%m%d"))
        curr += timedelta(days=1)

    for lega_nome in selected_names:
        slug = LEGHE[lega_nome]
        standings = get_standings(slug)
        for d_str in dates_list:
            url = f"{BASE_SITE}/{slug}/scoreboard?dates={d_str}"
            try:
                r = requests.get(url, headers=HEADERS, timeout=8)
                if r.status_code != 200:
                    continue
                for ev in r.json().get("events", list()):
                    comp = ev["competitions"][0]
                    c0, c1 = comp["competitors"][0], comp["competitors"][1]
                    c_home = c0 if c0["homeAway"] == "home" else c1
                    c_away = c1 if c0["homeAway"] == "home" else c0
                    h_name, a_name = c_home["team"]["displayName"], c_away["team"]["displayName"]
                    h_id, a_id = c_home["team"]["id"], c_away["team"]["id"]

                    hs = standings.get(h_name, {"gf": 1.35, "ga": 1.15})
                    as_ = standings.get(a_name, {"gf": 1.15, "ga": 1.35})

                    lh = max(0.35, min(3.5, (hs["gf"] * 1.12 + as_["ga"]) / 2))
                    la = max(0.30, min(3.2, (as_["gf"] * 0.92 + hs["ga"]) / 2))

                    mat = np.zeros((6, 6))
                    for i in range(6):
                        for j in range(6):
                            mat[i, j] = ((math.exp(-lh) * (lh ** i)) / math.factorial(i)) * ((math.exp(-la) * (la ** j)) / math.factorial(j))
                    mat /= np.sum(mat)

                    p1 = float(np.sum(np.tril(mat, -1)))
                    px = float(np.sum(np.diag(mat)))
                    p2 = float(np.sum(np.triu(mat, 1)))
                    p_under = sum(mat[i, j] for i in range(6) for j in range(6) if i + j <= 2)
                    p_over = 1.0 - p_under
                    p_gg = sum(mat[i, j] for i in range(1, 6) for j in range(1, 6))
                    p_ng = 1.0 - p_gg

                    mercati = {
                        "Segno 1 (Casa)": p1,
                        "Segno X (Pareggio)": px,
                        "Segno 2 (Trasferta)": p2,
                        "Over 2.5 Gol": p_over,
                        "Under 2.5 Gol": p_under,
                        "Gol (Entrambe Segnano)": p_gg,
                        "NoGol": p_ng
                    }
                    if p1 >= 0.50:
                        mercati["Doppia Chance 1X"] = (p1 + px) * 0.85
                    if p2 >= 0.50:
                        mercati["Doppia Chance X2"] = (px + p2) * 0.85

                    best_key = max(mercati, key=mercati.get)
                    real_prob = {
                        "Segno 1 (Casa)": p1, "Segno X (Pareggio)": px, "Segno 2 (Trasferta)": p2,
                        "Doppia Chance 1X": p1 + px, "Doppia Chance X2": px + p2,
                        "Over 2.5 Gol": p_over, "Under 2.5 Gol": p_under,
                        "Gol (Entrambe Segnano)": p_gg, "NoGol": p_ng
                    }[best_key]

                    esatti = sorted([(f"{i}-{j}", float(mat[i, j])) for i in range(5) for j in range(5)], key=lambda x: x[1], reverse=True)
                    dt_obj = datetime.strptime(ev["date"][:16], "%Y-%m-%dT%H:%M")
                    matches.append({
                        "Lega": lega_nome, "Slug": slug, "Data": dt_obj.strftime("%d/%m %H:%M"),
                        "Partita": f"{h_name} - {a_name}", "Casa": h_name, "Trasferta": a_name,
                        "h_id": h_id, "a_id": a_id, "lh": lh, "la": la, "px": px,
                        "Best_Giocata": best_key, "Best_Prob": real_prob,
                        "Quota": round(1 / max(0.05, real_prob), 2), "Top_Esatti": esatti[:3]
                    })
            except Exception:
                continue
    return matches

st.title("⚽ Pronostici & Sistemi Automatici")
with st.sidebar:
    tutte = st.checkbox("Seleziona Tutte le Competizioni", value=True)
    scelte = list(LEGHE.keys()) if tutte else st.multiselect("Scegli Leghe/Coppe", list(LEGHE.keys()), default=["Serie A", "Premier League"])
    oggi = datetime.now().date()
    d_range = st.date_input("Intervallo Date", value=(oggi, oggi + timedelta(days=5)), max_value=oggi + timedelta(days=30))
    avvia = st.button("Analizza Automaticamente", type="primary", use_container_width=True)

d_start, d_end = d_range if isinstance(d_range, tuple) and len(d_range) == 2 else (oggi, oggi)
if "dati_partite" not in st.session_state or avvia:
    with st.spinner("Scarico partite reali, classifiche e calcolo probabilità..."):
        st.session_state["dati_partite"] = fetch_all_matches(scelte, d_start, d_end)

partite = st.session_state.get("dati_partite", list())
if not partite:
    st.warning("Nessuna partita ufficiale trovata nelle date selezionate. Prova ad ampliare l'intervallo di date nel menu.")
    st.stop()

t1, t2, t3, t4 = st.tabs(["📋 Giocate Chiare", "🔥 Multipla & Doppie", "🎯 Sistemi Completi", "👟 Top 6 Marcatori"])
with t1:
    st.subheader(f"Partite Analizzate ({len(partite)})")
    for p in partite:
        with st.container(border=True):
            c1, c2 = st.columns([3, 2])
            c1.markdown(f"**{p['Partita']}**\n\n{p['Lega']} • {p['Data']}")
            c2.markdown(f"**CONSIGLIO: {p['Best_Giocata']}**\n\nProbabilità: **{p['Best_Prob']:.1%}** | Quota equa: **@{p['Quota']}**")

with t2:
    st.subheader("Migliore Multipla (Tutte le Leghe Insieme)")
    top_mult = sorted(partite, key=lambda x: x["Best_Prob"], reverse=True)[:5]
    q_tot, p_tot = 1.0, 1.0
    for m in top_mult:
        q_tot *= m["Quota"]
        p_tot *= m["Best_Prob"]
        st.write(f"- **{m['Partita']}** ({m['Lega']}) → **{m['Best_Giocata']}** ({m['Best_Prob']:.1%} @ {m['Quota']})")
    st.success(f"Probabilità stimata Multipla: **{p_tot:.1%}** | Quota Totale stimata: **@{q_tot:.2f}**")
    st.divider()
    st.subheader("Migliore Multipla per Singola Lega")
    lega_sel = st.selectbox("Filtra per Competizione", sorted(list(set(p["Lega"] for p in partite))))
    for m in sorted([p for p in partite if p["Lega"] == lega_sel], key=lambda x: x["Best_Prob"], reverse=True)[:4]:
        st.write(f"- **{m['Partita']}** → **{m['Best_Giocata']}** ({m['Best_Prob']:.1%} @ {m['Quota']})")
    st.divider()
    st.subheader("Migliori Singole da Giocare in Doppia (2 partite abbinate)")
    top4 = sorted(partite, key=lambda x: x["Best_Prob"], reverse=True)[:4]
    for a, b in list(combinations(top4, 2))[:3]:
        st.info(f"**Doppia:** {a['Partita']} (**{a['Best_Giocata']}**) + {b['Partita']} (**{b['Best_Giocata']}**) → Probabilità: **{(a['Best_Prob']*b['Best_Prob']):.1%}** | Quota Doppia: **@{round(a['Quota']*b['Quota'], 2)}**")

with t3:
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        st.markdown("### ⚖️ Le 3 X più probabili")
        for x in sorted(partite, key=lambda k: k["px"], reverse=True)[:3]:
            st.write(f"- **{x['Partita']}** ({x['Lega']}) → **X al {x['px']:.1%}**")
    with col_b:
        st.markdown("### 🎯 Risultati Esatti (3×3)")
        for re in sorted(partite, key=lambda k: k["Top_Esatti"][0][1], reverse=True)[:3]:
            st.write(f"- **{re['Partita']}**: " + " | ".join([f"**{r[0]}** ({r[1]:.1%})" for r in re["Top_Esatti"]]))
    with col_c:
        st.markdown("### 🧩 Sistema Integrale")
        for si in sorted(partite, key=lambda k: k["Best_Prob"], reverse=True)[:5]:
            st.write(f"- **{si['Partita']}** → {'FISSA' if si['Best_Prob'] >= 0.65 else 'DOPPIA COPERTURA'}: **{si['Best_Giocata']}** ({si['Best_Prob']:.1%})")

with t4:
    st.subheader("Top 6 Marcatori Reali più Probabili")
    lista_marcatori = list()
