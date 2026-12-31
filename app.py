import streamlit as st, pandas as pd, numpy as np, requests, math
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="Pronostici Pro AI", page_icon="⚽", layout="wide")

GRUPPI_LG = {
    "🏆 Coppe Europee": {
        "Champions League": "uefa.champions",
        "Europa League": "uefa.europa",
        "Conference League": "uefa.europa.conf"
    },
    "🇮🇹 Italia": {
        "Serie A (Italia)": "ita.1",
        "Serie B (Italia)": "ita.2"
    },
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Inghilterra": {
        "Premier League (Inghilterra)": "eng.1",
        "EFL Championship (Inghilterra)": "eng.2",
        "EFL League One (Inghilterra)": "eng.3"
    },
    "🇪🇸 Spagna": {
        "La Liga (Spagna)": "esp.1",
        "LaLiga Hypermotion (Spagna)": "esp.2"
    },
    "🇩🇪 Germania": {
        "Bundesliga (Germania)": "ger.1",
        "2. Bundesliga (Germania)": "ger.2"
    },
    "🇫🇷 Francia": {
        "Ligue 1 (Francia)": "fra.1",
        "Ligue 2 (Francia)": "fra.2"
    },
    "🇳🇱 Olanda": {
        "Eredivisie (Olanda)": "ned.1",
        "Eerste Divisie (Olanda)": "ned.2"
    },
    "🇵🇹 Portogallo": {
        "Primeira Liga (Portogallo)": "por.1",
        "Liga Portugal 2 (Portogallo)": "por.2"
    },
    "🇧🇪 Belgio": {
        "Belgian Pro League (Belgio)": "bel.1",
        "Challenger Pro League (Belgio)": "bel.2"
    },
    "🏴󠁧󠁢󠁳󠁣󠁴󠁿 Scozia": {
        "Scottish Premiership (Scozia)": "sco.1",
        "Scottish Championship (Scozia)": "sco.2"
    },
    "🇹🇷 Turchia": {
        "Süper Lig (Turchia)": "tur.1",
        "TFF 1. Lig (Turchia)": "tur.2"
    },
    "🇬🇷 Grecia": {
        "Super League 1 (Grecia)": "gre.1",
        "Super League 2 (Grecia)": "gre.2"
    },
    "🇦🇹 Austria": {
        "Bundesliga (Austria)": "aut.1",
        "2. Liga (Austria)": "aut.2"
    },
    "🇨🇭 Svizzera": {
        "Super League (Svizzera)": "sui.1",
        "Challenge League (Svizzera)": "sui.2"
    }
}

LG = {k: v for grp in GRUPPI_LG.values() for k, v in grp.items()}

HD = {"User-Agent": "Mozilla/5.0"}
P, NL = chr(46), chr(10)
B = f"https://site{P}api{P}espn{P}com/apis"
ST, AP = f"{B}/site/v2/sports/soccer", f"{B}/v2/sports/soccer"
OP = {"1": {"2", "X2", "1X"}, "2": {"1", "1X", "X2"}, "X": {"1", "2", "1X", "X2"}, "Over 2.5": {"Under 2.5"}, "Under 2.5": {"Over 2.5"}, "Gol": {"NoGol"}, "NoGol": {"Gol"}, "1X": {"2", "1", "X"}, "X2": {"1", "2", "X"}}
vr = lambda m, h, a: h > a if m == "1" else h == a if m == "X" else a > h if m == "2" else h >= a if m == "1X" else a >= h if m == "X2" else h + a >= 3 if m == "Over 2.5" else h + a <= 2 if m == "Under 2.5" else h > 0 and a > 0 if m == "Gol" else h == 0 or a == 0

