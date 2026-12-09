/*
  TURNI ARESE · invio delle notifiche (Cloudflare Worker)
  ------------------------------------------------------
  Non contiene chiavi né password. Funziona così:
  1. l'app del responsabile chiama questo indirizzo con il suo "gettone" di accesso Firebase
  2. con quel gettone leggo da Firestore la chiave delle notifiche (config/push) e l'elenco dei telefoni iscritti (push/…):
     Firestore li dà solo al responsabile, quindi nessun altro può usare questo servizio
  3. mando a ogni telefono la notifica, cifrata come chiede lo standard Web Push (RFC 8291 + VAPID RFC 8292)
  Modo "admin" (un collega scrive al responsabile): con il gettone del collega controllo che sia nell'elenco,
  leggo il telefono del responsabile e la sua chiave dedicata (config/pushAdmin): funziona solo verso di lui.
  Campo "to" (elenco di colleghi): la notifica va solo ai loro telefoni (messaggio personale del responsabile).
  Modo "collega" (doppio sì nei cambi turno): chi chiede uno scambio avvisa il collega coinvolto, e il collega risponde a chi
  ha chiesto. Con il gettone di chi scrive leggo la richiesta (cambi/ID): Firestore la dà solo a chi ne fa parte. Poi, solo
  verso l'altra persona di quella richiesta e solo nei 15 minuti dopo la richiesta o la risposta, mando la notifica usando la
  chiave di servizio salvata come segreto del Worker (FIREBASE_SA): serve per leggere i telefoni e la chiave delle notifiche,
  che Firestore dà solo al responsabile. Senza il segreto questo modo risponde «no_service_key» e il resto funziona come prima.
*/
const PROJECT = "turni-arese";
const ORIGINS = ["https://gteam8998.github.io"];
const FS = `https://firestore.googleapis.com/v1/projects/${PROJECT}/databases/(default)/documents`;

const enc = new TextEncoder();
const b64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64u = s => { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "="; return Uint8Array.from(atob(s), c => c.charCodeAt(0)); };
const cat = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a){ o.set(x, i); i += x.length; } return o; };

async function hkdf(salt, ikm, info, len){
  const k = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt, info}, k, len * 8));
}

/* cifratura aes128gcm del messaggio per un telefono (RFC 8291) */
async function encrypt(sub, text){
  const ua = unb64u(sub.keys.p256dh), auth = unb64u(sub.keys.auth);
  const as = await crypto.subtle.generateKey({name: "ECDH", namedCurve: "P-256"}, true, ["deriveBits"]);
  const asPub = new Uint8Array(await crypto.subtle.exportKey("raw", as.publicKey));
  const uaKey = await crypto.subtle.importKey("raw", ua, {name: "ECDH", namedCurve: "P-256"}, false, []);
  const secret = new Uint8Array(await crypto.subtle.deriveBits({name: "ECDH", public: uaKey}, as.privateKey, 256));
  const ikm = await hkdf(auth, secret, cat(enc.encode("WebPush: info\0"), ua, asPub), 32);
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(salt, ikm, enc.encode("Content-Encoding: aes128gcm\0"), 16);
  const nonce = await hkdf(salt, ikm, enc.encode("Content-Encoding: nonce\0"), 12);
  const key = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["encrypt"]);
  const ct = new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv: nonce}, key, cat(enc.encode(text), new Uint8Array([2]))));
  const rs = new Uint8Array([0, 0, 16, 0]);   // 4096
  return cat(salt, rs, new Uint8Array([asPub.length]), asPub, ct);
}

/* firma VAPID (JWT ES256) per il servizio di notifiche di quel telefono */
async function vapid(endpoint, jwk, pub, subject){
  const aud = new URL(endpoint).origin;
  const head = b64u(enc.encode(JSON.stringify({typ: "JWT", alg: "ES256"})));
  const body = b64u(enc.encode(JSON.stringify({aud, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: subject})));
  const key = await crypto.subtle.importKey("jwk", jwk, {name: "ECDSA", namedCurve: "P-256"}, false, ["sign"]);
  const sig = await crypto.subtle.sign({name: "ECDSA", hash: "SHA-256"}, key, enc.encode(head + "." + body));
  return `vapid t=${head}.${body}.${b64u(sig)}, k=${pub}`;
}

async function sendOne(sub, text, cfg){
  const body = await encrypt(sub, text);
  const r = await fetch(sub.endpoint, {method: "POST", body, headers: {
    "Content-Type": "application/octet-stream", "Content-Encoding": "aes128gcm", TTL: "86400", Urgency: "normal",
    Authorization: await vapid(sub.endpoint, cfg.jwk, cfg.pub, cfg.subject)}});
  return r.status;
}

