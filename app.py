import streamlit as st, pandas as pd, numpy as np, requests, math
from datetime import datetime, timedelta
from itertools import combinations

st.set_page_config(page_title="Pronostici Pro AI", page_icon="⚽", layout="wide")
LEGHE = {"Serie A": "ita.1", "Serie B": "ita.2", "Premier League": "eng.1", "La Liga": "esp.1", "Bundesliga": "ger.1", "Ligue 1": "fra.1", "Eredivisie": "ned.1", "Champions League": "uefa.champions", "Europa League": "uefa.europa", "Conference League": "uefa.europa.conf"}
HDR = {"User-Agent": "Mozilla/5.0"}
P = chr(46)
SITE = f"https://site{P}api{P}espn{P}com/apis/site/v2/sports/soccer"
API = f"https://site{P}api{P}espn{P}com/apis/v2/sports/soccer"
OPP = {"1": {"2", "X2"}, "2": {"1", "1X"}, "X": {"1", "2"}, "Over 2.5": {"Under 2.5"}, "Under 2.5": {"Over 2.5"}, "Gol": {"NoGol"}, "NoGol": {"Gol"}, "1X": {"2"}, "X2": {"1"}}

def ver(m, h, a):
    return (h > a) if m == "1" else (h == a) if m == "X" else (a > h) if m == "2" else (h >= a) if m == "1X" else (a >= h) if m == "X2" else (h + a >= 3) if m == "Over 2.5" else (h + a <= 2) if m == "Under 2.5" else (h > 0 and a > 0) if m == "Gol" else (h == 0 or a == 0)

def cat(m):
    return "1X2" if m in {"1", "X", "2"} else "Doppia Chance" if m in {"1X", "X2"} else "Over/Under 2.5" if "2.5" in m else "Gol/NoGol"

@st.cache_data(ttl=1800)
def get_st(slug):
    s = {}
    try:
        r = requests.get(f"{API}/{slug}/standings", headers=HDR, timeout=8)
        if r.status_code == 200:
            for c in r.json().get("children", list()):
                for e in c.get("standings", {}).get("entries", list()):
                    sm = {x["name"]: x.get("value", 0) for x in e.get("stats", list())}
                    gp = max(1, sm.get("gamesPlayed", 1))
                    s[e["team"]["displayName"]] = {"gf": sm.get("pointsFor", gp * 1.45) / gp, "ga": sm.get("pointsAgainst", gp * 1.35) / gp}
    except Exception: pass
    return s

@st.cache_data(ttl=1800)
def get_sc(slug, tid):
    nm = list()
    try:
        r = requests.get(f"{SITE}/{slug}/teams/{tid}?enable=leaders", headers=HDR, timeout=6)
        if r.status_code == 200:
            for c in r.json().get("team", {}).get("leaders", list()):
                if "goal" in c.get("name", "").lower():
                    nm.extend([l["athlete"]["displayName"] for l in c.get("leaders", list()) if l.get("athlete", {}).get("displayName")])
    except Exception: pass
    return list(dict.fromkeys(nm))[:2]

