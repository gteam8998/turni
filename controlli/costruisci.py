#!/usr/bin/env python3
"""Costruisce index.html, la pagina che pubblica GitHub, da sorgente/index.html.

Le modifiche all'app si fanno SEMPRE in sorgente/index.html (il file leggibile, con i commenti).
Poi si lancia questo script, che toglie commenti e spazi e compatta codice e stili con esbuild
senza cambiare come funziona l'app, e scrive index.html nella radice del repository.

    python3 controlli/costruisci.py              costruisce index.html
    python3 controlli/costruisci.py --verifica   controlla soltanto che index.html sia aggiornato

In cima a index.html resta una riga con due impronte: quella del sorgente da cui è stato costruito
e quella del resto del file. Il controllo serale le usa per accorgersi se index.html non è stato
ricostruito dopo una modifica al sorgente, o se qualcuno l'ha modificato a mano.
"""
import gzip, hashlib, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "sorgente", "index.html")
OUT = os.path.join(ROOT, "index.html")
HEAD = "<!-- FILE GENERATO da sorgente/index.html con «python3 controlli/costruisci.py»: non modificarlo a mano · sorgente {src} · pagina {body} -->"
HEAD_RE = re.compile(r"<!-- FILE GENERATO da sorgente/index\.html .*?· sorgente ([0-9a-f]{16}) · pagina ([0-9a-f]{16}) -->")


def impronta(testo):
    return hashlib.sha256(testo.encode("utf-8")).hexdigest()[:16]


def esbuild():
    for c in [os.environ.get("ESBUILD"), shutil.which("esbuild"), "/opt/npm-tools/node_modules/.bin/esbuild",
              os.path.join(ROOT, "node_modules", ".bin", "esbuild")]:
        if c and os.path.exists(c):
            return c
    sys.exit("Non trovo esbuild: installalo (npm i -g esbuild) oppure indica dove sta con ESBUILD=/percorso/esbuild")


def compatta(codice, tipo, esb):
    r = subprocess.run([esb, f"--loader={tipo}", "--minify", "--target=esnext", "--charset=utf8",
                        "--legal-comments=none", "--log-level=warning"], input=codice.encode("utf-8"), capture_output=True)
    if r.returncode:
        sys.exit(f"esbuild non riesce a leggere un blocco {tipo}:\n" + r.stderr.decode("utf-8", "replace")[:3000])
    if r.stderr.strip():
        print(f"Avviso esbuild ({tipo}):\n" + r.stderr.decode("utf-8", "replace")[:1500])
    return r.stdout.decode("utf-8").rstrip("\n")


def senza_commenti_html(t):
    # tolgo i commenti HTML, ma tengo la riga con la versione (si legge a colpo d'occhio aprendo la pagina)
    return re.sub(r"<!--(?!\s*versione\b).*?-->", "", t, flags=re.S)


def costruisci(src):
    esb, out, pos = esbuild(), [], 0
    blocchi = re.finditer(r"(<style[^>]*>)(.*?)(</style>)|(<script(?![^>]*\bsrc=)[^>]*>)(.*?)(</script>)", src, re.S)
    for m in blocchi:
        out.append(senza_commenti_html(src[pos:m.start()]))
        if m.group(1):
            out.append(m.group(1) + compatta(m.group(2), "css", esb) + m.group(3))
        else:
            out.append(m.group(4) + compatta(m.group(5), "js", esb) + m.group(6))
        pos = m.end()
    out.append(senza_commenti_html(src[pos:]))
    corpo = re.sub(r"\n{2,}", "\n", "".join(out))
    if not corpo.lower().startswith("<!doctype html>"):
        sys.exit("Il sorgente deve iniziare con <!doctype html>")
    resto = corpo[len("<!doctype html>"):].lstrip("\n")
    return "<!doctype html>\n" + HEAD.format(src=impronta(src), body=impronta(resto)) + "\n" + resto


def verifica(pagina=None, sorgente=None):
    """None se index.html è aggiornato, altrimenti il motivo (lo usa anche il controllo serale)."""
    pagina = pagina if pagina is not None else open(OUT, encoding="utf-8").read()
    sorgente = sorgente if sorgente is not None else open(SRC, encoding="utf-8").read()
    righe = pagina.split("\n", 2)
    m = HEAD_RE.fullmatch(righe[1]) if len(righe) == 3 else None
    if not m:
        return "index.html non è stato costruito dal sorgente (manca la riga «FILE GENERATO»)"
    if m.group(1) != impronta(sorgente):
        return "index.html non è aggiornato: sorgente/index.html è cambiato, va rilanciato controlli/costruisci.py"
    if m.group(2) != impronta(righe[2]):
        return "index.html è stato modificato a mano: le modifiche vanno in sorgente/index.html"
    return None


if __name__ == "__main__":
    if "--verifica" in sys.argv:
        motivo = verifica()
        print(motivo or "index.html è aggiornato rispetto a sorgente/index.html")
        sys.exit(1 if motivo else 0)
    src = open(SRC, encoding="utf-8").read()
    res = costruisci(src)
    open(OUT, "w", encoding="utf-8").write(res)
    a, b = src.encode("utf-8"), res.encode("utf-8")
    print(f"index.html: {len(b) // 1024} KB (compresso {len(gzip.compress(b, 9)) // 1024} KB) · "
          f"sorgente {len(a) // 1024} KB (compresso {len(gzip.compress(a, 9)) // 1024} KB) · −{100 - len(b) * 100 // len(a)} %")
    assert verifica(res, src) is None
