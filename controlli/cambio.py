#!/usr/bin/env python3
"""
TURNI ARESE · controllo del cambio turno
----------------------------------------
Apre l'app in MODALITÀ PROVA (dati finti, niente Firebase) con data e ora fisse e passa da tutte le finestre del cambio turno:
  la scelta iniziale, Scambio facile, Scambio manuale (orari e linguette), Appuntamento, Mi metto a riposo, Lavoro quel giorno
  e la sezione «Cambi turno» di Messaggi del responsabile (chiusa sulle Nuove e con una richiesta aperta),
su telefono piccolo (320, scuro), telefono (360, scuro) e telefono (390, chiaro). Per ogni schermata controlla:
  - errori JavaScript
  - parti che escono dallo schermo, pagina più larga dello schermo, scritte sovrapposte (come controllo.py)
  - testi tagliati, anche dentro bottoni e linguette con i puntini «…»
  - aspetto cambiato rispetto ai riferimenti approvati (controlli/riferimenti/cambio): confronto pixel per pixel

Uso (dalla cartella del repository):
  python3 controlli/cambio.py --out /percorso/cartella-report      controllo (scrive report-cambio.md e report-cambio.json)
  python3 controlli/cambio.py --aggiorna                           dopo un cambio di aspetto approvato: salva i nuovi riferimenti
Non tocca i dati veri: i nomi sono inventati.
"""
import argparse, datetime, json, os, re, shutil, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controllo as C

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RIF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "riferimenti", "cambio")
TODAY = datetime.date(2026, 12, 7)          # lunedì: con data e ora fisse le schermate sono sempre uguali
VARIANTI = [(320, 640, "dark"), (360, 780, "dark"), (390, 844, "light")]
SOGLIA = 0.004                              # più dello 0,4% di pixel diversi = aspetto cambiato

CUT_JS = r"""
(sel) => {
  const root = document.querySelector(sel); if (!root) return [];
  const nm = el => { const p = el.parentElement; const one = e => e.tagName.toLowerCase() + [...e.classList].slice(0, 2).map(c => '.' + c).join(''); return (p ? one(p) + ' > ' : '') + one(el); };
  const out = [];
  for (const el of root.querySelectorAll('*')){
    if (el.closest('svg') || ['input','select','textarea','option'].includes(el.tagName.toLowerCase())) continue;
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    if (!r.width || !r.height || cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const hid = cs.textOverflow === 'ellipsis' || cs.overflowX === 'hidden' || cs.overflowX === 'clip';
    if (hid && el.scrollWidth > el.clientWidth + 1) out.push({tipo: 'testo tagliato', dove: nm(el), testo: (el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 60), dettaglio: el.scrollWidth + 'px in ' + el.clientWidth + 'px'});
  }
  return out;
}
"""
AMBIENTE_JS = r"""
() => { const c = document.createElement('canvas').getContext('2d'), r = {};
  for (const [k, w, sel] of [['testo', '700 16px', 'body'], ['titoli', '800 22px', 'h1,h2']]){
    const f = getComputedStyle(document.querySelector(sel) || document.body).fontFamily; c.font = w + ' ' + f;
    r[k] = Math.round(c.measureText('Turni dei colleghi · Appuntamento 0123456789 àèìòù').width * 100) / 100; }
  r.browser = (navigator.userAgent.match(/Chrome\/(\d+)/) || [])[1] || '?'; return r; }
"""

