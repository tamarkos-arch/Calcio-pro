import streamlit as st
import pandas as pd
import numpy as np
import requests
import math
from datetime import datetime, timedelta
from itertools import combinations

st.set_page_config(page_title="Pronostici Pro AI", page_icon="⚽", layout="wide")

LEGHE = {
    "Serie A": "ita.1", "Serie B": "ita.2", "Premier League": "eng.1",
    "La Liga": "esp.1", "Bundesliga": "ger.1", "Ligue 1": "fra.1",
    "Eredivisie": "ned.1", "Champions League": "uefa.champions",
    "Europa League": "uefa.europa", "Conference League": "uefa.europa.conf"
}

HEADERS = {"User-Agent": "Mozilla/5.0"}
P = chr(46)
HOST = f"site{P}api{P}espn{P}com"
BASE_SITE = f"https://{HOST}/apis/site/v2/sports/soccer"
BASE_API = f"https://{HOST}/apis/v2/sports/soccer"

OPPOSTI = {
    "Segno 1 (Casa)": {"Segno 2 (Trasferta)", "Doppia Chance X2"},
    "Segno 2 (Trasferta)": {"Segno 1 (Casa)", "Doppia Chance 1X"},
    "Segno X (Pareggio)": {"Segno 1 (Casa)", "Segno 2 (Trasferta)"},
    "Over 2.5 Gol": {"Under 2.5 Gol"}, "Under 2.5 Gol": {"Over 2.5 Gol"},
    "Gol (Entrambe Segnano)": {"NoGol"}, "NoGol": {"Gol (Entrambe Segnano)"},
    "Doppia Chance 1X": {"Segno 2 (Trasferta)"}, "Doppia Chance X2": {"Segno 1 (Casa)"}
}

def verifica_esito(m, gh, ga):
    t = gh + ga
    if m == "Segno 1 (Casa)": return gh > ga
    if m == "Segno X (Pareggio)": return gh == ga
    if m == "Segno 2 (Trasferta)": return ga > gh
    if m == "Doppia Chance 1X": return gh >= ga
    if m == "Doppia Chance X2": return ga >= gh
    if m == "Over 2.5 Gol": return t >= 3
    if m == "Under 2.5 Gol": return t <= 2
    if m == "Gol (Entrambe Segnano)": return gh > 0 and ga > 0
    if m == "NoGol": return gh == 0 or ga == 0
    return False

def cat_m(m):
    if "Segno" in m: return "Esito Finale 1X2"
    if "Doppia Chance" in m: return "Doppia Chance"
    if "2.5" in m: return "Under / Over 2.5"
    return "Gol / NoGol"

@st.cache_data(ttl=1800)
def get_standings(slug):
    stats = {}
    try:
        r = requests.get(f"{BASE_API}/{slug}/standings", headers=HEADERS, timeout=8)
        if r.status_code == 200:
            for c in r.json().get("children", list()):
                for e in c.get("standings", {}).get("entries", list()):
                    sm = {s["name"]: s.get("value", 0) for s in e.get("stats", list())}
                    gp = max(1, sm.get("gamesPlayed", 1))
                    stats[e["team"]["displayName"]] = {"gf": sm.get("pointsFor", gp * 1.45) / gp, "ga": sm.get("pointsAgainst", gp * 1.35) / gp}
    except Exception:
        pass
    return stats

