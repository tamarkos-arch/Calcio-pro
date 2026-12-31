import streamlit as st, pandas as pd, numpy as np, requests, math
from datetime import datetime, timedelta

st.set_page_config(page_title="Pronostici Pro AI", page_icon="⚽", layout="wide")
LG = {"Serie A": "ita.1", "Serie B": "ita.2", "Premier League": "eng.1", "La Liga": "esp.1", "Bundesliga": "ger.1", "Ligue 1": "fra.1", "Eredivisie": "ned.1", "Champions League": "uefa.champions", "Europa League": "uefa.europa", "Conference League": "uefa.europa.conf"}
HD = {"User-Agent": "Mozilla/5.0"}
P, NL = chr(46), chr(10)
ST = f"https://site{P}api{P}espn{P}com/apis/site/v2/sports/soccer"
AP = f"https://site{P}api{P}espn{P}com/apis/v2/sports/soccer"
OP = {"1": {"2", "X2"}, "2": {"1", "1X"}, "X": {"1", "2"}, "Over 2.5": {"Under 2.5"}, "Under 2.5": {"Over 2.5"}, "Gol": {"NoGol"}, "NoGol": {"Gol"}, "1X": {"2"}, "X2": {"1"}}

pr = lambda s: next(iter(s))
vr = lambda m, h, a: (h > a) if m == "1" else (h == a) if m == "X" else (a > h) if m == "2" else (h >= a) if m == "1X" else (a >= h) if m == "X2" else (h + a >= 3) if m == "Over 2.5" else (h + a <= 2) if m == "Under 2.5" else (h > 0 and a > 0) if m == "Gol" else (h == 0 or a == 0)

@st.cache_data(ttl=1800)
def gst(sl):
    s = {}
    try:
        r = requests.get(f"{AP}/{sl}/standings", headers=HD, timeout=8)
        for c in (r.json().get("children", list()) if r.status_code == 200 else list()):
            for e in c.get("standings", {}).get("entries", list()):
                sm = {x["name"]: x.get("value", 0) for x in e.get("stats", list())}
                gp = max(1, sm.get("gamesPlayed", 1))
                s[e["team"]["displayName"]] = {"gf": sm.get("pointsFor", gp * 1.45) / gp, "ga": sm.get("pointsAgainst", gp * 1.35) / gp}
    except Exception: pass
    return s

@st.cache_data(ttl=1800)
def gsc(sl, tid):
    nm = list()
    try:
        r = requests.get(f"{ST}/{sl}/teams/{tid}/roster", headers=HD, timeout=6)
        for it in (r.json().get("athletes", list()) if r.status_code == 200 else list()):
            for a in (it.get("items", (it,)) if isinstance(it, dict) else list()):
                pos, n, j = str(a.get("position", {})).lower(), a.get("displayName"), int(f"0{a.get('jersey') or 99}"[-2:])
                if n and any(k in pos for k in ("forward", "striker", "'f'", "attack")) and (j < 35 or j >= 90): nm.append(n)
    except Exception: pass
    return list(dict.fromkeys(nm))[:2]