@st.cache_data(ttl=1800)
def gst(sl):
    s = {}
    try:
        r = requests.get(f"{AP}/{sl}/standings", headers=HD, timeout=6).json()
        for c in r.get("children", []):
            for e in c.get("standings", {}).get("entries", []):
                sm = {x["name"]: x.get("value", 0) for x in e.get("stats", [])}
                gp = max(1, sm.get("gamesPlayed", 1))
                s[e["team"]["displayName"]] = {"gf": sm.get("pointsFor", gp*1.45)/gp, "ga": sm.get("pointsAgainst", gp*1.35)/gp}
    except Exception: pass
    return s

@st.cache_data(ttl=120)
def gxi(sl, eid):
    xi = {}
    try:
        r = requests.get(f"{ST}/{sl}/summary?event={eid}", headers=HD, timeout=4).json()
        for ro in r.get("rosters", []):
            tn = ro.get("team", {}).get("displayName", "")
            tit = [p["athlete"]["displayName"] for p in ro.get("roster", []) if p.get("starter") and p.get("athlete", {}).get("displayName")]
            att = [p["athlete"]["displayName"] for p in ro.get("roster", []) if p.get("starter") and any(k in str(p.get("position", {})).lower() for k in ("forward", "striker", "'f'", "attack"))]
            if tit: xi[tn] = {"tit": set(tit), "att": att or tit}
    except Exception: pass
    return xi

def _ftc_single(args):
    ln, ds, pmax = args
    sl, stg = LG[ln], gst(LG[ln])
    res = []
    try:
        r = requests.get(f"{ST}/{sl}/scoreboard?dates={ds}", headers=HD, timeout=6).json()
        for ev in r.get("events", []):
            cp = ev["competitions"][0]; c0, c1 = cp["competitors"][0], cp["competitors"][1]
            ch, ca = (c0, c1) if c0["homeAway"] == "home" else (c1, c0)
            hn, an = ch["team"]["displayName"], ca["team"]["displayName"]
            stt = ev.get("status", {}).get("type", {}); st_ = stt.get("state", "pre")
            sh, sa = int(ch.get("score") or 0), int(ca.get("score") or 0)
            lv = f"🔴 LIVE ({stt.get('shortDetail','')}) **{sh}-{sa}**" if st_ == "in" else (f"🏁 FINALE **{sh}-{sa}**" if st_ == "post" else "⏳ Programmata")
            hs, as_ = stg.get(hn, {"gf": 1.45, "ga": 1.30}), stg.get(an, {"gf": 1.30, "ga": 1.40})
            lh, la = max(0.45, min(4.0, (hs["gf"]*1.18 + as_["ga"])/2)), max(0.40, min(3.8, (as_["gf"]*1.04 + hs["ga"])/2))
            xi = gxi(sl, ev["id"]) if st_ in ("pre", "in") else {}
            ldr = {c_.get("team", {}).get("displayName", ""): ld["leaders"][0]["athlete"]["displayName"] for c_ in (ch, ca) for ld in c_.get("leaders", []) if "goal" in ld.get("name", "").lower() and ld.get("leaders")}
            nx = ""
            if hn in xi:
                if ldr.get(hn) and ldr[hn] not in xi[hn]["tit"]: lh *= 0.82; nx += f" • ⚠️ {ldr[hn]} out"
                else: nx += " • ✅ XI"
            if an in xi:
                if ldr.get(an) and ldr[an] not in xi[an]["tit"]: la *= 0.82; nx += f" • ⚠️ {ldr[an]} out"
                elif "XI" not in nx: nx += " • ✅ XI"
            mt = np.array([[((math.exp(-lh)*(lh**i))/math.factorial(i))*((math.exp(-la)*(la**j))/math.factorial(j)) for j in range(8)] for i in range(8)])
            mt /= np.sum(mt)
            p1, px, p2 = float(np.sum(np.tril(mt, -1))), float(np.sum(np.diag(mt))), float(np.sum(np.triu(mt, 1)))
            pu = sum(mt[i, j] for i in range(8) for j in range(8) if i + j <= 2)
            pg = sum(mt[i, j] for i in range(1, 8) for j in range(1, 8))
            rl = {"1": p1, "X": px, "2": p2, "1X": p1+px, "X2": px+p2, "Over 2.5": 1-pu, "Under 2.5": pu, "Gol": pg, "NoGol": 1-pg}
            vl = {k: v for k, v in rl.items() if v <= pmax} or rl
            od = sorted(vl.items(), key=lambda x: x[1], reverse=True)
            bk = od[0][0]; rp = rl[bk]
            sb = next((k for k, _ in od[1:] if k not in OP.get(bk, set())), od[min(1, len(od)-1)][0])
            es = sorted([(f"{i}-{j}", float(mt[i, j])) for i in range(6) for j in range(6)], key=lambda x: x[1], reverse=True)[:3]
            dt_obj = datetime.strptime(ev["date"][:16], "%Y-%m-%dT%H:%M")
            dt = dt_obj.strftime("%d/%m %H:%M")
            ts = dt_obj.timestamp()
            fv = hn if lh >= la else an
            bm = (ldr[fv] + " ✅") if (fv in xi and ldr.get(fv) in xi[fv]["tit"]) else ((xi[fv]["att"][0] + " ✅") if fv in xi else (f"{ldr[fv]} (Prob.)" if ldr.get(fv) else ""))
            res.append({"L": ln, "D": dt, "ts": ts, "P": f"{hn} - {an}", "C": hn, "T": an, "bm": bm, "lh": lh, "la": la, "px": px, "st": st_, "lv": lv+nx, "sh": sh, "sa": sa, "ok": vr(bk, sh, sa) if st_ == "post" else None, "bk": bk, "bp": rp, "sb": sb, "sp": rl[sb], "q": round(1/max(0.05, rp), 2), "es": es, "rl": rl})
    except Exception: pass
    return res

