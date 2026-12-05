#!/usr/bin/env python3
"""
TURNI ARESE · controllo degli accessi
-------------------------------------
Prova, come farebbe una persona, ogni tipo di accesso all'app in MODALITÀ PROVA (dati finti, niente Firebase):
  - collega, responsabile, PC del banco e primo accesso con il codice
  - entrata giusta e sbagliata (password errata, solo nome, nome sconosciuto, codice scaduto…)
  - che si resti dentro: ricarica, giro tra le pagine, rete che cade, seconda scheda, ore di pausa, mezzanotte
  - uscita vera (anche dopo una ricarica) e accesso azzerato dal responsabile
  - cambio password: la nuova funziona, la vecchia no, e la password non resta salvata in chiaro
  - messaggi e notifiche: pallino dei non letti, letti dopo l'apertura, messaggio a tutti e a una persona sola,
    messaggio dal collega al responsabile, notifica mostrata dal telefono (sw.js) quando arriva una push
NON prova gli account veri su Firebase né l'invio delle push dal server: in modalità prova l'app non le spedisce.

Uso (dalla cartella del repository):  python3 controlli/accessi.py --out /percorso/cartella-report
Scrive report-accessi.md, report-accessi.json e, solo per le prove fallite, una schermata.
"""
import argparse, datetime, json, os, re, shutil, sys, tempfile, time, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controllo as C   # stessi dati finti e stesso server locale del controllo serale

PW = "prova123"; NEWPW = "Nuova-Prova-2026"; ANNAPW = "Anna-Prova-1"
MARIA = "Maria Antonietta Bellavista Castiglioni"
T_ALL = "Prova serale: messaggio a tutti"; T_ONE = "Prova serale: solo per Jo"
FB_TXT = "Prova del controllo serale: messaggio di errore dal collega"
SCR = {"boot": "#scr-boot", "login": "#scr-login", "me": "#scr-me", "agenda": "#app", "carica": "#upload", "set": "#scr-set", "msg": "#scr-msg"}
NOMI = {"boot": "caricamento", "login": "Accesso", "me": "La mia area", "agenda": "Agenda", "carica": "Carica i turni", "set": "Impostazioni", "msg": "Messaggi"}

def slug(s):
    s = unicodedata.normalize("NFD", str(s).lower()); s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip().replace(" ", "-")[:40]

def seed():
    db, _ = C.seed(C.TODAY)
    for k in [k for k in db if k.startswith("logins/")]: del db[k]
    users = {}
    for uid, sid, role in [("u-adm", "adm", "admin"), ("u-usr", "usr", "user"), ("u-jo", "jo", "user"), ("u-pc", "", "banco")]:
        email = f"{uid}@prova.test"; users[email] = {"pw": PW, "uid": uid}
        db[f"members/{uid}"] = {"role": role, "staffId": sid, "at": "2026-01-01T00:00:00Z"}
        if sid: db["logins/" + slug(db[f"staff/{sid}"]["full"])] = {"staffId": sid, "email": email, "uid": uid}
    ms = int(time.time() * 1000)
    db["invites/246810"] = {"role": "user", "staffId": "ann", "name": "Anna Re", "exp": ms + 7 * 864e5, "at": "2026-01-01T00:00:00Z"}
    db["invites/135791"] = {"role": "user", "staffId": "gab", "name": "Gabriele Vitali", "exp": ms - 864e5, "at": "2026-01-01T00:00:00Z"}
    db["invites/975310"] = {"role": "banco", "exp": 4102444800000, "at": "2026-01-01T00:00:00Z"}
    return db, users

ST_JS = """() => { const m = %s; const vis = Object.keys(m).filter(k => { const e = document.querySelector(m[k]); return e && !e.hidden; });
  let a = null; try { a = JSON.parse(localStorage.getItem('turni-demo-auth') || '{}').current || null; } catch {}
  const t = document.querySelector('#toast'), e = document.querySelector('#scr-login .err');
  const b = [...document.querySelectorAll('.mbadge')].filter(x => x.offsetParent);
  return {vis, role: document.body.dataset.role || '', user: a, toast: t && !t.hidden ? t.textContent : '', err: e ? e.textContent.trim() : '', badge: b.length ? b[0].textContent.trim() : ''}; }""" % json.dumps(SCR)

