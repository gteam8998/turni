# Turni Arese

App per il telefono e per il PC del banco, senza account Claude e senza abbonamenti.

- **Balordi (colleghi)**: entrano con nome, cognome e password (così due colleghi con lo stesso nome non si confondono) e vedono solo la loro area. La loro area mostra i turni, la settimana, il monte ore e gli appuntamenti del Service che cadono nel loro turno. Poi c'è l'ingranaggio con tema, ore da contratto, foto profilo, password ed esci.
- **Responsabile (tu)**: la tua area, l'agenda, il caricamento del PDF degli orari e la gestione degli accessi.
- **PC del banco**: solo l'agenda, collegato con un codice postazione.

Tutto è gratuito:
- l'app sta su **GitHub Pages**;
- i dati stanno su **Firebase**, piano gratuito Spark, senza carta di credito;
- il PDF degli orari lo legge l'app da sola, senza AI (con **pdf.js** di Mozilla, nella cartella `lib/pdfjs`).

Tempo per attivarla: circa 20 minuti, una volta sola.

---

## 1. Firebase (il database)

**Già fatto il 9 novembre 2026** sul progetto `turni-arese`: accesso con email/password attivo, dominio `gteam8998.github.io` autorizzato, database Firestore in Europa (`eur3`) con le regole di `firestore.rules` pubblicate, app web "Turni Arese" registrata e i suoi dati già scritti in `firebase-config.js`. I passi qui sotto servono solo se un giorno lo rifai da capo.

1. Apri <https://console.firebase.google.com> con il tuo account Google e premi **Crea un progetto**.
   - Nome: `turni-arese`.
   - Google Analytics: disattivalo, non serve.
2. Nel menu a sinistra apri **Build › Authentication** e premi **Inizia**.
   - Nella scheda **Metodo di accesso** scegli **Email/password**, attiva solo il primo interruttore e premi **Salva**.
   - Nella scheda **Impostazioni › Domini autorizzati** premi **Aggiungi dominio** e scrivi `gteam8998.github.io`.
3. Apri **Build › Firestore Database** e premi **Crea database**.
   - Posizione: una europea, per esempio `eur3 (europe)`.
   - Modalità: **produzione**.
   - Quando è pronto, apri la scheda **Regole**, cancella tutto, incolla il contenuto del file `firestore.rules` e premi **Pubblica**.
4. Premi l'ingranaggio in alto a sinistra e poi **Impostazioni progetto**.
   - In fondo, in "Le tue app", premi l'icona **`</>`** (Web), scrivi un nome qualsiasi e premi **Registra app**. Firebase Hosting non serve.
   - Compare un blocco `const firebaseConfig = { apiKey: "...", ... }`.
5. Copia quei sei valori nel file `firebase-config.js`, al posto delle virgolette vuote.
   - Oppure manda il blocco a Claude e lo mette lui. Non sono dati segreti: la sicurezza la fanno le regole del punto 3.

## 2. GitHub Pages (l'indirizzo dell'app)

1. Su <https://github.com/new>, con l'account `gteam8998`, crea un repository di nome `turni`, **Public**.
2. Premi **Add file › Upload files** e trascina tutti i file di questa cartella:
   - `index.html`, `firebase-config.js`, `sw.js`, `manifest.webmanifest`, `firestore.rules`, `LEGGIMI.md`;
   - la cartella `icons`.
   - **Non** caricare il file `backup-turni-….json`, perché contiene nomi e turni e il repository è pubblico.
3. Premi **Commit changes**.
4. Apri **Settings › Pages**. In "Branch" scegli `main` e `/ (root)`, poi premi **Save**.
5. Dopo un minuto l'app è online su **https://gteam8998.github.io/turni/**.

## 3. Prima apertura (la fai tu)