@st.cache_data(ttl=60)
def ftc(sel, sd, ed, qmin):
    dl = [(sd + timedelta(days=i)).strftime("%Y%m%d") for i in range((ed - sd).days + 1)]
    pmax = 1.0 / max(1.05, qmin)
    tasks = [(ln, ds, pmax) for ln in sel for ds in dl]
    out = []
    with ThreadPoolExecutor(max_workers=12) as ex:
        for batch in ex.map(_ftc_single, tasks):
            out.extend(batch)
    return out

st.title("⚽ Pronostici & Sistemi Automatici")

def_sel = {"Serie A (Italia)", "Serie B (Italia)", "Premier League (Inghilterra)", "EFL Championship (Inghilterra)"}
for k in LG.keys():
    if f"chk_{k}" not in st.session_state:
        st.session_state[f"chk_{k}"] = (k in def_sel)

with st.sidebar:
    qmin = st.slider("Quota Minima Giocata", 1.25, 2.20, 1.45, 0.05)
    og = datetime.now().date()
    dr = st.date_input("Date", value=(og - timedelta(days=1), og + timedelta(days=4)), max_value=og + timedelta(days=30))
    av = st.button("Aggiorna", type="primary", use_container_width=True)
    
    st.divider()
    r1_c1, r1_c2 = st.columns(2)
    if r1_c1.button("✅ Tutte", use_container_width=True, help="Seleziona tutte le leghe e coppe"):
        for k in LG.keys(): st.session_state[f"chk_{k}"] = True
    if r1_c2.button("❌ Nessuna", use_container_width=True, help="Deseleziona tutte le caselle"):
        for k in LG.keys(): st.session_state[f"chk_{k}"] = False

    r2_c1, r2_c2 = st.columns(2)
    if r2_c1.button("🅰️ Solo A", use_container_width=True, help="Seleziona tutte le prime divisioni"):
        for k, v in LG.items(): st.session_state[f"chk_{k}"] = v.endswith(".1")
    if r2_c2.button("🅱️ Solo B", use_container_width=True, help="Seleziona tutte le Serie B europee"):
        for k, v in LG.items(): st.session_state[f"chk_{k}"] = v.endswith((".2", ".3"))

    st.markdown("**Competizioni per Nazione:**")
    sel = []
    for grp_name, leagues in GRUPPI_LG.items():
        attive = sum(1 for k in leagues if st.session_state.get(f"chk_{k}", False))
        label_exp = f"{grp_name} ({attive}/{len(leagues)})" if attive > 0 else grp_name
        with st.expander(label_exp, expanded=(attive > 0)):
            for k in leagues.keys():
                if st.checkbox(k, key=f"chk_{k}"):
                    sel.append(k)