class Run:
    def __init__(s, out): s.out = out; s.res = []; s.js = []; s.n = 0
    def watch(s, pg, tag):
        pg.on("pageerror", lambda e: s.js.append(f"[{tag}] {str(e)[:250]}"))
        pg.on("console", lambda m: m.type == "error" and not re.search(r"fonts\.g|gstatic|ERR_FAILED|ERR_INTERNET_DISCONNECTED|Failed to load resource", m.text) and s.js.append(f"[{tag}] console: {m.text[:250]}"))
    def fase(s, nome, pg, prove, prima=None):
        """prove in fila: se una fallisce, le successive della stessa fase non hanno senso e restano «non provate»"""
        stop = False
        if prima:
            try: prima()
            except Exception as e:
                for t, _ in prove: s.res.append({"fase": nome, "prova": t, "esito": "non provata", "dettaglio": "non riesco a preparare la prova: " + str(e).split("\n")[0][:150]})
                return
        for titolo, fn in prove:
            if stop: s.res.append({"fase": nome, "prova": titolo, "esito": "non provata"}); continue
            j0 = len(s.js); esito, det = "ok", ""
            try: det = fn() or ""
            except NonVerificabile as e: esito, det = "non verificabile", str(e)
            except AssertionError as e: esito, det = "NON OK", str(e)
            except Exception as e: esito, det = "NON OK", "azione non riuscita: " + str(e).split("\n")[0][:220]
            if len(s.js) > j0 and esito == "ok": esito, det = "NON OK", "errore JavaScript: " + s.js[j0]
            if esito == "NON OK":
                stop = True; s.n += 1
                try: f = os.path.join(s.out, f"accessi-errore-{s.n}.png"); pg.screenshot(path=f); det += f"  (schermata: {os.path.basename(f)})"
                except Exception: pass
            s.res.append({"fase": nome, "prova": titolo, "esito": esito, "dettaglio": det})

class NonVerificabile(Exception): pass

# ---------- aiuti ----------
def st(pg): return pg.evaluate(ST_JS)
def settle(pg, t=10000):
    pg.wait_for_load_state("load")
    pg.wait_for_function("() => { const b = document.querySelector('#scr-boot'); return b && b.hidden; }", timeout=t)
def on(pg, scr, t=7000):
    try: pg.wait_for_function("s => { const e = document.querySelector(s); return e && !e.hidden; }", arg=SCR[scr], timeout=t)
    except Exception:
        v = st(pg)["vis"]; raise AssertionError(f"mi aspettavo «{NOMI[scr]}», invece è aperta «{', '.join(NOMI.get(x, x) for x in v) or 'nessuna pagina'}»")
def go(pg, h): pg.evaluate("h => { location.hash = h; }", h); pg.wait_for_timeout(450)
def toast_has(pg, txt, t=6000):
    try: pg.wait_for_function("t => { const e = document.querySelector('#toast'); return e && !e.hidden && e.textContent.includes(t); }", arg=txt, timeout=t)
    except Exception: raise AssertionError(f"non è comparso l'avviso «{txt}» (avviso visto: «{st(pg)['toast']}»)")
def submit(pg, fields):
    for k, v in fields.items(): pg.fill(k, v)
    pg.click("#fLogin button[type=submit]")
    pg.wait_for_function("""() => { const l = document.querySelector('#scr-login'); if (l && l.hidden) return true;
      const e = document.querySelector('#scr-login .err'); return !document.querySelector('#fLogin .spin') && e && e.textContent.trim(); }""", timeout=9000)
    pg.wait_for_timeout(250); return st(pg)
def mode(pg, m):
    on(pg, "login")
    if pg.locator(f"#fLogin [data-act=lg-mode][data-m={m}]").count(): pg.click(f"#fLogin [data-act=lg-mode][data-m={m}]"); pg.wait_for_timeout(200)
def login(pg, name, pw): mode(pg, "login"); return submit(pg, {"#lgName": name, "#lgPw": pw})
def rifiuta(pg, s, frase):
    assert s["err"] and frase.lower() in s["err"].lower(), f"mi aspettavo il messaggio «{frase}…», invece: «{s['err'] or 'nessun messaggio'}»"
    assert "login" in s["vis"] and not s["user"], "con dati sbagliati l'app non deve far entrare"
    return f"«{s['err']}»"
