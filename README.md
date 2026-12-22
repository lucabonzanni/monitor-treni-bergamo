# Monitor treni Bergamo

Portale che misura la puntualità dei treni regionali nelle stazioni di **Bergamo**, **Treviglio** e **Ponte San Pietro**.
Sito pubblico: <https://lucabonzanni.github.io/monitor-treni-bergamo/>

I dati provengono dal sistema pubblico **ViaggiaTreno** (Rfi/Trenitalia). Non è un'interfaccia ufficialmente documentata:
può cambiare o interrompersi senza preavviso. La rilevazione completa su tutte e tre le stazioni è attiva dal 22 novembre 2026.

## Come funziona

1. **Raccolta** (`scripts/raccolta.py`): circa ogni 15 minuti legge le tabelle di arrivi e partenze delle tre stazioni e, per ogni treno,
   il dettaglio della corsa (orari reali, fermate soppresse, provvedimenti). Salva una riga per treno, per stazione e per direzione in
   `docs/dati/corse/AAAA-MM-GG.csv`. Dopo 6 ore senza un dato definitivo, la corsa diventa "nd" (non disponibile).
2. **Aggregazione** (`scripts/aggrega.py`): legge tutti i CSV giornalieri, riunisce lo stesso treno visto da più stazioni, calcola gli
   indicatori e scrive `docs/dati/riepilogo.json` (numeri per i grafici) e `docs/dati/corse_complete.csv` (tutte le corse, scaricabile).
3. **Sito** (`docs/`): pagina statica (`index.html`, `app.js`, `style.css`) che legge `riepilogo.json` e disegna grafici e tabelle con Chart.js.
4. **Automazione** (`.github/workflows/raccolta.yml`): esegue raccolta e aggregazione e salva i risultati nel repository.
   L'avvio è dato da uno script esterno (Google Apps Script) e da un cron di riserva. Il workflow `test.yml` esegue i test quando si modificano
   script, regole o test.

Solo libreria standard di Python (3.12): nessuna dipendenza da installare.

## Come si calcolano gli indicatori

- **Unità di conto**: il *treno-giorno*, cioè numero del treno + giorno di servizio. Un treno visto da più stazioni, o sia in arrivo sia in
  partenza, è contato una sola volta.
- **Corse programmate** = effettuate + soppresse totalmente + soppresse parzialmente "senza passaggio" nella stazione. Le corse "nd" sono escluse
  dai calcoli e riportate a parte.
- **Ritardi di almeno 5' / 15'**: calcolati sulle corse **effettuate**. Un anticipo conta come puntuale.
- **Soppressioni totali e parziali**: calcolate sulle corse **programmate**.
- **Incidenza dei disservizi** = (soppresse + soppresse parzialmente + effettuate con ritardo di almeno 15') / programmate.
  Ogni corsa è contata una volta sola, anche se ha più problemi, quindi le percentuali non vanno sommate.
- **Direttrici**: assegnate dalle regole in `config/direttrici.csv` (prima regola che corrisponde: capolinea, eventuale percorso, eventuale
  numero di treno). I treni senza regola finiscono in "Altre direttrici".

## File principali

| Percorso | Contenuto |
|---|---|
| `config/stazioni.csv` | stazioni monitorate: codice ViaggiaTreno, nome, data di inizio |
| `config/direttrici.csv` | regole per assegnare un treno a una direttrice |
| `docs/dati/corse/*.csv` | una riga per treno, stazione e direzione; un file al giorno |
| `docs/dati/riepilogo.json` | indicatori calcolati, letti dal sito |
| `docs/dati/stato.json` | stato dell'ultima raccolta (ora, tabelle lette su previste, durata) |
| `tests/` | test automatici |

Colonne principali dei CSV giornalieri: `numero_treno`, `direzione` (arrivo/partenza), `stazione`, `controparte` (capolinea indicato dal
tabellone), `origine`/`destinazione` (dal dettaglio), `orario_programmato`, `orario_reale`, `ritardo_min` (negativo = anticipo), `stato`
(programmato, in_corso, effettuato, soppresso, parziale, nd), `parziale` (1 = soppressione parziale), `via` (Pioltello, Carnate, `-` = non
riconosciuto), `definitivo`, `stimato` (1 = ritardo stimato dall'ultimo rilevamento).

## Qualità e limiti

- Il sito segnala se l'ultima raccolta è parziale (meno dell'80% delle tabelle lette) o ferma da più di due ore.
- Nei giorni di sciopero pesante alcune corse soppresse possono scomparire dalle tabelle di ViaggiaTreno: le soppressioni potrebbero essere sottostimate.
- Le soppressioni parziali sono rilevate solo se ViaggiaTreno le riporta.

## Eseguire i test

```
python3 -m unittest discover -s tests -v
```

I test usano risposte inventate (nessuna richiesta di rete) e verificano la classificazione delle corse, la deduplicazione, gli indicatori,
le direttrici e la protezione dei file CSV.

## Eseguire in locale

```
python3 scripts/raccolta.py     # raccoglie (richiede rete verso ViaggiaTreno)
python3 scripts/aggrega.py      # ricalcola riepilogo.json e corse_complete.csv
```

## Sviluppo

Il codice è stato sviluppato con il supporto di Claude e verificato con ChatGPT e Gemini; l'autore effettua controlli a campione confrontando
gli esiti con le informazioni pubblicate sul sito di Trenord.