if not sel:
    st.warning("Spunta almeno una competizione nei menu a tendina nella barra laterale.")
    st.stop()

ds, de = dr if isinstance(dr, tuple) and len(dr) == 2 else (og, og)
if "dp" not in st.session_state or av or st.session_state.get("qm") != qmin or st.session_state.get("sl_cache") != sel:
    with st.spinner(f"Scarico in parallelo {len(sel)} competizioni..."):
        st.session_state["dp"] = ftc(sel, ds, de, qmin)
        st.session_state["qm"] = qmin
        st.session_state["sl_cache"] = sel

pts = st.session_state.get("dp", [])
if not pts: st.warning("Nessuna partita trovata per le date/leghe selezionate."); st.stop()

t1, t2, t3, t4, t5 = st.tabs(["📋 Giocate", "🔥 Multipla", "🎯 Sistemi", "👟 Marcatori", "📊 Resa"])
with t1:
    f_col1, f_col2, f_col3 = st.columns([2, 1.5, 1.5])
    leghe_disp = ["Tutte le competizioni"] + sorted(set(p["L"] for p in pts))
    lega_scelta = f_col1.selectbox("Campionato:", leghe_disp)
    stato_scelto = f_col2.selectbox("Stato gara:", ["Tutte", "Da giocare (Programmate + Live)", "Solo Programmata", "Solo Live", "Solo Concluse"])
    ordine_scelto = f_col3.selectbox("Ordina per:", ["Orario (Cronologico)", "Probabilità più alta"])
    
    pts_filtrati = pts if lega_scelta == "Tutte le competizioni" else [p for p in pts if p["L"] == lega_scelta]
    
    if stato_scelto == "Da giocare (Programmate + Live)":
        pts_filtrati = [p for p in pts_filtrati if p["st"] != "post"]
    elif stato_scelto == "Solo Programmata":
        pts_filtrati = [p for p in pts_filtrati if p["st"] == "pre"]
    elif stato_scelto == "Solo Live":
        pts_filtrati = [p for p in pts_filtrati if p["st"] == "in"]
    elif stato_scelto == "Solo Concluse":
        pts_filtrati = [p for p in pts_filtrati if p["st"] == "post"]

    if ordine_scelto == "Orario (Cronologico)":
        pts_filtrati = sorted(pts_filtrati, key=lambda x: x["ts"])
    else:
        pts_filtrati = sorted(pts_filtrati, key=lambda x: x["bp"], reverse=True)

    if pts_filtrati:
        df_exp = pd.DataFrame([{
            "Data/Ora": p["D"],
            "Campionato": p["L"],
            "Partita": p["P"],
            "Pronostico": p["bk"],
            "Probabilità": f"{p['bp']:.1%}",
            "Quota": p["q"],
            "Doppia/Alt": p["sb"],
            "Esatto Top": p["es"][0][0],
            "Risultato": f"{p['sh']}-{p['sa']}" if p["st"] != "pre" else "-",
            "Esito": "PRESA" if p["ok"] is True else ("PERSA" if p["ok"] is False else "In corso/Attesa")
        } for p in pts_filtrati])
        csv_data = df_exp.to_csv(index=False, sep=";").encode("utf-8-sig")
        st.download_button(
            label=f"📥 Scarica CSV ({len(pts_filtrati)} partite)",
            data=csv_data,
            file_name=f"pronostici_pro_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            mime="text/csv"
        )
        
    for p in pts_filtrati:
        with st.container(border=True):
            c1, c2 = st.columns([3, 2])
            bg = " • ✅ **PRESA**" if p["ok"] is True else (" • ❌ **PERSA**" if p["ok"] is False else "")
            c1.markdown(f"**{p['P']}**{bg}{NL}{NL}{p['L']} • {p['D']} • {p['lv']}")
            c2.markdown(f"**{p['bk']}**{NL}{NL}Prob: **{p['bp']:.1%}** - Quota: **@{p['q']}**")

