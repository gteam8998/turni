# Turni Arese · note per chi modifica l'app

- Le modifiche all'app si fanno in `sorgente/index.html`. L'`index.html` nella radice è **generato**: non modificarlo a mano.
- Dopo ogni modifica lancia `python3 controlli/costruisci.py` (rigenera `index.html` compatto con esbuild) e pubblica insieme `sorgente/index.html`, `index.html` e `sw.js`.
- A ogni versione cambia il numero in `sorgente/index.html` e in `sw.js` (`CACHE`) prima di costruire.
- `python3 controlli/costruisci.py --verifica` controlla che `index.html` sia aggiornato; il controllo serale lo segnala come «pagina da ricostruire».
- Dettagli in `LEGGIMI.md`, sezione «Per modificare l'app».