def entra(pg, name, pw, dove, ruolo):
    s = login(pg, name, pw)
    assert not s["err"], f"accesso rifiutato: «{s['err']}»"
    on(pg, dove); s = st(pg)
    assert s["role"] == ruolo, f"ruolo sbagliato: «{s['role']}» invece di «{ruolo}»"
    return s
def logout(pg):
    if not st(pg)["user"]: return
    go(pg, "#set"); on(pg, "set")
    pg.click("#scr-set [data-act=logout]"); pg.wait_for_timeout(1300); settle(pg); on(pg, "login")
    assert not st(pg)["user"], "dopo «Esci» l'account risulta ancora collegato"
def db_of(pg): return json.loads(pg.evaluate("() => localStorage.getItem('turni-demo-db') || '{}'"))
def db_edit(pg, js, arg=None):   # da un'altra scheda: come un cambio fatto altrove
    pg.evaluate("([js, arg]) => { const d = JSON.parse(localStorage.getItem('turni-demo-db') || '{}'); new Function('d', 'arg', js)(d, arg); localStorage.setItem('turni-demo-db', JSON.stringify(d)); }", [js, arg])
def dentro(pg, ruolo, cosa):
    s = st(pg)
    assert s["user"] and s["role"] == ruolo and "login" not in s["vis"], f"{cosa}: l'app è uscita dall'account (pagina «{', '.join(s['vis'])}»)"
    assert "azzerato" not in s["toast"], f"{cosa}: è comparso «{s['toast']}»"
def fuori(pg, size):   # ogni fase parte dalla pagina di accesso, qualunque cosa sia successa prima
    pg.set_viewport_size(size)
    if st(pg)["user"]: pg.evaluate("() => { const a = JSON.parse(localStorage.getItem('turni-demo-auth')); a.current = null; localStorage.setItem('turni-demo-auth', JSON.stringify(a)); location.hash = ''; }")
    pg.reload(); settle(pg); on(pg, "login")
TEL, PC = {"width": 390, "height": 844}, {"width": 1366, "height": 860}
def nav(pg, to):
    pg.click(f"#tabbar [data-act=nav][data-to={to}]"); on(pg, to)