with t2:
    tm = (sorted([p for p in pts if p["st"] != "post" and p["q"] >= qmin], key=lambda x: x["bp"], reverse=True) or sorted(pts, key=lambda x: x["bp"], reverse=True))[:5]
    q_tot_m = math.prod(m["q"] for m in tm)
    p_tot_m = math.prod(m["bp"] for m in tm)
    
    st.markdown("### 💸 Simulatore Puntata & Vincita")
    puntata = st.number_input("Importo giocata (€):", min_value=1.0, max_value=10000.0, value=10.0, step=5.0)
    
    st.markdown("#### 🔥 Multipla Top 5")
    for m in tm: st.write(f"- **{m['P']}** ({m['L']}) → **{m['bk']}** ({m['bp']:.1%} @ {m['q']})")
    vincita_m = puntata * q_tot_m
    utile_m = vincita_m - puntata
    st.success(f"Multipla ({len(tm)} eventi) • Prob: **{p_tot_m:.1%}** • Quota: **@{q_tot_m:.2f}** → Vincita: **€{vincita_m:.2f}** (Utile netto: **+€{utile_m:.2f}**)")
    
    st.divider()
    ls = st.selectbox("Filtra per Lega", sorted(set(p["L"] for p in pts)))
    for m in sorted([p for p in pts if p["L"] == ls and p["q"] >= qmin], key=lambda x: x["bp"], reverse=True)[:4]: st.write(f"- **{m['P']}** → **{m['bk']}** ({m['bp']:.1%} @ {m['q']})")
    
    st.divider()
    st.markdown("#### ⚡ Doppie Consigliate (con simulazione)")
    tp4 = sorted([p for p in pts if p["st"] != "post" and p["q"] >= qmin], key=lambda x: x["bp"], reverse=True)[:4]
    for a, b in [(tp4[i], tp4[j]) for i in range(len(tp4)) for j in range(i+1, len(tp4))][:3]:
        q_doppia = round(a["q"] * b["q"], 2)
        v_doppia = puntata * q_doppia
        st.info(f"**Doppia:** {a['P']} (**{a['bk']}**) + {b['P']} (**{b['bk']}**) → Prob: **{(a['bp']*b['bp']):.1%}** • **@{q_doppia}** → Vincita: **€{v_doppia:.2f}**")

with t3:
    ca, cb, cc = st.columns(3)
    with ca:
        st.markdown("### ⚖️ Le 3 X")
        for x in sorted(pts, key=lambda k: k["px"], reverse=True)[:3]: st.write(f"- **{x['P']}** → **X ({x['px']:.1%})**")
    with cb:
        st.markdown("### 🎯 Esatti")
        for re in sorted(pts, key=lambda k: k["es"][0][1], reverse=True)[:3]: st.write(f"- **{re['P']}**: " + " • ".join(f"**{r[0]}** ({r[1]:.1%})" for r in re["es"]))
    with cc:
        st.markdown("### 🧩 Integrale")
        for ix, si in enumerate(sorted([p for p in pts if p["q"] >= qmin] or pts, key=lambda k: k["bp"], reverse=True)[:5]): st.write(f"- **{si['P']}** → **FISSA**: **{si['bk']}** ({si['bp']:.1%})" if ix < 2 else f"- **{si['P']}** → **DOPPIA**: **{si['bk']}** ({si['bp']:.1%}) + **{si['sb']}** ({si['sp']:.1%})")