const fsStr = (doc, f) => doc && doc.fields && doc.fields[f] && doc.fields[f].stringValue || "";
async function fsGet(path, token){
  const r = await fetch(`${FS}/${path}`, {headers: {Authorization: "Bearer " + token}});
  if (r.status === 403 || r.status === 401) throw {status: 403};
  if (!r.ok) throw {status: 502};
  return r.json();
}

function cors(req){
  const o = req.headers.get("Origin") || "";
  return {"Access-Control-Allow-Origin": ORIGINS.includes(o) ? o : ORIGINS[0], "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization", "Access-Control-Max-Age": "86400", Vary: "Origin"};
}
const uidOf = token => { try { const p = token.split(".")[1]; return JSON.parse(atob(p.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(p.length / 4) * 4, "="))).user_id || ""; } catch { return ""; } };
const keyOf = doc => ({jwk: JSON.parse(fsStr(doc, "priv") || "null"), pub: fsStr(doc, "pub"), subject: fsStr(doc, "subject") || "https://gteam8998.github.io/turni/"});
/* gettone di accesso a Firestore con la chiave di servizio (segreto FIREBASE_SA, il file JSON scaricato da Firebase) */
let SA = {tok: "", exp: 0};
async function saToken(env){
  let sa; try { sa = JSON.parse(env && env.FIREBASE_SA || ""); } catch { return ""; }
  if (!sa || !sa.client_email || !sa.private_key) return "";
  if (SA.tok && SA.exp > Date.now() + 60000 && SA.who === sa.client_email) return SA.tok;
  const now = Math.floor(Date.now() / 1000);
  const head = b64u(enc.encode(JSON.stringify({alg: "RS256", typ: "JWT"})));
  const body = b64u(enc.encode(JSON.stringify({iss: sa.client_email, scope: "https://www.googleapis.com/auth/datastore", aud: "https://oauth2.googleapis.com/token", iat: now, exp: now + 3600})));
  const der = Uint8Array.from(atob(sa.private_key.replace(/-----[^-]+-----/g, "").replace(/\s+/g, "")), c => c.charCodeAt(0));
  const key = await crypto.subtle.importKey("pkcs8", der, {name: "RSASSA-PKCS1-v1_5", hash: "SHA-256"}, false, ["sign"]);
  const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", key, enc.encode(head + "." + body));
  const r = await fetch("https://oauth2.googleapis.com/token", {method: "POST", headers: {"Content-Type": "application/x-www-form-urlencoded"},
    body: "grant_type=" + encodeURIComponent("urn:ietf:params:oauth:grant-type:jwt-bearer") + "&assertion=" + head + "." + body + "." + b64u(sig)});
  if (!r.ok) return "";
  const j = await r.json(); SA = {tok: j.access_token || "", exp: Date.now() + (j.expires_in || 3600) * 1000, who: sa.client_email}; return SA.tok;
}
const json = (req, obj, status = 200) => new Response(JSON.stringify(obj), {status, headers: {...cors(req), "Content-Type": "application/json"}});