1. Apri l'indirizzo dal telefono. Compare **Prima configurazione**.
2. Scrivi nome e cognome (servono per entrare; dentro l'app ti saluta solo con il nome) e scegli una password di almeno 6 caratteri.
3. In "Backup da importare" scegli `backup-turni-2026-11-09.json`. Così ritrovi balordi e turni già letti.
4. Premi **Crea l'app ed entra**: diventi il responsabile.
5. Mettila sulla schermata Home:
   - **iPhone**: in Safari tocca **Condividi › Aggiungi alla schermata Home**.
   - **Android**: in Chrome apri il menu **⋮ › Installa app**.

## 4. Lettura degli orari

Non serve nessuna chiave: l'app legge da sola il PDF «Sintesi settimana» esportato dal programma degli orari (vedi il punto 7).

## 5. Far entrare un collega

1. **Impostazioni › Accessi dei balordi**: accanto al suo nome scrivi **nome e cognome** e premi **Crea codice**. Il codice ha 6 cifre e vale 14 giorni.
2. Dagli il link dell'app, oppure fagli inquadrare il QR che trovi nelle impostazioni, insieme al codice.
3. Lui apre l'app, tocca **Primo accesso? Ho un codice**, scrive nome, cognome e codice e sceglie la sua password. Da lì in poi entra con nome, cognome e password.
4. **Password dimenticata?** Premi **Azzera accesso** accanto al suo nome: esce un codice nuovo.

## 6. Il PC del banco

1. **Impostazioni › PC del banco › Crea codice postazione**.
2. Sul PC apri l'app, premi **PC del negozio** e scrivi il codice. Il PC resta collegato all'agenda e non vede nessuna area personale.

## 7. Caricare gli orari

**Carica** (solo il responsabile) funziona così:
1. Dal programma degli orari esporta la **Sintesi settimana** in PDF (titolo «ORARI ARESE», una riga per persona, Da/A/TOT per ogni giorno).
2. Nell'app tocca **Scegli il PDF**: lo legge in un attimo, senza AI. Puoi sceglierne anche più di uno insieme.
   - Per ogni persona prende gli orari di ogni giorno e il reparto della riga (AdL); le righe sotto senza nome sono gli altri reparti della stessa persona.
   - R = riposo, F = ferie, A = assente (malattia o altri motivi), AVIS = donazione del sangue.
   - Le righe vuote per tutta la settimana non si caricano e finiscono in **Da sapere**.
   - Se il PDF non ha questa forma (per esempio se un giorno il programma cambia l'esportazione), l'app si ferma e lo dice: non indovina.
3. Controlla le schede e premi **Salva i turni**.

Hai solo le foto dei fogli? Mandale a Claude con la skill «leggi-fogli-turni», copia la risposta e incollala in **Hai solo le foto dei fogli?**.

## 8. Limiti gratuiti (abbondanti per un reparto)

- **Firestore**: 1 GB di spazio, 50.000 letture e 20.000 scritture al giorno.
- **GitHub Pages**: gratuito per i repository pubblici.

## 9. Dati personali

- Gli appuntamenti contengono numeri di telefono dei clienti. Tienili solo il tempo necessario e non dare l'accesso a chi non lavora in reparto.
- Le foto dei fogli non vengono salvate: restano sul telefono di chi le carica.
- In caso di dubbio sui turni fa fede il foglio orari appeso in negozio.

## Per modificare l'app

Il file da modificare è **`sorgente/index.html`**: è quello leggibile, con i commenti. L'`index.html` nella radice si genera da lì ed è la versione compatta (circa un quarto più leggera) che pubblica GitHub: **non modificarlo a mano**.

1. Fai le modifiche in `sorgente/index.html`.
2. A ogni versione cambia il numero (per esempio `2026.12.27-128`) sia in `sorgente/index.html` sia in `sw.js` (riga `CACHE`): così i telefoni scaricano quella nuova.
3. Lancia `python3 controlli/costruisci.py`: rigenera `index.html` (serve esbuild).
4. Carica su GitHub insieme `sorgente/index.html`, `index.html` e `sw.js`.

Il controllo serale avvisa («pagina da ricostruire») se `index.html` non è stato rigenerato dopo una modifica al sorgente, o se qualcuno l'ha modificato a mano. Lo stesso controllo si fa al volo con `python3 controlli/costruisci.py --verifica`.

## Cambi turno (in prova)

Il bollino azzurro sotto la scheda del giorno (La mia area) apre il cambio turno: scambio facile con chi fa le stesse ore nello stesso reparto (Casse e Centro servizi, TV e PC, Piccolo e Grande elettrodomestico contano come lo stesso reparto), ricerca per appuntamento, oppure orari nuovi scritti a mano. La richiesta arriva al responsabile con una notifica e in cima a **Messaggi**: con **Accetta** i turni si aggiornano da soli e i colleghi ricevono la conferma.

Anche quando sei tu a chiedere uno scambio a un collega che ha già l'app, la richiesta va prima a lui: in **Messaggi**, aprendo la richiesta, vedi «Maria non ha ancora risposto», «Maria ha accettato» o «Maria ha rifiutato» (quando risponde ti arriva anche la notifica). A quel punto premi **Accetta** e i turni si aggiornano. Ogni richiesta con un collega di mezzo passa **sempre** prima da lui, anche se non ha ancora l'app: in quel caso ti arriva l'avviso «il collega non ha l'app», lo senti tu e poi premi **Accetta senza aspettare**.

Le regole di Firestore per i cambi turno sono nel file `firestore.rules` (blocco `match /cambi/{id}`): si copiano in Firebase › Firestore › Regole e si pubblicano.

## Giorni di chiusura

Per un giorno in cui il negozio è chiuso (Capodanno, Natale…) la lettura di Claude ha sotto «TURNI <data>» la riga «CHIUSO Capodanno». Incollata e salvata, quel giorno i colleghi vedono «Capodanno · negozio chiuso» invece di «Riposo» e non possono chiedere cambi. Se lo ricarichi senza quella riga torna un giorno normale. Il dato sta in `shifts/<giorno>.chiuso`.

Sotto il monte ore della settimana compare una nota se c'è un festivo (feste nazionali o giorno CHIUSO) in cui il collega non lavora e le ore sono sotto il contratto: «le ore che mancano potrebbero essere pagate come festivo». I conteggi non cambiano.

Se ricarichi un giorno già salvato vale il foglio nuovo: chi ha F, AVIS o R perde il turno che aveva, chi lavora perde le vecchie ferie. Una malattia segnata a mano resta se sul foglio c'è R.

## Statistiche

Solo per il responsabile: quante volte i colleghi aprono l'app, per quanto, a che ora, quanto manca al loro turno, in quali sezioni stanno, i cambi turno chiesti, per reparto e per persona. Sta nella barra in basso (sul PC: tasto con il grafico in «La mia area»). L'agenda resta aperta dal PC.

- Un'apertura finisce quando l'app resta fuori dallo schermo per più di 30 secondi. Il tempo si ferma dopo 2 minuti senza tocchi. Le aperture del responsabile e dei PC del negozio non si contano.
- Sotto i 10 secondi è un'«occhiata», da 10 in su una «lettura».
- I dati stanno in `usage/<uid>_<mese>`; servono le regole del file `firestore.rules` (blocco `match /usage/{id}`), da pubblicare in Firebase › Firestore › Regole. Finché mancano, le aperture restano in coda sui telefoni (le ultime 300) e partono appena le regole ci sono.