@st.cache_data(ttl=1800)
def get_scorers(slug, team_id):
    names = list()
    try:
        r = requests.get(f"{BASE_SITE}/{slug}/teams/{team_id}?enable=leaders", headers=HEADERS, timeout=6)
        if r.status_code == 200:
            for cat in r.json().get("team", {}).get("leaders", list()):
                if "goal" in cat.get("name", "").lower():
                    for ldr in cat.get("leaders", list()):
                        if ldr.get("athlete", {}).get("displayName"):
                            names.append(ldr["athlete"]["displayName"])
        if len(names) < 2:
            r2 = requests.get(f"{BASE_SITE}/{slug}/teams/{team_id}/roster", headers=HEADERS, timeout=6)
            if r2.status_code == 200:
                for item in r2.json().get("athletes", list()):
                    for a in (item.get("items", [item]) if isinstance(item, dict) else list()):
                        pos = str(a.get("position", {})).lower()
                        nm = a.get("displayName")
                        if nm and any(k in pos for k in ["forward", "striker", "'f'", "attack"]) and int(str(a.get("jersey") or "99")[:2]) < 35:
                            names.append(nm)
    except Exception:
        pass
    return list(dict.fromkeys(names))[:@st.cache_data(ttl=60)
def fetch_all_matches(selected_names, start_d, end_d):
    matches, curr, dates_list = list(), start_d, list()
    while curr <= end_d:
        dates_list.append(curr.strftime("%Y%m%d"))
        curr += timedelta(days=1)
    for lega_nome in selected_names:
        slug = LEGHE[lega_nome]
        standings = get_standings(slug)
        for d_str in dates_list:
            try:
                r = requests.get(f"{BASE_SITE}/{slug}/scoreboard?dates={d_str}", headers=HEADERS, timeout=8)
                if r.status_code != 200:
                    continue
                for ev in r.json().get("events", list()):
                    comp = ev["competitions"][0]
                    c0, c1 = comp["competitors"][0], comp["competitors"][1]
                    ch = c0 if c0["homeAway"] == "home" else c1
                    ca = c1 if c0["homeAway"] == "home" else c0
                    hn, an = ch["team"]["displayName"], ca["team"]["displayName"]
                    st_t = ev.get("status", {}).get("type", {})
                    state = st_t.get("state", "pre")
                    sh, sa = int(ch.get("score") or 0), int(ca.get("score") or 0)
                    live = f"🔴 LIVE ({st_t.get('shortDetail','')}) **{sh}-{sa}**" if state == "in" else (f"🏁 FINALE **{sh}-{sa}**" if state == "post" else "⏳ Programmata")
                    hs = standings.get(hn, {"gf": 1.45, "ga": 1.30})
                    as_ = standings.get(an, {"gf": 1.30, "ga": 1.40})
                    lh = max(0.45, min(4.0, (hs["gf"] * 1.18 + as_["ga"]) / 2))
                    la = max(0.40, min(3.8, (as_["gf"] * 1.04 + hs["ga"]) / 2))
                    mat = np.zeros((8, 8))
                    for i in range(8):
                        for j in range(8):
                            mat[i, j] = ((math.exp(-lh) * (lh ** i)) / math.factorial(i)) * ((math.exp(-la) * (la ** j)) / math.factorial(j))
                    mat /= np.sum(mat)
                    p1, px, p2 = float(np.sum(np.tril(mat, -1))), float(np.sum(np.diag(mat))), float(np.sum(np.triu(mat, 1)))
                    pu = sum(mat[i, j] for i in range(8) for j in range(8) if i + j <= 2)
                    pgg = sum(mat[i, j] for i in range(1, 8) for j in range(1, 8))
                    reali = {"Segno 1 (Casa)": p1, "Segno X (Pareggio)": px, "Segno 2 (Trasferta)": p2, "Over 2.5 Gol": 1.0 - pu, "Under 2.5 Gol": pu, "Gol (Entrambe Segnano)": pgg, "NoGol": 1.0 - pgg}
                    sc_m = dict(reali)
                    if p1 >= 0.52: reali["Doppia Chance 1X"], sc_m["Doppia Chance 1X"] = p1 + px, (p1 + px) * 0.85
                    if p2 >= 0.52: reali["Doppia Chance X2"], sc_m["Doppia Chance X2"] = px + p2, (px + p2) * 0.85
                    ordi = sorted(sc_m.items(), key=lambda x: x[1], reverse=True)
                    bk = ordi[0][0]
                    rp = reali[bk]
                    sbk = next((k for k, _ in ordi[1:] if k not in OPPOSTI.get(bk, set())), ordi[1][0])
                    es = sorted([(f"{i}-{j}", float(mat[i, j])) for i in range(6) for j in range(6)], key=lambda x: x[1], reverse=True)
                    dt = datetime.strptime(ev["date"][:16], "%Y-%m-%dT%H:%M")
                    matches.append({"Lega": lega_nome, "Slug": slug, "Data": dt.strftime("%d/%m %H:%M"), "Partita": f"{hn} - {an}", "Casa": hn, "Trasferta": an, "h_id": ch["team"]["id"], "a_id": ca["team"]["id"], "lh": lh, "la": la, "px": px, "state": state, "live": live, "presa": verifica_esito(bk, sh, sa) if state == "post" else None, "Best_Giocata": bk, "Best_Prob": rp, "Sec_Giocata": sbk, "Sec_Prob": reali[sbk], "Quota": round(1 / max(0.05, rp), 2), "Top_Esatti": es[:3]})
            except Exception:
                continue
    return matches

st.title("⚽ Pronostici & Sistemi Automatici")
with st.sidebar:
    tutte = st.checkbox("Seleziona Tutte le Competizioni", value=True)
    scelte = list(LEGHE.keys()) if tutte else st.multiselect("Scegli Leghe/Coppe", list(LEGHE.keys()), default=["Serie A", "Premier League"])
    oggi = datetime.now().date()
    dr = st.date_input("Intervallo Date", value=(oggi - timedelta(days=1), oggi + timedelta(days=4)), max_value=oggi + timedelta(days=30))
    avvia = st.button("Aggiorna Risultati & Quote", type="primary", use_container_width=True)

ds, de = dr if isinstance(dr, tuple) and len(dr) == 2 else (oggi, oggi)
if "dati_partite" not in st.session_state or avvia:
    with st.spinner("Scarico risultati live, classifiche e probabilità..."):
        st.session_state["dati_partite"] = fetch_all_matches(scelte, ds, de)

partite = st.session_state.get("dati_partite", list())
if not partite:
    st.warning("Nessuna partita trovata nelle date selezionate.")
    st.stop()

t1, t2, t3, t4, t5 = st.tabs(["📋 Giocate & Live", "🔥 Multipla & Doppie", "🎯 Sistemi", "👟 Top 6 Marcatori", "📊 Resa & Storico"])
with t1:
    for p in partite:
        with st.container(border=True):
            c1, c2 = st.columns([3, 2])
            bg = " • ✅ **PRESA**" if p["presa"] is True else (" • ❌ **PERSA**" if p["presa"] is False else "")
            c1.markdown(f"**{p['Partita']}** {bg}\n\n{p['Lega']} • {p['Data']} • {p['live']}")
            c2.markdown(f"**{p['Best_Giocata']}**\n\nProb: **{p['Best_Prob']:.1%}** | Quota: **@{p['Quota']}**")

with t2:
    st.subheader("Migliore Multipla (Tutte le Leghe)")
    tm = sorted([p for p in partite if p["state"] != "post"] or partite, key=lambda x: x["Best_Prob"], reverse=True)[:5]
    qt, pt = 1.0, 1.0
    for m in tm:
        qt *= m["Quota"]; pt *= m["Best_Prob"]
        st.write(f"- **{m['Partita']}** ({m['Lega']}) → **{m['Best_Giocata']}** ({m['Best_Prob']:.1%} @ {m['Quota']})")
    st.success(f"Probabilità Multipla: **{pt:.1%}** | Quota Totale: **@{qt:.2f}**")
    st.divider()
    st.subheader("Migliore Multipla per Singola Lega")
    ls = st.selectbox("Competizione", sorted(list(set(p["Lega"] for p in partite))))
    for m in sorted([p for p in partite if p["Lega"] == ls], key=lambda x: x["Best_Prob"], reverse=True)[:4]:
        st.write(f"- **{m['Partita']}** → **{m['Best_Giocata']}** ({m['Best_Prob']:.1%} @ {m['Quota']})")
    st.divider()
    st.subheader("Migliori Singole in Doppia")
    t4p = sorted([p for p in partite if p["state"] != "post"] or partite, key=lambda x: x["Best_Prob"], reverse=True)[:4]
    for a, b in list(combinations(t4p, 2))[:3]:
        st.info(f"**Doppia:** {a['Partita']} (**{a['Best_Giocata']}**) + {b['Partita']} (**{b['Best_Giocata']}**) → **{(a['Best_Prob']*b['Best_Prob']):.1%}** | **@{round(a['Quota']*b['Quota'], 2)}**")

with t3:
    ca, cb, cc = st.columns(3)
    with ca:
        st.markdown("### ⚖️ Le 3 X")
        for x in sorted(partite, key=lambda k: k["px"], reverse=True)[:3]:
            st.write(f"- **{x['Partita']}** → **X ({x['px']:.1%})**")
    with cb:
        st.markdown("### 🎯 Esatti 3×3")
        for re in sorted(partite, key=lambda k: k["Top_Esatti"][0][1], reverse=True)[:3]:
            st.write(f"- **{re['Partita']}**: " + " | ".join([f"**{r[0]}** ({r[1]:.1%})" for r in re["Top_Esatti"]]))
    with cc:
        st.markdown("### 🧩 Sistema Integrale")
        for si in sorted(partite, key=lambda k: k["Best_Prob"], reverse=True)[:5]:
            if si["Best_Prob"] >= 0.62:
                st.write(f"- **{si['Partita']}** → **FISSA**: **{si['Best_Giocata']}** ({si['Best_Prob']:.1%})")
            else:
                st.write(f"- **{si['Partita']}** → **DOPPIA**: **{si['Best_Giocata']}** ({si['Best_Prob']:.1%}) + **{si['Sec_Giocata']}** ({si['Sec_Prob']:.1%})")

with t4:
    lm = list()
    for m in sorted(partite, key=lambda x: max(x["lh"], x["la"]), reverse=True)[:5]:
        gl = get_scorers(m["Slug"], m["h_id"]) if m["lh"] >= m["la"] else get_scorers(m["Slug"], m["a_id"])
        sq, xg = (m["Casa"], m["lh"]) if m["lh"] >= m["la"] else (m["Trasferta"], m["la"])
        for idx, nm in enumerate(gl[:2]):
            pg = min(0.65, max(0.18, (xg * 0.28) - (idx * 0.05)))
            lm.append({"Giocatore": nm, "Squadra": sq, "Partita": m["Partita"], "Prob %": f"{pg:.1%}", "Quota": round(1 / pg, 2), "_s": pg})
    st.dataframe(pd.DataFrame(sorted(lm, key=lambda x: x["_s"], reverse=True)[:6]).drop(columns=["_s"], errors="ignore"), use_container_width=True, hide_index=True)

with t5:
    concluse = [p for p in partite if p["state"] == "post"]
    if not concluse:
        st.info("Nessuna partita terminata nell'intervallo selezionato.")
    else:
        prese_tot = sum(1 for p in concluse if p["presa"])
        st.metric("Totale Giocate Azzeccate", f"{prese_tot} su {len(concluse)}", f"{(prese_tot/len(concluse)):.1%}")
        riep = [{"Tipologia": c, "Azzeccate": f"{sum(1 for p in sub if p['presa'])} / {len(sub)}", "Precisione %": f"{(sum(1 for p in sub if p['presa'])/len(sub)):.1%}"} for c in ["Esito Finale 1X2", "Doppia Chance", "Under / Over 2.5", "Gol / NoGol"] if (sub := [p for p in concluse if cat_m(p["Best_Giocata"]) == c])]
        st.dataframe(pd.DataFrame(riep), use_container_width=True, hide_index=True)

