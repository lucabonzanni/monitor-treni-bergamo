# -*- coding: utf-8 -*-
"""Test della raccolta: come viene classificata una corsa a partire dal dettaglio di ViaggiaTreno.
Si lanciano dalla cartella principale del progetto con:  python3 -m unittest discover -s tests -v
Non fanno richieste di rete: usano risposte inventate, costruite a mano."""
import os
import sys
import unittest
from datetime import datetime
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
os.chdir(RADICE)
sys.path.insert(0, str(RADICE / "scripts"))
import raccolta as R  # noqa: E402

MIN = 60000
TS = int(datetime(2026, 12, 15, 8, 0, tzinfo=R.RM).timestamp() * 1000)   # treno delle 8:00
DOPO = TS + 60 * MIN      # un'ora dopo la partenza
PRIMA = TS - 120 * MIN    # due ore prima


def riga(direzione="partenza", controparte="MILANO CENTRALE"):
    return {"id": "x", "data": "2026-12-15", "direzione": direzione, "numero_treno": "2000", "controparte": controparte,
            "orario_programmato": "08:00", "orario_reale": "", "ritardo_min": "", "stato": "programmato",
            "provvedimento": "", "tipo_treno": "", "fermate_soppresse": "", "motivo_ritardo": "", "definitivo": "0",
            "aggiornato_il": "", "ts_programmato": str(TS), "cod_origine": "S01001", "data_corsa_ms": str(TS),
            "via": "", "parziale": "", "stimato": "", "stazione": "S01529", "origine": "", "destinazione": ""}


def fermata_bg(ritardo, reale_dopo_min=None, tipo=1):
    f = {"id": "S01529", "stazione": "BERGAMO", "partenza_teorica": TS, "ritardoPartenza": ritardo, "actualFermataType": tipo}
    if reale_dopo_min is not None:
        f["partenzaReale"] = TS + reale_dopo_min * MIN
    return f


def dettaglio(fermate, prov=0, tipo="PG", saltate=None):
    return {"origine": "BERGAMO", "destinazione": "MILANO CENTRALE", "provvedimento": prov, "tipoTreno": tipo,
            "fermate": fermate, "fermateSoppresse": saltate or []}