@st.cache_data(ttl=60)
def fetch(sel, sd, ed):
    out, cur, dl = list(), sd, list()
    while cur <= ed: dl.append(cur.strftime("%Y%m%d")); cur += timedelta(days=1)
    for ln in sel:
        slug = LEGHE[ln]; stg = get_st(slug)
        for ds in dl:
            try:
                r = requests.get(f"{SITE}/{slug}/scoreboard?dates={ds}", headers=HDR, timeout=8)
                if r.status_code != 200: continue
                for ev in r.json().get("events", list()):
                    comp = ev["competitions"][0]; c0, c1 = comp["competitors"][0], comp["competitors"][1]
                    ch, ca = (c0, c1) if c0["homeAway"] == "home" else (c1, c0)
                    hn, an = ch["team"]["displayName"], ca["team"]["displayName"]
                    stt = ev.get("status", {}).get("type", {}); st_ = stt.get("state", "pre")
                    sh, sa = int(ch.get("score") or 0), int(ca.get("score") or 0)
                    lv = f"🔴 LIVE ({stt.get('shortDetail','')}) **{sh}-{sa}**" if st_ == "in" else (f"🏁 FINALE **{sh}-{sa}**" if st_ == "post" else "⏳ Programmata")
                    hs, as_ = stg.get(hn, {"gf": 1.45, "ga": 1.30}), stg.get(an, {"gf": 1.30, "ga": 1.40})
                    lh, la = max(0.45, min(4.0, (hs["gf"] * 1.18 + as_["ga"]) / 2)), max(0.40, min(3.8, (as_["gf"] * 1.04 + hs["ga"]) / 2))
                    mat = np.array([[((math.exp(-lh)*(lh**i))/math.factorial(i))*((math.exp(-la)*(la**j))/math.factorial(j)) for j in range(8)] for i in range(8)])
                    mat /= np.sum(mat)
                    p1, px, p2 = float(np.sum(np.tril(mat, -1))), float(np.sum(np.diag(mat))), float(np.sum(np.triu(mat, 1)))
                    pu = sum(mat[i, j] for i in range(8) for j in range(8) if i + j <= 2)
                    pgg = sum(mat[i, j] for i in range(1, 8) for j in range(1, 8))
                    rl = {"1": p1, "X": px, "2": p2, "Over 2.5": 1.0 - pu, "Under 2.5": pu, "Gol": pgg, "NoGol": 1.0 - pgg}
                    sc = dict(rl)
                    if p1 >= 0.52: rl["1X"], sc["1X"] = p1 + px, (p1 + px) * 0.85
                    if p2 >= 0.52: rl["X2"], sc["X2"] = px + p2, (px + p2) * 0.85
                    ordi = sorted(sc.items(), key=lambda x: x[1], reverse=True)
                    bk = ordi[0][0]; rp = rl[bk]
                    sbk = next((k for k, _ in ordi[1:] if k not in OPP.get(bk, set())), ordi[1][0])
                    es = sorted([(f"{i}-{j}", float(mat[i, j])) for i in range(6) for j in range(6)], key=lambda x: x[1], reverse=True)
                    out.append({"Lega": ln, "Slug": slug, "Data": datetime.strptime(ev["date"][:16], "%Y-%m-%dT%H:%M").strftime("%d/%m %H:%M"), "Partita": f"{hn} - {an}", "Casa": hn, "Trasferta": an, "h_id": ch["team"]["id"], "a_id": ca["team"]["id"], "lh": lh, "la": la, "px": px, "st": st_, "lv": lv, "ok": ver(bk, sh, sa) if st_ == "post" else None, "bk": bk, "bp": rp, "sbk": sbk, "sp": rl[sbk], "q": round(1 / max(0.05, rp), 2), "es": es[:3]})
            except Exception: continue
    return out

st.title("⚽ Pronostici & Sistemi Automatici")
with st.sidebar:
    tut = st.checkbox("Tutte le Competizioni", value=True)
    sel = list(LEGHE.keys()) if tut else st.multiselect("Leghe/Coppe", list(LEGHE.keys()), default=["Serie A", "Premier League"])
    oggi = datetime.now().date()
    dr = st.date_input("Date", value=(oggi - timedelta(days=1), oggi + timedelta(days=4)), max_value=oggi + timedelta(days=30))
    av = st.button("Aggiorna", type="primary", use_container_width=True)

ds, de = dr if isinstance(dr, tuple) and len(dr) == 2 else (oggi, oggi)
if "dp" not in st.session_state or av:
    with st.spinner("Aggiorno..."): st.session_state["dp"] = fetch(sel, ds, de)
pts = st.session_state.get("dp", list())
if not pts: st.warning("Nessuna partita trovata."); st.stop()

t1, t2, t3, t4, t5 = st.tabs(["📋 Giocate & Live", "🔥 Multipla & Doppie", "🎯 Sistemi", "👟 Marcatori", "📊 Resa"])
with t1:
    for p in pts:
        with st.container(border=True):
            c1, c2 = st.columns([3, 2])
            bg = " • ✅ **PRESA**" if p["ok"] is True else (" • ❌ **PERSA**" if p["ok"] is False else "")
            c1.markdown(f"**{p['Partita']}**{bg}\n\n{p['Lega']} • {p['Data']} • {p['lv']}")
            c2.markdown(f"**{p['bk']}**\n\nProb: **{p['bp']:.1%}** | Quota: **@{p['q']}**")