@st.cache_data(ttl=60)
def ftc(sel, sd, ed):
    out, dl = list(), [(sd + timedelta(days=i)).strftime("%Y%m%d") for i in range((ed - sd).days + 1)]
    for ln in sel:
        sl, stg = LG[ln], gst(LG[ln])
        for ds in dl:
            try:
                r = requests.get(f"{ST}/{sl}/scoreboard?dates={ds}", headers=HD, timeout=8)
                for ev in (r.json().get("events", list()) if r.status_code == 200 else list()):
                    cp = pr(ev["competitions"]); c0, c1 = tuple(cp["competitors"])
                    ch, ca = (c0, c1) if c0["homeAway"] == "home" else (c1, c0)
                    hn, an = ch["team"]["displayName"], ca["team"]["displayName"]
                    stt = ev.get("status", {}).get("type", {}); st_ = stt.get("state", "pre")
                    sh, sa = int(ch.get("score") or 0), int(ca.get("score") or 0)
                    lv = f"🔴 LIVE ({stt.get('shortDetail','')}) **{sh}-{sa}**" if st_ == "in" else (f"🏁 FINALE **{sh}-{sa}**" if st_ == "post" else "⏳ Programmata")
                    hs, as_ = stg.get(hn, {"gf": 1.45, "ga": 1.30}), stg.get(an, {"gf": 1.30, "ga": 1.40})
                    lh, la = max(0.45, min(4.0, (hs["gf"] * 1.18 + as_["ga"]) / 2)), max(0.40, min(3.8, (as_["gf"] * 1.04 + hs["ga"]) / 2))
                    mt = np.array([[((math.exp(-lh)*(lh**i))/math.factorial(i))*((math.exp(-la)*(la**j))/math.factorial(j)) for j in range(8)] for i in range(8)])
                    mt /= np.sum(mt)
                    p1, px, p2 = float(np.sum(np.tril(mt, -1))), float(np.sum(np.diag(mt))), float(np.sum(np.triu(mt, 1)))
                    pu = sum(mt[i, j] for i in range(8) for j in range(8) if i + j <= 2)
                    pg = sum(mt[i, j] for i in range(1, 8) for j in range(1, 8))
                    rl = {"1": p1, "X": px, "2": p2, "Over 2.5": 1.0 - pu, "Under 2.5": pu, "Gol": pg, "NoGol": 1.0 - pg}
                    sm = dict(rl)
                    if p1 >= 0.52: rl["1X"], sm["1X"] = p1 + px, (p1 + px) * 0.85
                    if p2 >= 0.52: rl["X2"], sm["X2"] = px + p2, (px + p2) * 0.85
                    od = sorted(sm.items(), key=lambda x: x[1], reverse=True)
                    bk = od[0][0]; rp = rl[bk]
                    sb = next((k for k, _ in od[1:] if k not in OP.get(bk, set())), od[1][0])
                    es = sorted([(f"{i}-{j}", float(mt[i, j])) for i in range(6) for j in range(6)], key=lambda x: x[1], reverse=True)
                    dt = datetime.strptime(ev["date"][:16], "%Y-%m-%dT%H:%M").strftime("%d/%m %H:%M")
                    out.append({"L": ln, "S": sl, "D": dt, "P": f"{hn} - {an}", "C": hn, "T": an, "hi": ch["team"]["id"], "ai": ca["team"]["id"], "lh": lh, "la": la, "px": px, "st": st_, "lv": lv, "sh": sh, "sa": sa, "ok": vr(bk, sh, sa) if st_ == "post" else None, "bk": bk, "bp": rp, "sb": sb, "sp": rl[sb], "q": round(1 / max(0.05, rp), 2), "es": es[:3], "rl": rl})
            except Exception: continue
    return out

st.title("⚽ Pronostici & Sistemi Automatici")
with st.sidebar:
    tut = st.checkbox("Tutte le Competizioni", value=True)
    sel = list(LG.keys()) if tut else st.multiselect("Leghe", list(LG.keys()), default=("Serie A", "Premier League"))
    og = datetime.now().date()
    dr = st.date_input("Date", value=(og - timedelta(days=1), og + timedelta(days=4)), max_value=og + timedelta(days=30))
    av = st.button("Aggiorna", type="primary", use_container_width=True)

ds, de = dr if isinstance(dr, tuple) and len(dr) == 2 else (og, og)
if "dp" not in st.session_state or av:
    with st.spinner("Aggiorno..."): st.session_state["dp"] = ftc(sel, ds, de)
pts = st.session_state.get("dp", list())
if not pts: st.warning("Nessuna partita trovata."); st.stop()

t1, t2, t3, t4, t5 = st.tabs(("📋 Giocate & Live", "🔥 Multipla & Doppie", "🎯 Sistemi", "👟 Marcatori", "📊 Resa"))
with t1:
    for p in pts:
        with st.container(border=True):
            c1, c2 = st.columns((3, 2))
            bg = " • ✅ **PRESA**" if p["ok"] is True else (" • ❌ **PERSA**" if p["ok"] is False else "")
            c1.markdown(f"**{p['P']}**{bg}{NL}{NL}{p['L']} • {p['D']} • {p['lv']}")
            c2.markdown(f"**{p['bk']}**{NL}{NL}Prob: **{p['bp']:.1%}** - Quota: **@{p['q']}**")