def dati():
    """i dati finti di controllo.py, più una settimana fatta apposta per avere tutte le finestre piene"""
    db, users = C.seed(TODAY)
    D = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()
    T = lambda s, e, d="tel", g=None: dict(s=s, e=e, d=d, **({"g": g} if g else {}))
    # martedì 8: Maria lavora 6 h; Jo come lei (scambio facile), Massimiliano di pomeriggio (scambi suggeriti), Gabriele 8 h, Anna a riposo
    db[f"shifts/{D(1)}"]["rows"].update({"usr": [T("09:00", "13:00"), T("13:30", "15:30")], "jo": [T("09:00", "13:00"), T("13:30", "15:30")],
        "max": [T("14:00", "20:00")], "gab": [T("10:00", "14:00"), T("14:30", "18:30")], "ann": [], "adm": [T("15:00", "21:00")]})
    # mercoledì 9: Maria a riposo (Lavoro quel giorno); Jo e Anna lavorano
    db[f"shifts/{D(2)}"]["rows"].update({"usr": [], "jo": [T("09:00", "15:00")], "ann": [T("10:00", "16:00")], "max": [T("15:00", "21:00")]})
    # richieste per la sezione Cambi turno di Messaggi
    at = lambda h: (datetime.datetime(2026, 12, 7, 9, 0) - datetime.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    def cx(i, sid, n, **k):
        d = {"uid": "u-" + sid, "staffId": sid, "name": sid, "date": D(n), "mot": "Altro", "nota": "", "status": "attesa", "at": at(30 - i)}; d.update(k); db[f"cambi/c{i}"] = d
    cx(1, "jo", 1, kind="scambio", withId="max", **{"from": [T("09:00", "13:00"), T("13:30", "15:30")], "to": [T("14:00", "20:00")], "withFrom": [T("14:00", "20:00")], "withTo": [T("09:00", "13:00"), T("13:30", "15:30")]})
    cx(2, "ele", 2, kind="orari", mot="Copertura reparto", **{"from": [T("10:00", "14:00", "srv")], "to": [T("10:00", "15:00", "srv")]})
    cx(3, "ann", 3, kind="scambio", rest=True, withId="gab", date2=D(5), **{"from": [T("09:00", "13:00")], "to": [], "withFrom": [], "withTo": [T("09:00", "13:00")], "from2": [], "to2": [T("14:00", "18:00")], "withFrom2": [T("14:00", "18:00")], "withTo2": []})
    cx(4, "fra", -1, kind="orari", status="ok", decisoAt=at(20), **{"from": [T("15:30", "21:30", "srv")], "to": [T("14:30", "20:30", "srv")]})
    cx(5, "max", -2, kind="scambio", status="no", decisoAt=at(40), withId="gab", **{"from": [T("09:00", "13:00")], "to": [T("14:00", "18:00")], "withFrom": [T("14:00", "18:00")], "withTo": [T("09:00", "13:00")]})
    return db, users

def confronta(png, rif, diff_path):
    from PIL import Image, ImageChops
    a, b = Image.open(rif).convert("RGB"), Image.open(png).convert("RGB")
    if a.size != b.size: return {"esito": "cambiata", "dettaglio": f"dimensioni {b.size[0]}×{b.size[1]} invece di {a.size[0]}×{a.size[1]}"}
    d = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 40 else 0)
    n = sum(1 for v in d.getdata() if v); frac = n / (a.size[0] * a.size[1])
    if frac <= SOGLIA: return {"esito": "uguale", "pixel": round(frac * 100, 3)}
    red = Image.new("RGB", a.size, (255, 40, 60)); over = Image.composite(red, b, d)
    o = Image.new("RGB", (a.size[0] * 2 + 30, a.size[1]), (22, 26, 34)); o.paste(a, (0, 0)); o.paste(over, (a.size[0] + 30, 0)); o.save(diff_path)
    return {"esito": "cambiata", "pixel": round(frac * 100, 2), "zona": list(d.getbbox() or []), "dettaglio": f"{round(frac * 100, 2)}% dei pixel diversi"}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "turni-controllo"))
    ap.add_argument("--aggiorna", action="store_true", help="salva le schermate come nuovi riferimenti approvati"); a = ap.parse_args()
    out = os.path.abspath(a.out); sh_dir = os.path.join(out, "schermate-cambio"); os.makedirs(sh_dir, exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
        from zoneinfo import ZoneInfo
    except ImportError:
        print("Manca playwright per Python"); sys.exit(2)
    tmp = tempfile.mkdtemp(prefix="turni-cambio-")
    for f in os.listdir(ROOT):
        if f.startswith(".") or f == "controlli": continue
        src = os.path.join(ROOT, f); (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, os.path.join(tmp, f))
    open(os.path.join(tmp, "firebase-config.js"), "w").write('window.TURNI_CONFIG = {firebase: {apiKey: ""}, push: ""};\n')
    open(os.path.join(tmp, "blank.txt"), "w").write("ok")
    srv, base = C.serve(tmp)
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read(); m = re.search(r'turni-(\d{4}\.\d{2}\.\d{2}-\d+)', sw)
    rep = {"versione": m.group(1) if m else "?", "errori_js": [], "problemi": [], "schermate": [], "confronto": {"fatto": False, "uguali": 0, "cambiate": 0, "nota": ""}}
    db, users = dati(); NOW = datetime.datetime(2026, 12, 7, 10, 0, tzinfo=ZoneInfo("Europe/Rome"))
    amb = None
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h, mode in VARIANTI:
            for who in ["collega", "responsabile"]:
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, locale="it-IT", timezone_id="Europe/Rome", service_workers="block", is_mobile=True, has_touch=True)
                ctx.route(re.compile(r"https://(fonts\.(googleapis|gstatic)|www\.gstatic)\.com/.*"), lambda r: r.abort()); ctx.clock.set_fixed_time(NOW)
                pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e, errs=errs: errs.append(str(e))); pg.goto(base + "blank.txt")
                pg.evaluate("([db, auth, m]) => { localStorage.clear(); localStorage.setItem('turni-demo-db', JSON.stringify(db)); localStorage.setItem('turni-demo-auth', JSON.stringify(auth)); localStorage.setItem('ui-mode', m); }",
                            [db, {"users": users, "current": "u-usr@prova.test" if who == "collega" else "u-adm@prova.test"}, mode])
                CALM = "#tabbar,.toast{display:none!important} *,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important}"
                def shot(name, sel):
                    pg.wait_for_timeout(450); el = pg.query_selector(sel)
                    if not el: rep["problemi"].append({"tipo": "schermata non aperta", "dove": f"{w} {mode} {name}"}); return
                    fn = f"{w}-{mode}-{name}.png"; el.screenshot(path=os.path.join(sh_dir, fn))
                    try:
                        from PIL import Image; Image.open(os.path.join(sh_dir, fn)).save(os.path.join(sh_dir, fn), optimize=True)
                    except Exception: pass
                    seen, pr = set(), []
                    for x in pg.evaluate(CUT_JS, sel) + pg.evaluate(C.AUDIT_JS):     # un solo avviso per elemento
                        k = (x.get("dove"), x.get("testo"))
                        if k in seen: continue
                        seen.add(k); pr.append(dict(x, dove=f"{w} {mode} {name} · " + x.get("dove", "")))
                    rep["problemi"] += pr; rep["schermate"].append({"nome": fn, "problemi": len(pr)})
                try:
                    if who == "collega":
                        pg.goto(base + "#me"); pg.wait_for_selector(".me-hero", timeout=15000); pg.wait_for_timeout(700); pg.add_style_tag(content=CALM)
                        nonlocal_amb = pg.evaluate(AMBIENTE_JS)
                        if amb is None: amb = nonlocal_amb
                        pg.click('[data-act="me-dnext"]'); pg.wait_for_timeout(450); pg.click(".cx-fab"); pg.wait_for_selector(".cx-sh")
                        shot("1-scelta", "#sheet")
                        pg.click('.cx-sh [data-act="cx-swap"]'); shot("2-scambio-facile", "#sheet")
                        pg.click('.cx-sh [data-act="cx-back"]'); pg.wait_for_timeout(300); pg.click('.cx-sh [data-act="cx-own"]'); shot("3-scambio-manuale", "#sheet")
                        pg.evaluate("() => { const s = document.querySelector('#sheet'), e = document.querySelector('.cx-sh .cx-seg'); if (s && e) s.scrollTop = e.offsetTop - 80; }"); shot("4-linguette", "#sheet")
                        pg.click('.cx-sh [data-act="cx-tab"][data-t="app"]'); pg.evaluate("() => { const s = document.querySelector('#sheet'), e = document.querySelector('.cx-sh .cx-seg'); if (s && e) s.scrollTop = e.offsetTop - 80; }"); shot("5-appuntamento", "#sheet")
                        pg.click('.cx-sh [data-act="cx-back"]'); pg.wait_for_timeout(300); pg.click('.cx-sh [data-act="cx-rest"]'); shot("6-mi-metto-a-riposo", "#sheet")
                        pg.click('.cx-sh [data-act="cx-close"]'); pg.wait_for_timeout(400); pg.click('[data-act="me-dnext"]'); pg.wait_for_timeout(450); pg.click(".cx-fab"); pg.wait_for_selector(".cx-sh"); pg.wait_for_timeout(300)
                        pg.click('.cx-sh [data-act="cx-own"]'); shot("7-lavoro-quel-giorno", "#sheet")
                    else:
                        pg.goto(base + "#msg"); pg.wait_for_selector(".cxm", timeout=15000); pg.wait_for_timeout(700); pg.add_style_tag(content=CALM)
                        pg.evaluate("() => document.querySelector('.cxm').scrollIntoView({block: 'start'})"); shot("8-messaggi", ".cxm")
                        pg.click('.cxm [data-act="cxm-open"][data-id="c1"]'); pg.evaluate("() => document.querySelector('.cxm').scrollIntoView({block: 'start'})"); shot("9-messaggi-aperta", ".cxm")
                except Exception as e:
                    rep["problemi"].append({"tipo": "il controllo si è fermato", "dove": f"{w} {mode} {who}", "dettaglio": str(e).splitlines()[0][:200]})
                rep["errori_js"] += [f"{w} {mode} {who}: {x}" for x in errs]
                ctx.close()
        b.close()
    srv.shutdown()
    # confronto con i riferimenti approvati
    amb_rif = os.path.join(RIF, "ambiente.json")
    if a.aggiorna:
        os.makedirs(RIF, exist_ok=True)
        for f in os.listdir(RIF):
            if f.endswith(".png"): os.remove(os.path.join(RIF, f))
        for s in rep["schermate"]: shutil.copy2(os.path.join(sh_dir, s["nome"]), os.path.join(RIF, s["nome"]))
        json.dump({"ambiente": amb, "versione": rep["versione"], "salvati": datetime.date.today().isoformat()}, open(amb_rif, "w"), indent=1)
        rep["confronto"]["nota"] = f"riferimenti aggiornati: {len(rep['schermate'])} schermate"
    elif not os.path.exists(amb_rif):
        rep["confronto"]["nota"] = "nessun riferimento salvato: confronto non fatto"
    else:
        ref = json.load(open(amb_rif))
        if ref.get("ambiente") != amb:
            rep["confronto"]["nota"] = f"caratteri o browser diversi da quando sono stati salvati i riferimenti ({ref.get('ambiente')} invece di {amb}): confronto non fatto, non è un problema dell'app"
        else:
            rep["confronto"]["fatto"] = True; rep["confronto"]["rif_versione"] = ref.get("versione")
            for s in rep["schermate"]:
                rf = os.path.join(RIF, s["nome"])
                if not os.path.exists(rf): s["confronto"] = "nuova (manca il riferimento)"; continue
                c = confronta(os.path.join(sh_dir, s["nome"]), rf, os.path.join(out, "cambio-diff-" + s["nome"])); s["confronto"] = c["esito"]
                if c["esito"] == "uguale": rep["confronto"]["uguali"] += 1
                else:
                    rep["confronto"]["cambiate"] += 1
                    rep["problemi"].append({"tipo": "aspetto cambiato rispetto alla versione approvata", "dove": s["nome"], "dettaglio": c["dettaglio"] + f" (riferimento della versione {ref.get('versione')}); confronto in cambio-diff-{s['nome']}"})
    # report
    json.dump(rep, open(os.path.join(out, "report-cambio.json"), "w"), ensure_ascii=False, indent=1)
    cf = rep["confronto"]
    lines = [f"# Controllo del cambio turno · versione {rep['versione']}", "",
             f"Errori JavaScript: {len(rep['errori_js'])}  ·  Problemi: {len(rep['problemi'])}  ·  Schermate: {len(rep['schermate'])}  ·  "
             + (f"Confronto con i riferimenti (versione {cf.get('rif_versione')}): {cf['uguali']} uguali, {cf['cambiate']} cambiate" if cf["fatto"] else f"Confronto: {cf['nota']}"), ""]
    if rep["errori_js"]: lines += ["## Errori JavaScript", *[f"- {e}" for e in rep["errori_js"][:20]], ""]
    if rep["problemi"]:
        lines += ["## Problemi"]
        for x in rep["problemi"][:60]: lines.append(f"- **{x['tipo']}** · {x.get('dove', '')}" + (f" · «{x['testo']}»" if x.get("testo") else "") + (f" · {x['dettaglio']}" if x.get("dettaglio") else ""))
        lines.append("")
    lines += ["## Schermate", *[f"- {s['nome']}: {s['problemi']} problemi" + (f" · {s['confronto']}" if s.get("confronto") else "") for s in rep["schermate"]]]
    open(os.path.join(out, "report-cambio.md"), "w").write("\n".join(lines) + "\n")
    print(lines[2]); print("Report:", os.path.join(out, "report-cambio.md"))

if __name__ == "__main__":
    main()