with t2:
    tm = sorted([p for p in pts if p["st"] != "post"] or pts, key=lambda x: x["bp"], reverse=True)[:5]
    qt, pt = 1.0, 1.0
    for m in tm: qt *= m["q"]; pt *= m["bp"]; st.write(f"- **{m['Partita']}** ({m['Lega']}) → **{m['bk']}** ({m['bp']:.1%} @ {m['q']})")
    st.success(f"Multipla Totale: **{pt:.1%}** | Quota: **@{qt:.2f}**")
    ls = st.selectbox("Singola Lega", sorted(list(set(p["Lega"] for p in pts))))
    for m in sorted([p for p in pts if p["Lega"] == ls], key=lambda x: x["bp"], reverse=True)[:4]: st.write(f"- **{m['Partita']}** → **{m['bk']}** ({m['bp']:.1%} @ {m['q']})")
    for a, b in list(combinations(sorted([p for p in pts if p["st"] != "post"] or pts, key=lambda x: x["bp"], reverse=True)[:4], 2))[:3]: st.info(f"**Doppia:** {a['Partita']} (**{a['bk']}**) + {b['Partita']} (**{b['bk']}**) → **{(a['bp']*b['bp']):.1%}** | **@{round(a['q']*b['q'], 2)}**")
with t3:
    ca, cb, cc = st.columns(3)
    with ca:
        st.markdown("### ⚖️ Le 3 X")
        for x in sorted(pts, key=lambda k: k["px"], reverse=True)[:3]: st.write(f"- **{x['Partita']}** → **X ({x['px']:.1%})**")
    with cb:
        st.markdown("### 🎯 Esatti 3×3")
        for re in sorted(pts, key=lambda k: k["es"][0][1], reverse=True)[:3]: st.write(f"- **{re['Partita']}**: " + " | ".join([f"**{r[0]}** ({r[1]:.1%})" for r in re["es"]]))
    with cc:
        st.markdown("### 🧩 Integrale")
        for si in sorted(pts, key=lambda k: k["bp"], reverse=True)[:5]:
            st.write(f"- **{si['Partita']}** → **FISSA**: **{si['bk']}** ({si['bp']:.1%})" if si["bp"] >= 0.62 else f"- **{si['Partita']}** → **DOPPIA**: **{si['bk']}** ({si['bp']:.1%}) + **{si['sbk']}** ({si['sp']:.1%})")
with t4:
    lm = list()
    for m in sorted(pts, key=lambda x: max(x["lh"], x["la"]), reverse=True)[:5]:
        gl = get_sc(m["Slug"], m["h_id"]) if m["lh"] >= m["la"] else get_sc(m["Slug"], m["a_id"])
        sq, xg = (m["Casa"], m["lh"]) if m["lh"] >= m["la"] else (m["Trasferta"], m["la"])
        for idx, nm in enumerate(gl[:2]):
            pg = min(0.65, max(0.18, (xg * 0.28) - (idx * 0.05)))
            lm.append({"Giocatore": nm, "Squadra": sq, "Partita": m["Partita"], "Prob %": f"{pg:.1%}", "Quota": round(1 / pg, 2), "_s": pg})
    st.dataframe(pd.DataFrame(sorted(lm, key=lambda x: x["_s"], reverse=True)[:6]).drop(columns=["_s"], errors="ignore"), use_container_width=True, hide_index=True)
with t5:
    conc = [p for p in pts if p["st"] == "post"]
    if not conc: st.info("Nessuna partita conclusa nelle date scelte.")
    else:
        ok_t = sum(1 for p in conc if p["ok"])
        st.metric("Totale Azzeccate", f"{ok_t} / {len(conc)}", f"{(ok_t/len(conc)):.1%}")
        riep = [{"Tipologia": c, "Azzeccate": f"{sum(1 for p in sub if p['ok'])} / {len(sub)}", "Resa %": f"{(sum(1 for p in sub if p['ok'])/len(sub)):.1%}"} for c in ["1X2", "Doppia Chance", "Over/Under 2.5", "Gol/NoGol"] if (sub := [p for p in conc if cat(p["bk"]) == c])]
        st.dataframe(pd.DataFrame(riep), use_container_width=True, hide_index=True)