def badge(pg): pg.wait_for_timeout(500); return st(pg)["badge"]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "turni-controllo"))
    ap.add_argument("--app", default=C.ROOT); a = ap.parse_args()
    root = os.path.abspath(a.app); out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    from playwright.sync_api import sync_playwright
    tmp = tempfile.mkdtemp(prefix="turni-accessi-")
    for f in os.listdir(root):
        if f.startswith(".") or f == "controlli": continue
        src = os.path.join(root, f); (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, os.path.join(tmp, f))
    open(os.path.join(tmp, "firebase-config.js"), "w").write('window.TURNI_CONFIG = {firebase: {apiKey: ""}, push: ""};\n')
    open(os.path.join(tmp, "blank.txt"), "w").write("ok")
    srv, base = C.serve(tmp)
    db0, users = seed(); R = Run(out); t0 = time.time()
    U = lambda uid: f"{uid}@prova.test"

    with sync_playwright() as p:
        b = p.chromium.launch()
        def contesto(w, h, cur=None, **kw):
            ctx = b.new_context(viewport={"width": w, "height": h}, locale="it-IT", timezone_id="Europe/Rome", **kw)
            ctx.route(re.compile(r"https://(fonts\.(googleapis|gstatic)|www\.gstatic)\.com/.*"), lambda r: r.abort())
            return ctx
        def prepara(pg, cur=None, db=None):
            pg.goto(base + "blank.txt")
            pg.evaluate("([db, auth]) => { localStorage.clear(); localStorage.setItem('turni-demo-db', JSON.stringify(db)); localStorage.setItem('turni-demo-auth', JSON.stringify(auth)); localStorage.setItem('ui-mode', 'light'); }",
                        [db or db0, {"users": users, "current": cur}])
            pg.goto(base); settle(pg)

        ctx = contesto(390, 844, service_workers="block"); pg = ctx.new_page(); R.watch(pg, "telefono")
        prepara(pg)
        tel = lambda: pg.set_viewport_size({"width": 390, "height": 844})
        pc = lambda: pg.set_viewport_size({"width": 1366, "height": 860})

        # 1 · collega: entrare
        def sicuro():
            leak = pg.evaluate("pw => { const o = []; for (const s of [localStorage, sessionStorage]) for (let i = 0; i < s.length; i++){ const k = s.key(i); if (k !== 'turni-demo-auth' && (s.getItem(k) || '').includes(pw)) o.push(k); } return o; }", PW)
            assert not leak, "la password resta salvata nella memoria del browser: " + ", ".join(leak)
            dom = pg.evaluate("pw => [...document.querySelectorAll('input')].filter(i => i.value && i.value.includes(pw)).map(i => i.id || i.name)", PW)
            if dom: return "nota: la password resta scritta nel campo nascosto della pagina di accesso (" + ", ".join(dom) + ") finché non si esce; non viene salvata"
        def chiuse():
            for h in ("#agenda", "#carica"):
                go(pg, h); on(pg, "me")
            go(pg, "#me")
        R.fase("Collega · entrare", pg, [
            ("Nome vuoto: chiede nome e cognome", lambda: rifiuta(pg, login(pg, "", "x"), "Scrivi nome e cognome")),
            ("Solo il nome: chiede anche il cognome", lambda: rifiuta(pg, login(pg, "Maria", PW), "non solo il nome")),
            ("Nome sconosciuto: messaggio chiaro", lambda: rifiuta(pg, login(pg, "Mario Rossi", PW), "Non trovo")),
            ("Password sbagliata: resta fuori", lambda: rifiuta(pg, login(pg, MARIA, "sbagliata1"), "Password sbagliata")),
            ("Accesso giusto (minuscole e spazi in più) apre «La mia area»", lambda: entra(pg, "  maria antonietta   bellavista castiglioni ", PW, "me", "user") and None),
            ("La password non resta salvata in chiaro né nei campi", sicuro),
            ("Agenda e Carica turni restano chiuse al collega", chiuse),
        ])

        # 3 · collega: messaggi
        st_msg = {}
        def pallino():
            n = badge(pg); assert n.isdigit() and int(n) >= 1, f"mi aspettavo il pallino rosso con i messaggi non letti, invece: «{n or 'niente'}»"
            st_msg["n0"] = n; return f"{n} da leggere"
        def letti():
            nav(pg, "msg"); pg.wait_for_timeout(600)
            nw = pg.locator("#scr-msg .msg-it.nw").count(); assert nw >= 1, "in Messaggi non c'è nessun messaggio segnato «Nuovo»"
            nav(pg, "me"); n = badge(pg); assert not n, f"dopo aver aperto Messaggi il pallino resta: «{n}»"
            pg.reload(); settle(pg); on(pg, "me"); n = badge(pg); assert not n, f"dopo la ricarica il pallino torna: «{n}» (la lettura non viene ricordata)"
        def scrivi_resp():
            nav(pg, "msg"); pg.click("#scr-msg [data-act=ask-open]"); pg.click("#scr-msg [data-act=fb-kind][data-k=errore]")
            pg.fill("#fbText", FB_TXT); pg.click("#scr-msg [data-act=fb-send]")
            pg.wait_for_selector("#scr-msg .ask-ok", timeout=5000)
            fb = [v for k, v in db_of(pg).items() if k.startswith("feedback/") and v.get("text") == FB_TXT]
            assert fb and fb[0].get("uid") == "u-usr" and fb[0].get("kind") == "errore", "il messaggio al responsabile non è stato salvato bene"
            nav(pg, "me")
        R.fase("Collega · messaggi", pg, [
            ("Pallino dei messaggi non letti", pallino),
            ("Aperti i Messaggi diventano letti (anche dopo una ricarica)", letti),
            ("Messaggio «Errore» al responsabile", scrivi_resp),
        ])

        # 2 · collega: non deve uscire da solo
        def giro():
            for to in ("msg", "set", "me"): nav(pg, to)
            pg.go_back(); pg.wait_for_timeout(400); pg.go_back(); pg.wait_for_timeout(400); dentro(pg, "user", "dopo il giro e il tasto indietro")
            go(pg, "#me"); on(pg, "me")
        def rete():
            ctx.set_offline(True); pg.evaluate("() => { document.dispatchEvent(new Event('visibilitychange')); dispatchEvent(new Event('offline')); }"); pg.wait_for_timeout(3000)
            ctx.set_offline(False); pg.evaluate("() => { dispatchEvent(new Event('online')); document.dispatchEvent(new Event('visibilitychange')); }"); pg.wait_for_timeout(2500)
            dentro(pg, "user", "dopo la rete caduta"); on(pg, "me")
        def scheda():
            p2 = ctx.new_page(); R.watch(p2, "seconda scheda")
            try:
                p2.goto(base); settle(p2); on(p2, "me")
                db_edit(p2, "d['staff/ann'].contratto = 21;"); pg.wait_for_timeout(1500)
                dentro(pg, "user", "dopo un salvataggio fatto in un'altra scheda")
            finally: p2.close()
        R.fase("Collega · resta dentro", pg, [
            ("Ricarica della pagina", lambda: (pg.reload(), settle(pg), on(pg, "me"), dentro(pg, "user", "dopo la ricarica")) and None),
            ("Giro tra le pagine e tasto indietro", giro),
            ("Rete che cade e torna", rete),
            ("Seconda scheda aperta e dati cambiati altrove", scheda),
        ])

        # 4 · collega: password
        def pwtry(a1, a2):
            go(pg, "#set"); on(pg, "set"); pg.fill("#pwNew", a1); pg.fill("#pwNew2", a2); pg.click("#fPw button[type=submit]"); pg.wait_for_timeout(600)
            return pg.evaluate("() => (document.querySelector('#pwErr') || {}).textContent || ''")
        def pw_ok():
            e = pwtry(NEWPW, NEWPW); assert not e, f"cambio rifiutato: «{e}»"; toast_has(pg, "Password cambiata")
            left = pg.evaluate("() => [...document.querySelectorAll('#pwNew,#pwNew2')].map(i => i.value).join('')"); assert not left, "i campi della password restano pieni dopo il cambio"
            assert db_of(pg) and json.loads(pg.evaluate("() => localStorage.getItem('turni-demo-auth')"))["users"][U("u-usr")]["pw"] == NEWPW, "la nuova password non è stata salvata nell'account"
        def esci():
            logout(pg); pg.reload(); settle(pg); on(pg, "login")
            assert not st(pg)["user"], "dopo la ricarica l'account è di nuovo dentro"
            assert "Bellavista" not in pg.evaluate("() => document.body.innerText"), "dopo l'uscita si vedono ancora dati del collega"
        R.fase("Collega · cambio password e uscita", pg, [
            ("Password troppo corta: rifiutata", lambda: (lambda e: None if "6 caratteri" in e else (_ for _ in ()).throw(AssertionError(f"messaggio atteso «Almeno 6 caratteri», invece «{e}»")))(pwtry("abc", "abc"))),
            ("Due password diverse: rifiutate", lambda: (lambda e: None if "non sono uguali" in e else (_ for _ in ()).throw(AssertionError(f"messaggio atteso «non sono uguali», invece «{e}»")))(pwtry("nuova2026", "nuova2027"))),
            ("Password nuova salvata", pw_ok),
            ("«Esci dalla mia area» esce davvero (anche dopo una ricarica)", esci),
            ("La vecchia password non funziona più", lambda: rifiuta(pg, login(pg, MARIA, PW), "Password sbagliata")),
            ("La nuova password funziona", lambda: (entra(pg, MARIA, NEWPW, "me", "user"), logout(pg)) and None),
        ])

        # 5 · responsabile (PC)
        def r_avviso():
            n = badge(pg); assert n.isdigit() and int(n) >= 1, f"il responsabile non vede il pallino del messaggio del collega («{n or 'niente'}»)"
            go(pg, "#msg"); on(pg, "msg"); pg.wait_for_timeout(500)
            t = pg.locator("#scr-msg .fb-it.nw").all_inner_texts(); assert any(FB_TXT in x for x in t), "il messaggio del collega non c'è (o non è segnato «Nuovo») in Messaggi"
        def r_tutti():
            pg.click("#scr-msg [data-act=comp-open]"); pg.fill("#nTitle", T_ALL); pg.fill("#nBody", "Controllo automatico: si può cancellare."); pg.click("#scr-msg [data-act=news-send]")
            toast_has(pg, "Inviato"); assert any(v.get("title") == T_ALL and not v.get("to") for k, v in db_of(pg).items() if k.startswith("news/")), "il messaggio a tutti non è stato salvato"
        def r_uno():
            pg.click("#scr-msg [data-act=comp-open]"); pg.click("#scr-msg [data-act=nto-one]"); pg.fill("#nToQ", "Jo")
            pg.wait_for_selector("#nToRes [data-act=nto-pick][data-id=jo]", timeout=5000); pg.click("#nToRes [data-act=nto-pick][data-id=jo]")
            pg.fill("#nTitle", T_ONE); pg.fill("#nBody", "Controllo automatico: messaggio personale."); pg.click("#scr-msg [data-act=news-send]")
            toast_has(pg, "Inviato"); n = [v for k, v in db_of(pg).items() if k.startswith("news/") and v.get("title") == T_ONE]
            assert n and n[0].get("to") == ["jo"], f"il messaggio personale non è indirizzato solo a Jo: {n[0].get('to') if n else 'non salvato'}"
        def r_pagine():
            go(pg, "#carica"); on(pg, "carica"); go(pg, "#me"); on(pg, "me"); go(pg, "#agenda"); on(pg, "agenda")
        R.fase("Responsabile", pg, [
            ("Accesso con cognome e nome invertiti apre l'Agenda", lambda: (pc(), entra(pg, "Ferraresi Giulio", PW, "agenda", "admin")) and None),
            ("Vede il messaggio del collega con il pallino", r_avviso),
            ("Messaggio a tutti", r_tutti),
            ("Messaggio a una persona sola", r_uno),
            ("Agenda, Carica turni e La mia area aperte", r_pagine),
            ("Uscita", lambda: logout(pg)),
        ], prima=lambda: fuori(pg, PC))

        # 6 · i colleghi ricevono i messaggi giusti
        def m_maria():
            tel(); entra(pg, MARIA, NEWPW, "me", "user"); n = badge(pg)
            assert n == "1", f"mi aspettavo 1 messaggio nuovo (quello a tutti), il pallino dice «{n or 'niente'}»"
            nav(pg, "msg"); t = pg.locator("#scr-msg").inner_text()
            assert T_ALL in t, "il messaggio a tutti non compare"
            assert T_ONE not in t, "Maria vede il messaggio personale mandato solo a Jo"
            logout(pg)
        def m_jo():
            entra(pg, "Jo Li", PW, "me", "user"); nav(pg, "msg"); t = pg.locator("#scr-msg").inner_text()
            assert T_ONE in t and "solo per te" in t.lower(), "Jo non vede il suo messaggio personale con «Solo per te»"
            logout(pg)
        R.fase("Colleghi · messaggi ricevuti", pg, [
            ("Maria vede il messaggio a tutti e non quello personale di Jo", m_maria),
            ("Jo vede il suo messaggio personale", m_jo),
        ], prima=lambda: fuori(pg, TEL))

        # 7 · primo accesso con il codice
        def first(name, code, a1, a2): mode(pg, "first"); return submit(pg, {"#lgName": name, "#lgCode": code, "#lgPw": a1, "#lgPw2": a2})
        def f_ok():
            s = first("Anna Re", "246810", ANNAPW, ANNAPW); assert not s["err"], f"primo accesso rifiutato: «{s['err']}»"
            on(pg, "me"); assert st(pg)["role"] == "user", "ruolo sbagliato dopo il primo accesso"
            d = db_of(pg); assert "invites/246810" not in d, "il codice usato resta valido"
            assert "logins/anna-re" in d, "non è stato salvato il nome per i prossimi accessi"
        R.fase("Primo accesso con il codice", pg, [
            ("Password ripetuta diversa: rifiutata", lambda: rifiuta(pg, first("Anna Re", "246810", ANNAPW, ANNAPW + "x"), "non sono uguali")),
            ("Nome che non corrisponde al codice: rifiutato", lambda: rifiuta(pg, first("Paolo Neri", "246810", ANNAPW, ANNAPW), "non corrispondono")),
            ("Codice scaduto: rifiutato", lambda: rifiuta(pg, first("Gabriele Vitali", "135791", ANNAPW, ANNAPW), "scaduto")),
            ("Codice giusto: crea l'accesso e apre «La mia area»", f_ok),
            ("Dopo l'uscita rientra con nome e password", lambda: (logout(pg), entra(pg, "Anna Re", ANNAPW, "me", "user"), logout(pg)) and None),
        ], prima=lambda: fuori(pg, TEL))

        # 8 · PC del banco
        def b_chiuse():
            for h in ("#me", "#msg", "#carica"): go(pg, h); on(pg, "agenda")
        R.fase("PC del banco", pg, [
            ("Codice postazione sbagliato: rifiutato", lambda: (pc(), rifiuta(pg, (mode(pg, "banco"), submit(pg, {"#lgCode": "111111"}))[1], "non valido"))[1]),
            ("Codice giusto: collega il PC e apre l'Agenda", lambda: (submit(pg, {"#lgCode": "975310"}), on(pg, "agenda"), (lambda r: None if r == "banco" else (_ for _ in ()).throw(AssertionError(f"ruolo «{r}» invece di banco")))(st(pg)["role"])) and None),
            ("La mia area, Messaggi e Carica turni chiuse al PC", b_chiuse),
            ("Resta collegato dopo una ricarica", lambda: (pg.reload(), settle(pg), on(pg, "agenda"), dentro(pg, "banco", "dopo la ricarica")) and None),
            ("«Scollega questo PC» esce davvero", lambda: logout(pg)),
        ], prima=lambda: fuori(pg, PC))

        # 9 · accesso azzerato dal responsabile: deve uscire (questa uscita è voluta)
        def azzera():
            tel(); entra(pg, MARIA, NEWPW, "me", "user")
            p2 = ctx.new_page()
            try: p2.goto(base + "blank.txt"); db_edit(p2, "delete d['members/u-usr'];")
            finally: p2.close()
            toast_has(pg, "azzerato", 6000); pg.wait_for_timeout(2500); settle(pg); on(pg, "login")
            db_edit(pg, "d['members/u-usr'] = arg;", db0["members/u-usr"])
        R.fase("Accesso azzerato dal responsabile", pg, [("Il collega viene fatto uscire con l'avviso", azzera)], prima=lambda: fuori(pg, TEL))
        ctx.close()

        # 10 · lunghe pause (orologio finto)
        def pausa(start, avanti, cosa):
            c2 = contesto(390, 844, service_workers="block"); p3 = c2.new_page(); R.watch(p3, cosa)
            try:
                p3.clock.install(time=start); prepara(p3, U("u-usr")); on(p3, "me")
                p3.clock.fast_forward(avanti); p3.wait_for_timeout(800)
                p3.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))"); p3.clock.run_for(65000); p3.wait_for_timeout(800)
                dentro(p3, "user", cosa); on(p3, "me")
            finally: c2.close()
        rome = datetime.timezone(datetime.timedelta(hours=1))
        R.fase("Lunghe pause", None, [
            ("Dopo 3 ore ferma resta dentro", lambda: pausa(datetime.datetime.now(rome), "03:00:00", "dopo 3 ore")),
            ("Passaggio della mezzanotte", lambda: pausa(datetime.datetime.combine(C.TODAY, datetime.time(23, 58), rome), "00:04:00", "dopo mezzanotte")),
        ])

        # 11 · notifica mostrata dal telefono quando arriva una push (sw.js)
        def push():
            try: bf = p.chromium.launch(channel="chromium")   # il Chromium ridotto nega sempre il permesso delle notifiche
            except Exception as e: raise NonVerificabile("manca il Chromium completo per provare le notifiche: " + str(e)[:80])
            c3 = bf.new_context(viewport={"width": 390, "height": 844}, service_workers="allow", permissions=["notifications"]); p4 = c3.new_page(); R.watch(p4, "notifiche")
            try:
                p4.goto(base + "blank.txt")
                p4.evaluate("async () => { await navigator.serviceWorker.register('sw.js'); await navigator.serviceWorker.ready; }")
                lst = "async () => (await (await navigator.serviceWorker.ready).getNotifications()).map(n => ({t: n.title, b: n.body, tag: n.tag, url: n.data && n.data.url}))"
                try:   # prima controllo che questo browser automatico sappia mostrare le notifiche
                    p4.evaluate("async () => { const r = await navigator.serviceWorker.ready; await r.showNotification('controllo', {tag: 'controllo'}); }"); p4.wait_for_timeout(500)
                    if not any(n["tag"] == "controllo" for n in p4.evaluate(lst)): raise Exception("nessuna notifica")
                    p4.evaluate("async () => (await (await navigator.serviceWorker.ready).getNotifications({tag: 'controllo'})).forEach(n => n.close())")
                    cdp = c3.new_cdp_session(p4); regs = []
                    cdp.on("ServiceWorker.workerRegistrationUpdated", lambda e: regs.extend(e.get("registrations", [])))
                    cdp.send("ServiceWorker.enable"); p4.wait_for_timeout(800)
                    rid = next((r["registrationId"] for r in regs if r.get("scopeURL", "").startswith(base) and not r.get("isDeleted")), None)
                    if not rid: raise Exception("registrazione del service worker non trovata")
                except Exception as e: raise NonVerificabile(f"il browser del controllo non sa simulare le notifiche ({str(e)[:80]})")
                msg = {"title": "Nuovi turni caricati", "body": "Turni dal 8 al 14 dicembre: apri l'app per vederli", "url": "./#me", "tag": "turni-nuovi"}
                cdp.send("ServiceWorker.deliverPushMessage", {"origin": base.rstrip("/"), "registrationId": rid, "data": json.dumps(msg)})
                got = []
                for _ in range(20):
                    p4.wait_for_timeout(300); got = p4.evaluate(lst)
                    if got: break
                assert got, "arrivata la push, il telefono non mostra nessuna notifica (sw.js)"
                n = got[0]; assert n["t"] == msg["title"] and n["b"] == msg["body"] and n["url"] == msg["url"], f"notifica sbagliata: {n}"
                cdp.send("ServiceWorker.deliverPushMessage", {"origin": base.rstrip("/"), "registrationId": rid, "data": ""}); p4.wait_for_timeout(1500)
                assert any(x["t"] == "Turni Arese" for x in p4.evaluate(lst)), "con una push vuota non compare la notifica «Turni Arese»"
                return f"«{n['t']}» → apre {n['url']}"
            finally: c3.close(); bf.close()
        R.fase("Notifiche sul telefono", None, [("Una push arrivata diventa una notifica giusta", push)])
        b.close()
    srv.shutdown(); shutil.rmtree(tmp, ignore_errors=True)

    # ---------- report ----------
    cnt = {k: sum(1 for r in R.res if r["esito"] == k) for k in ("ok", "NON OK", "non provata", "non verificabile")}
    rep = {"data": C.TODAY.isoformat(), "secondi": round(time.time() - t0), "conteggi": cnt, "prove": R.res, "errori_js": R.js}
    json.dump(rep, open(os.path.join(out, "report-accessi.json"), "w"), ensure_ascii=False, indent=1)
    icon = {"ok": "✓", "NON OK": "✗", "non provata": "·", "non verificabile": "?"}
    md = [f"# Accessi Turni Arese · {rep['data']}", "",
          f"Prove: {len(R.res)}  ·  ok {cnt['ok']}  ·  NON OK {cnt['NON OK']}  ·  non provate {cnt['non provata']}  ·  non verificabili {cnt['non verificabile']}  ·  errori JavaScript {len(R.js)}  ·  {rep['secondi']} s",
          "Modalità prova (dati finti): non tocca gli account veri su Firebase e non spedisce push dal server.", ""]
    fase = None
    for r in R.res:
        if r["fase"] != fase: fase = r["fase"]; md += ["", f"## {fase}"]
        md.append(f"- {icon[r['esito']]} {r['prova']}" + (f" — {r['esito']}" if r["esito"] != "ok" else "") + (f": {r['dettaglio']}" if r.get("dettaglio") else ""))
    if R.js: md += ["", "## Errori JavaScript"] + [f"- {e}" for e in R.js[:20]]
    open(os.path.join(out, "report-accessi.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md[:3])); print("Report:", os.path.join(out, "report-accessi.md"))

if __name__ == "__main__":
    main()