export default {
  async fetch(req, env){
    if (req.method === "OPTIONS") return new Response(null, {status: 204, headers: cors(req)});
    if (req.method !== "POST") return json(req, {ok: true, service: "turni-push", v: 3, collega: !!(env && env.FIREBASE_SA)});   // v3: doppio sì nei cambi turno (modo "collega")
    const token = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
    if (!token) return json(req, {error: "no_token"}, 401);
    let msg = {}; try { msg = await req.json(); } catch {}
    const title = String(msg.title || "Turni Arese").slice(0, 80), text = String(msg.body || "").slice(0, 200), url = String(msg.url || "./").slice(0, 200);
    const tag = String(msg.tag || "").replace(/[^a-z0-9-]/gi, "").slice(0, 40);
    const payload = JSON.stringify({title, body: text, url, ...(tag ? {tag} : {})});
    try {
      if (msg.mode === "collega"){
        const uid = uidOf(token); if (!uid) return json(req, {error: "no_token"}, 401);
        const id = String(msg.id || "").replace(/[^A-Za-z0-9_-]/g, "").slice(0, 60); if (!id) return json(req, {error: "no_id"}, 400);
        const c = await fsGet("cambi/" + id, token);                 // solo chi fa parte della richiesta la può leggere
        const f = k => fsStr(c, k), status = f("status"), mate = f("withId");
        let target = "", when = "";
        if (f("uid") === uid){ if (status !== "collega") return json(req, {sent: 0, total: 0}); target = mate; when = f("at"); }        // chi chiede → il collega
        else {
          const me = await fsGet("members/" + uid, token);
          if (!mate || fsStr(me, "staffId") !== mate) return json(req, {error: "forbidden"}, 403);
          if (!["attesa", "no"].includes(status)) return json(req, {sent: 0, total: 0}); target = f("staffId"); when = f("withAt");     // il collega → chi ha chiesto
        }
        if (!target || !when || !(Date.now() - Date.parse(when) < 15 * 60 * 1000)) return json(req, {sent: 0, total: 0});
        const sa = await saToken(env); if (!sa) return json(req, {error: "no_service_key"}, 503);
        const cfg = keyOf(await fsGet("config/push", sa)); if (!cfg.jwk || !cfg.pub) return json(req, {error: "no_keys"}, 400);
        let adm = null; try { adm = keyOf(await fsGet("config/pushAdmin", sa)); } catch {}
        const list = await fsGet("push?pageSize=300", sa);
        const subs = (list.documents || []).map(d => { try { return {sub: JSON.parse(fsStr(d, "sub")), adm: fsStr(d, "key") === "admin", staff: fsStr(d, "staffId")}; } catch { return null; } })
          .filter(x => x && x.sub && x.sub.endpoint && x.staff === target && (!x.adm || (adm && adm.jwk)));
        const res = await Promise.all(subs.map(async s => { try { return await sendOne(s.sub, payload, s.adm ? adm : cfg); } catch { return 0; } }));
        return json(req, {sent: res.filter(st => st >= 200 && st < 300).length, total: subs.length});
      }
      if (msg.mode === "admin"){
        const uid = uidOf(token); if (!uid) return json(req, {error: "no_token"}, 401);
        const me = await fsGet("members/" + uid, token);            // solo chi è nell'elenco
        if (!me || !me.fields) return json(req, {error: "forbidden"}, 403);
        const admin = fsStr(await fsGet("setup/state", token), "admin"); if (!admin || admin === uid) return json(req, {sent: 0, total: 0});
        const cfg = keyOf(await fsGet("config/pushAdmin", token)); if (!cfg.jwk || !cfg.pub) return json(req, {error: "no_keys"}, 400);
        let sub; try { sub = JSON.parse(fsStr(await fsGet("push/" + admin, token), "sub")); } catch { return json(req, {sent: 0, total: 0}); }
        const st = await sendOne(sub, payload, cfg);
        return json(req, {sent: st >= 200 && st < 300 ? 1 : 0, total: 1});
      }
      const cfg = keyOf(await fsGet("config/push", token));
      if (!cfg.jwk || !cfg.pub) return json(req, {error: "no_keys"}, 400);
      let adm = null; try { adm = keyOf(await fsGet("config/pushAdmin", token)); } catch {}
      const list = await fsGet("push?pageSize=300", token);
      /* il telefono del responsabile ha la sua chiave: riceve gli avvisi per tutti solo se l'ha chiesto ("all") */
      /* messaggio per qualcuno in particolare: solo ai telefoni di quei colleghi */
      const to = msg.to == null ? null : (Array.isArray(msg.to) ? msg.to : [msg.to]).map(String).filter(Boolean).slice(0, 50);   // con "to" mai a tutti
      const subs = (list.documents || []).map(d => { try { return {id: d.name.split("/").pop(), sub: JSON.parse(fsStr(d, "sub")), adm: fsStr(d, "key") === "admin", all: fsStr(d, "all") === "1", staff: fsStr(d, "staffId")}; } catch { return null; } })
        .filter(x => x && x.sub && x.sub.endpoint && (to ? to.includes(x.staff) : (!x.adm || (x.all && adm && adm.jwk))));
      const res = await Promise.all(subs.map(async s => { try { return {id: s.id, status: await sendOne(s.sub, payload, s.adm ? adm : cfg)}; } catch (e) { return {id: s.id, status: 0}; } }));
      return json(req, {sent: res.filter(r => r.status >= 200 && r.status < 300).length, total: subs.length, gone: res.filter(r => r.status === 404 || r.status === 410).map(r => r.id), results: res});
    } catch (e) {
      return json(req, {error: e && e.status === 403 ? "forbidden" : "failed"}, e && e.status === 403 ? 403 : 502);
    }
  }
};