with t4:
    lm = [{"Giocatore": m["bm"], "Squadra": m["C"] if m["lh"] >= m["la"] else m["T"], "Lega": m["L"], "Partita": m["P"], "Prob %": f"{min(0.65, max(0.18, max(m['lh'], m['la'])*0.28)):.1%}", "Quota": round(1/min(0.65, max(0.18, max(m['lh'], m['la'])*0.28)), 2)} for m in sorted([p for p in pts if p["st"] != "post" and p["bm"]] or [p for p in pts if p["bm"]], key=lambda x: max(x["lh"], x["la"]), reverse=True)[:6]]
    st.dataframe(pd.DataFrame(lm), use_container_width=True, hide_index=True)

with t5:
    cn = [p for p in pts if p["st"] == "post"]
    if not cn: st.info("Nessuna partita conclusa.")
    else:
        n = len(cn)
        def calc_stats(keys_or_mode):
            presi, ritorno = 0, 0.0
            for p in cn:
                if keys_or_mode == "cons":
                    win, q_val = p["ok"], p["q"]
                elif keys_or_mode == "esatti":
                    win = f"{p['sh']}-{p['sa']}" in [r[0] for r in p["es"]]
                    q_val = next((round(1/max(0.02, r[1]), 2) for r in p["es"] if r[0] == f"{p['sh']}-{p['sa']}"), 0.0)
                else:
                    best_k = max(keys_or_mode, key=lambda k: p["rl"][k])
                    win = vr(best_k, p["sh"], p["sa"])
                    q_val = round(1/max(0.05, p["rl"][best_k]), 2)
                if win:
                    presi += 1
                    ritorno += q_val
            profitto = ritorno - n
            roi = (profitto / n) * 100
            return presi, profitto, roi

        p_cons, prof_cons, roi_cons = calc_stats("cons")
        
        m1, m2, m3 = st.columns(3)
        m1.metric("Azzeccate (Consigliate)", f"{p_cons}/{n}", f"{p_cons/n:.1%}")
        m2.metric("Profitto Netto (1u/gara)", f"{prof_cons:+.2f} u", f"Giocate: {n} u")
        m3.metric("ROI % (Consigliate)", f"{roi_cons:+.1f}%", "Positivo" if roi_cons > 0 else "Negativo")

        mercati = [
            ("Consigliata", "cons"),
            ("1X2", ["1", "X", "2"]),
            ("Doppia", ["1X", "X2"]),
            ("O/U 2.5", ["Over 2.5", "Under 2.5"]),
            ("Gol/NoGol", ["Gol", "NoGol"]),
            ("Esatti Top 3", "esatti")
        ]
        
        righe_resa = []
        for label, mode in mercati:
            pr, pf, ri = calc_stats(mode)
            righe_resa.append({
                "Tipo": label,
                "Presi": f"{pr}/{n}",
                "Resa": f"{pr/n:.1%}",
                "Resa %": round((pr/n)*100, 1),
                "Profitto": f"{pf:+.2f} u",
                "ROI": f"{ri:+.1f}%"
            })
        df_resa = pd.DataFrame(righe_resa)

        c_tab, c_chart = st.columns([1.3, 1.7])
        with c_tab:
            st.markdown("#### 📋 Riepilogo Numerico & ROI")
            st.dataframe(df_resa[["Tipo", "Presi", "Resa", "Profitto", "ROI"]], use_container_width=True, hide_index=True)
        with c_chart:
            st.markdown("#### 📊 Percentuale di Successo (%)")
            st.bar_chart(df_resa.set_index("Tipo")["Resa %"], color="#2e7d32")