class TestClassificazione(unittest.TestCase):
    def esegui(self, d, adesso=DOPO, **kw):
        r = riga(**kw)
        R.aggiorna_da_dettaglio(r, d, adesso)
        return r

    def test_treno_puntuale(self):
        r = self.esegui(dettaglio([fermata_bg(0, 0)]))
        self.assertEqual((r["stato"], r["ritardo_min"], r["definitivo"], r["parziale"]), ("effettuato", "0", "1", ""))

    def test_ritardo_registrato(self):
        r = self.esegui(dettaglio([fermata_bg(7, 7)]))
        self.assertEqual((r["stato"], r["ritardo_min"]), ("effettuato", "7"))

    def test_anticipo_e_ritardo_negativo(self):
        r = self.esegui(dettaglio([fermata_bg(-2, -2)]))
        self.assertEqual((r["stato"], r["ritardo_min"]), ("effettuato", "-2"))

    def test_soppressione_totale_da_provvedimento(self):
        r = self.esegui(dettaglio([fermata_bg(0)], prov=1))
        self.assertEqual((r["stato"], r["ritardo_min"], r["definitivo"]), ("soppresso", "", "1"))

    def test_soppressione_totale_da_tipo_ST(self):
        r = self.esegui(dettaglio([fermata_bg(0)], tipo="ST"))
        self.assertEqual(r["stato"], "soppresso")

    def test_soppressione_totale_se_tutte_le_fermate_sono_saltate(self):
        r = self.esegui(dettaglio([fermata_bg(0)], saltate=["BERGAMO"]))
        self.assertEqual(r["stato"], "soppresso")

    def test_parziale_con_stazione_non_servita(self):
        altra = {"id": "S01700", "stazione": "TREVIGLIO", "actualFermataType": 1}
        r = self.esegui(dettaglio([fermata_bg(0, tipo=3), altra], prov=2, saltate=["BERGAMO"]))
        self.assertEqual((r["stato"], r["parziale"], r["ritardo_min"]), ("parziale", "1", ""))

    def test_parziale_ma_stazione_servita_resta_effettuato(self):
        # salta un'altra fermata (Carnate): per Bergamo c'è il passaggio e il ritardo si misura
        altra = {"id": "S01700", "stazione": "CARNATE", "actualFermataType": 3}
        r = self.esegui(dettaglio([fermata_bg(4, 4), altra], saltate=["CARNATE"]))
        self.assertEqual((r["stato"], r["parziale"], r["ritardo_min"]), ("effettuato", "1", "4"))

    def test_treno_futuro_resta_programmato(self):
        r = self.esegui(dettaglio([fermata_bg(0)]), adesso=PRIMA)
        self.assertEqual((r["stato"], r["definitivo"]), ("programmato", "0"))

    def test_treno_passato_senza_dati_e_in_corso(self):
        r = self.esegui(dettaglio([fermata_bg(0)]))
        self.assertEqual((r["stato"], r["definitivo"]), ("in_corso", "0"))

    def test_dettaglio_di_un_altro_treno_con_lo_stesso_numero_e_scartato(self):
        estraneo = {"origine": "MILANO CADORNA", "destinazione": "NOVARA NORD",
                    "fermate": [{"id": "S01900", "stazione": "SARONNO"}], "provvedimento": 1}
        r = riga(direzione="arrivo", controparte="MILANO PORTA GARIBALDI")
        self.assertFalse(R.aggiorna_da_dettaglio(r, estraneo, DOPO))
        self.assertEqual(r["stato"], "programmato")   # nessuna soppressione attribuita per errore

    def test_percorso(self):
        self.assertEqual(R.percorso({"fermate": [{"stazione": "PIOLTELLO LIMITO"}]}), "Pioltello")
        self.assertEqual(R.percorso({"fermate": [{"stazione": "CARNATE USMATE"}]}), "Carnate")
        self.assertEqual(R.percorso({"fermate": [{"stazione": "LECCO"}]}), "-")
        self.assertEqual(R.percorso({}), "")


class TestTabella(unittest.TestCase):
    class Arch:
        def __init__(self): self.d = {}
        def righe(self, g): return self.d.setdefault(g, {})

    def item(self, **kw):
        base = {"numeroTreno": 2000, "orarioPartenza": TS, "destinazione": "MILANO CENTRALE", "categoria": "REG",
                "codOrigine": "S01001", "millisDataPartenza": TS}
        base.update(kw)
        return base

    def test_nuova_corsa_e_doppione(self):
        a = self.Arch()
        self.assertTrue(R.aggiungi_da_tabella(a, self.item(), "partenza", "adesso", "S01529"))
        self.assertFalse(R.aggiungi_da_tabella(a, self.item(), "partenza", "adesso", "S01529"))   # stessa corsa, non si duplica
        self.assertEqual(len(a.righe("2026-12-15")), 1)

    def test_stessa_corsa_in_due_stazioni_sono_due_righe(self):
        a = self.Arch()
        R.aggiungi_da_tabella(a, self.item(), "partenza", "adesso", "S01529")
        R.aggiungi_da_tabella(a, self.item(), "partenza", "adesso", "S01708")
        self.assertEqual(len(a.righe("2026-12-15")), 2)

    def test_categorie_a_lunga_percorrenza_escluse(self):
        a = self.Arch()
        self.assertFalse(R.aggiungi_da_tabella(a, self.item(categoria="FR"), "partenza", "adesso", "S01529"))


class TestCsv(unittest.TestCase):
    def test_protezione_formule(self):
        for v in ("=SUM(A1)", "+39", "@x", "-A1", "-1+1"):
            self.assertEqual(R.proteggi(v), "'" + v)
            self.assertEqual(R.ripristina(R.proteggi(v)), v)

    def test_valori_che_non_vanno_protetti(self):
        for v in ("-", "-2", "-14", "0", "BERGAMO", ""):
            self.assertEqual(R.proteggi(v), v)


if __name__ == "__main__":
    unittest.main()
