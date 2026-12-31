import streamlit as st, pandas as pd, numpy as np, requests, math
from datetime import datetime, timedelta
from itertools import combinations, islice
st.set_page_config(page_title="Pronostici Pro AI", page_icon="⚽", layout="wide")
LEGHE = dict([("Serie A", "ita.1"), ("Serie B", "ita.2"), ("Premier League", "eng.1"), ("La Liga", "esp.1"), ("Bundesliga", "ger.1"), ("Ligue 1", "fra.1"), ("Eredivisie", "ned.1"), ("Champions League", "uefa.champions"), ("Europa League", "uefa.europa"), ("Conference League", "uefa.europa.conf")])
HDR = dict([("User-Agent", "Mozilla/5.0")])
P = chr(46)
SITE = f"https://site{P}api{P}espn{P}com/apis/site/v2/sports/soccer"
API = f"https://site{P}api{P}espn{P}com/apis/v2/sports/soccer"
OPP = dict([("1", {"2", "X2"}), ("2", {"1", "1X"}), ("X", {"1", "2"}), ("Over 2.5", {"Under 2.5"}), ("Under 2.5", {"Over 2.5"}), ("Gol", {"NoGol"}), ("NoGol", {"Gol"}), ("1X", {"2"}), ("X2", {"1"})])
topn = lambda seq, n: list(islice(seq, n))
primo = lambda seq: next(iter(seq))
ver = lambda m, h, a: (h > a) if m == "1" else (h == a) if m == "X" else (a > h) if m == "2" else (h >= a) if m == "1X" else (a >= h) if m == "X2" else (h + a >= 3) if m == "Over 2.5" else (h + a <= 2) if m == "Under 2.5" else (h > 0 and a > 0) if m == "Gol" else (h == 0 or a == 0)
@st.cache_data(ttl=1800)
def get_st(slug): s = dict(); r = requests.get(f"{API}/{slug}/standings", headers=HDR, timeout=8); children = r.json().get("children", list()) if r.status_code == 200 else list(); [s.update({e.get("team").get("displayName"): {"gf": {x.get("name"): x.get("value", 0) for x in e.get("stats", list())}.get("pointsFor", 1.45)/max(1, {x.get("name"): x.get("value", 0) for x in e.get("stats", list())}.get("gamesPlayed", 1)), "ga": {x.get("name"): x.get("value", 0) for x in e.get("stats", list())}.get("pointsAgainst", 1.35)/max(1, {x.get("name"): x.get("value", 0) for x in e.get("stats", list())}.get("gamesPlayed", 1))}}) for c in children for e in c.get("standings", dict()).get("entries", list())]; return s
@st.cache_data(ttl=1800)
def get_sc(slug, tid): r = requests.get(f"{SITE}/{slug}/teams/{tid}/roster", headers=HDR, timeout=6); data = r.json().get("athletes", list()) if r.status_code == 200 else list(); nm = [a.get("displayName") for it in data for a in (it.get("items", (it,)) if isinstance(it, dict) else list()) if a.get("displayName") and any(k in str(a.get("position", dict())).lower() for k in ("forward", "striker", "'f'", "attack")) and (int("".join(topn(str(a.get("jersey") or "99"), 2))) < 35 or int("".join(topn(str(a.get("jersey") or "99"), 2))) >= 90)]; return topn(dict.fromkeys(nm), 2)
def elabora(ln, slug, ev, stg): comp = primo(ev.get("competitions")); c0, c1 = tuple(comp.get("competitors")); ch, ca = (c0, c1) if c0.get("homeAway") == "home" else (c1, c0); hn, an = ch.get("team").get("displayName"), ca.get("team").get("displayName"); stt = ev.get("status", dict()).get("type", dict()); st_ = stt.get("state", "pre"); sh, sa = int(ch.get("score") or 0), int(ca.get("score") or 0); lv = f"🔴 LIVE ({stt.get('shortDetail','')}) {sh}-{sa}" if st_ == "in" else (f"🏁 FINALE {sh}-{sa}" if st_ == "post" else "⏳ Programmata"); hs, as_ = stg.get(hn, {"gf": 1.45, "ga": 1.30}), stg.get(an, {"gf": 1.30, "ga": 1.40}); lh, la = max(0.45, min(4.0, (hs.get("gf") * 1.18 + as_.get("ga")) / 2)), max(0.40, min(3.8, (as_.get("gf") * 1.04 + hs.get("ga")) / 2)); mat = np.array(tuple(tuple(((math.exp(-lh)(lh**i))/math.factorial(i))((math.exp(-la)*(la**j))/math.factorial(j)) for j in range(8)) for i in range(8))); mat /= np.sum(mat); p1, px, p2 = float(np.sum(np.tril(mat, -1))), float(np.sum(np.diag(mat))), float(np.sum(np.triu(mat, 1))); pu = sum(mat[i, j] for i in range(8) for j in range(8) if i + j <= 2); pgg = sum(mat[i, j] for i in range(1, 8) for j in range(1, 8)); rl = {"1": p1, "X": px, "2": p2, "Over 2.5": 1.0 - pu, "Under 2.5": pu, "Gol": pgg, "NoGol": 1.0 - pgg}; sc = dict(rl); sc.update({"1X": (p1 + px) * 0.85} if p1 >= 0.52 else dict()); rl.update({"1X": p1 + px} if p1 >= 0.52 else dict()); sc.update({"X2": (px + p2) * 0.85} if p2 >= 0.52 else dict()); rl.update({"X2": px + p2} if p2 >= 0.52 else dict()); ordi = sorted(sc.items(), key=lambda item: tuple(item), reverse=True); bk = primo(primo(ordi)); rp = rl.get(bk); sbk = next((k for k, _ in islice(ordi, 1, None) if k not in OPP.get(bk, set())), primo(tuple(ordi))); es = sorted(tuple((f"{i}-{j}", float(mat[i, j])) for i in range(6) for j in range(6)), key=lambda item: tuple(item), reverse=True); dt_str = datetime.strptime("".join(topn(ev.get("date"), 16)), "%Y-%m-%dT%H:%M").strftime("%d/%m %H:%M"); return {"Lega": ln, "Slug": slug, "Data": dt_str, "Partita": f"{hn} - {an}", "Casa": hn, "Trasferta": an, "h_id": ch.get("team").get("id"), "a_id": ca.get("team").get("id"), "lh": lh, "la": la, "px": px, "st": st_, "lv": lv, "sh": sh, "sa": sa, "ok": ver(bk, sh, sa) if st_ == "post" else None, "bk": bk, "bp": rp, "sbk": sbk, "sp": rl.get(sbk), "q": round(1 / max(0.05, rp), 2), "es": topn(es, 3), "rl": rl}
@st.cache_data(ttl=60)
def fetch(sel, sd, ed): out = list(); dl = [(sd + timedelta(days=i)).strftime("%Y%m%d") for i in range((ed - sd).days + 1)]; [out.append(elabora(ln, LEGHE.get(ln), ev, stg)) for ln in sel for stg in (get_st(LEGHE.get(ln)),) for ds in dl for r in (requests.get(f"{SITE}/{LEGHE.get(ln)}/scoreboard?dates={ds}", headers=HDR, timeout=8),) if r.status_code == 200 for ev in r.json().get("events", list())]; return [x for x in out if x]
st.title("⚽ Pronostici & Sistemi Automatici")
sb = st.sidebar; tut = sb.checkbox("Tutte le Competizioni", value=True)
sel = list(LEGHE.keys()) if tut else sb.multiselect("Leghe/Coppe", list(LEGHE.keys()), default=("Serie A", "Premier League"))
oggi = datetime.now().date()
dr = sb.date_input("Date", value=(oggi - timedelta(days=1), oggi + timedelta(days=4)), max_value=oggi + timedelta(days=30))
av = sb.button("Aggiorna", type="primary", use_container_width=True)
ds, de = dr if isinstance(dr, tuple) and len(dr) == 2 else (oggi, oggi)
st.session_state.update({"dp": fetch(sel, ds, de)}) if ("dp" not in st.session_state or av) else None
pts = st.session_state.get("dp", list())
st.warning("Nessuna partita trovata.") if not pts else None
st.stop() if not pts else None
t1, t2, t3, t4, t5 = st.tabs(("📋 Giocate & Live", "🔥 Multipla & Doppie", "🎯 Sistemi", "👟 Marcatori", "📊 Resa"))
def card(p): c1, c2 = st.container(border=True).columns((3, 2)); bg = " • ✅ PRESA" if p.get("ok") is True else (" • ❌ PERSA" if p.get("ok") is False else ""); c1.markdown(f"{p.get('Partita')}{bg}\n\n{p.get('Lega')} • {p.get('Data')} • {p.get('lv']}"); c2.markdown(f"{p.get('bk')}\n\nProb: {p.get('bp'):.1%} - Quota: @{p.get('q')}")
[card(p) for p in pts]
tm = topn(sorted((p for p in pts if p.get("st") != "post"), key=lambda x: x.get("bp"), reverse=True) or sorted(pts, key=lambda x: x.get("bp"), reverse=True), 5)
qt = math.prod(m.get("q") for m in tm); pt = math.prod(m.get("bp") for m in tm)
[t2.write(f"- {m.get('Partita')} ({m.get('Lega')}) → {m.get('bk')} ({m.get('bp'):.1%} @ {m.get('q']})") for m in tm]
t2.success(f"Multipla Totale: {pt:.1%} - Quota: @{qt:.2f}")
ls = t2.selectbox("Singola Lega", sorted(list(set(p.get("Lega") for p in pts))))
[t2.write(f"- {m.get('Partita')} → {m.get('bk')} ({m.get('bp'):.1%} @ {m.get('q']})") for m in topn(sorted((p for p in pts if p.get("Lega") == ls), key=lambda x: x.get("bp"), reverse=True), 4)]
[t2.info(f"Doppia: {a.get('Partita')} ({a.get('bk')}) + {b.get('Partita')} ({b.get('bk')}) → *{(a.get('bp')b.get('bp')):.1%} - @{round(a.get('q')*b.get('q'), 2)}") for a, b in topn(combinations(topn(sorted((p for p in pts if p.get("st") != "post"), key=lambda x: x.get("bp"), reverse=True), 4), 2), 3)]
ca, cb, cc = t3.columns(3)
ca.markdown("### ⚖️ Le 3 X")
[ca.write(f"- {x.get('Partita')} → X ({x.get('px'):.1%})") for x in topn(sorted(pts, key=lambda k: k.get("px"), reverse=True), 3)]
cb.markdown("### 🎯 Esatti 3×3")
[cb.write(f"- {re.get('Partita')}: " + " • ".join(tuple(f"{primo(r)} ({tuple(r):.1%})" for r in re.get("es")))) for re in topn(sorted(pts, key=lambda k: tuple(primo(k.get("es"))), reverse=True), 3)]
cc.markdown("### 🧩 Integrale (8 Colonne)")
[cc.write(f"- {si.get('Partita')} → FISSA: {si.get('bk')} ({si.get('bp'):.1%})" if idx < 2 else f"- {si.get('Partita')} → DOPPIA: {si.get('bk')} ({si.get('bp'):.1%}) + {si.get('sbk')} ({si.get('sp'):.1%})") for idx, si in enumerate(topn(sorted(pts, key=lambda k: k.get("bp"), reverse=True), 5))]
lm = [{"Giocatore": nm, "Squadra": sq, "Partita": m.get("Partita"), "Prob %": f"{pg:.1%}", "Quota": round(1 / pg, 2), "_s": pg} for m in topn(sorted(pts, key=lambda x: max(x.get("lh"), x.get("la")), reverse=True), 5) for gl, sq, xg in (((get_sc(m.get("Slug"), m.get("h_id")), m.get("Casa"), m.get("lh")) if m.get("lh") >= m.get("la") else (get_sc(m.get("Slug"), m.get("a_id")), m.get("Trasferta"), m.get("la"])),) for idx, nm in enumerate(topn(gl, 2)) for pg in (min(0.65, max(0.18, (xg * 0.28) - (idx * 0.05))),)]
t4.dataframe(pd.DataFrame(topn(sorted(lm, key=lambda x: x.get("_s"), reverse=True), 6)).drop(columns=("_s",), errors="ignore"), use_container_width=True, hide_index=True)
conc = tuple(p for p in pts if p.get("st") == "post")
ok_t = sum(1 for p in conc if p.get("ok"))
t5.info("Nessuna partita conclusa nelle date scelte.") if not conc else t5.metric("Giocate Principali Azzeccate", f"{ok_t} / {len(conc)}", f"{(ok_t/len(conc)):.1%}")
cats = (("Giocata Consigliata", lambda p: p.get("ok")), ("Segno 1X2 migliore", lambda p: ver(max("1 X 2".split(), key=lambda k: p.get("rl").get(k)), p.get("sh"), p.get("sa"))), ("Doppia Chance migliore", lambda p: ver(max("1X X2".split(), key=lambda k: p.get("rl").get(k)), p.get("sh"), p.get("sa"))), ("Over/Under 2.5 migliore", lambda p: ver(max(("Over 2.5", "Under 2.5"), key=lambda k: p.get("rl").get(k)), p.get("sh"), p.get("sa"))), ("Gol/NoGol migliore", lambda p: ver(max(("Gol", "NoGol"), key=lambda k: p.get("rl").get(k)), p.get("sh"), p.get("sa"))), ("Risultati Esatti (Top 3)", lambda p: f"{p.get('sh')}-{p.get('sa')}" in tuple(primo(r) for r in p.get("es"))))
t5.dataframe(pd.DataFrame(tuple({"Categoria": n, "Presi": f"{sum(1 for p in conc if fn(p))} / {len(conc)}", "Resa %": f"{(sum(1 for p in conc if fn(p))/len(conc)):.1%}"} for n, fn in cats)), use_container_width=True, hide_index=True) if conc else None