with t2:
    tm = (sorted([p for p in pts if p["st"] != "post"], key=lambda x: x["bp"], reverse=True) or sorted(pts, key=lambda x: x["bp"], reverse=True))[:5]
    qt, pt = math.prod(m["q"] for m in tm), math.prod(m["bp"] for m in tm)
    for m in tm: st.write(f"- **{m['P']}** ({m['L']}) → **{m['bk']}** ({m['bp']:.1%} @ {m['q']})")
    st.success(f"Multipla: **{pt:.1%}** - Quota: **@{qt:.2f}**")
    ls = st.selectbox("Singola Lega", sorted(list(set(p["L"] for p in pts))))
    for m in sorted([p for p in pts if p["L"] == ls], key=lambda x: x["bp"], reverse=True)[:4]: st.write(f"- **{m['P']}** → **{m['bk']}** ({m['bp']:.1%} @ {m['q']})")
    t4 = sorted([p for p in pts if p["st"] != "post"], key=lambda x: x["bp"], reverse=True)[:4]
    for a, b in [(t4[i], t4[j]) for i in range(len(t4)) for j in range(i+1, len(t4))][:3]: st.info(f"**Doppia:** {a['P']} (**{a['bk']}**) + {b['P']} (**{b['bk']}**) → **{(a['bp']*b['bp']):.1%}** - **@{round(a['q']*b['q'], 2)}**")
with t3:
    ca, cb, cc = st.columns(3)
    with ca:
        st.markdown("### ⚖️ Le 3 X")
        for x in sorted(pts, key=lambda k: k["px"], reverse=True)[:3]: st.write(f"- **{x['P']}** → **X ({x['px']:.1%})**")
    with cb:
        st.markdown("### 🎯 Esatti 3×3")
        for re in sorted(pts, key=lambda k: k["es"][0][1], reverse=True)[:3]: st.write(f"- **{re['P']}**: " + " • ".join(f"**{r[0]}** ({r[1]:.1%})" for r in re["es"]))
    with cc:
        st.markdown("### 🧩 Integrale (8 Colonne)")
        for ix, si in enumerate(sorted(pts, key=lambda k: k["bp"], reverse=True)[:5]): st.write(f"- **{si['P']}** → **FISSA**: **{si['bk']}** ({si['bp']:.1%})" if ix < 2 else f"- **{si['P']}** → **DOPPIA**: **{si['bk']}** ({si['bp']:.1%}) + **{si['sb']}** ({si['sp']:.1%})")
with t4:
    lm = list()
    for m in sorted(pts, key=lambda x: max(x["lh"], x["la"]), reverse=True)[:5]:
        gl = gsc(m["S"], m["hi"]) if m["lh"] >= m["la"] else gsc(m["S"], m["ai"])
        sq, xg = (m["C"], m["lh"]) if m["lh"] >= m["la"] else (m["T"], m["la"])
        for ix, nm in enumerate(gl[:2]): pg = min(0.65, max(0.18, (xg * 0.28) - (ix * 0.05))); lm.append({"Giocatore": nm, "Squadra": sq, "Partita": m["P"], "Prob %": f"{pg:.1%}", "Quota": round(1 / pg, 2), "_s": pg})
    st.dataframe(pd.DataFrame(sorted(lm, key=lambda x: x["_s"], reverse=True)[:6]).drop(columns=("_s",), errors="ignore"), use_container_width=True, hide_index=True)
with t5:
    cn = [p for p in pts if p["st"] == "post"]
    if not cn: st.info("Nessuna partita conclusa.")
    else:
        st.metric("Azzeccate", f"{sum(1 for p in cn if p['ok'])} / {len(cn)}", f"{(sum(1 for p in cn if p['ok'])/len(cn)):.1%}")
        ct = (("Consigliata", lambda p: p["ok"]), ("1X2", lambda p: vr(max("1 X 2".split(), key=lambda k: p["rl"][k]), p["sh"], p["sa"])), ("Doppia", lambda p: vr(max("1X X2".split(), key=lambda k: p["rl"][k]), p["sh"], p["sa"])), ("O/U 2.5", lambda p: vr(max(("Over 2.5", "Under 2.5"), key=lambda k: p["rl"][k]), p["sh"], p["sa"])), ("Gol/NoGol", lambda p: vr(max(("Gol", "NoGol"), key=lambda k: p["rl"][k]), p["sh"], p["sa"])), ("Esatti Top 3", lambda p: f"{p['sh']}-{p['sa']}" in [r[0] for r in p["es"]]))
        st.dataframe(pd.DataFrame([{"Tipo": n, "Presi": f"{sum(1 for p in cn if fn(p))}/{len(cn)}", "Resa": f"{(sum(1 for p in cn if fn(p))/len(cn)):.1%}"} for n, fn in ct]), use_container_width=True, hide_index=True)
