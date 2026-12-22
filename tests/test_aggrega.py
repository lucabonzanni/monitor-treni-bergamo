# -*- coding: utf-8 -*-
"""Test dell'aggregazione: deduplicazione dei treni, indicatori, direttrici.
Si lanciano dalla cartella principale del progetto con:  python3 -m unittest discover -s tests -v
Usano righe inventate a mano, non i dati reali."""
import os
import sys
import unittest
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
os.chdir(RADICE)
sys.path.insert(0, str(RADICE / "scripts"))
import aggrega as A  # noqa: E402

STAZ = A.leggi_stazioni()
REGOLE = A.leggi_regole()
B, T, P = "S01529", "S01708", "S01528"


def riga(numero="2000", stato="effettuato", rit=0, staz=B, direzione="partenza", giorno="2026-12-15", **kw):
    r = {"numero_treno": numero, "stato": stato, "_rit": rit if stato == "effettuato" else None, "_staz": staz,
         "direzione": direzione, "data": giorno, "data_corsa_ms": "1000", "_ts": 1, "id": numero + staz + direzione,
         "origine": "", "destinazione": "", "controparte": "", "via": "", "parziale": "", "stimato": "", "cod_origine": "S01001"}
    r.update(kw)
    return r


class TestStatistiche(unittest.TestCase):
    def test_denominatori(self):
        rows = [riga(rit=0), riga("2", rit=20), riga("3", rit=6), riga("4", stato="soppresso"),
                riga("5", stato="parziale", parziale="1"), riga("6", stato="nd")]
        s = A.statistiche(rows)
        self.assertEqual(s["effettuate"], 3)
        self.assertEqual(s["programmate"], 5)            # effettuate + soppresse + parziali senza passaggio; "nd" escluse
        self.assertEqual(s["nd"], 1)
        self.assertEqual(s["n_ritardi_5"], 2)            # 20' e 6'
        self.assertEqual(s["n_ritardi_15"], 1)
        self.assertEqual(s["pct_ritardi_5"], 66.7)       # sulle effettuate: 2 su 3
        self.assertEqual(s["pct_soppresse"], 20.0)       # sulle programmate: 1 su 5
        self.assertEqual(s["disservizi"], 3)             # ritardo >= 15', soppressa, parziale
        self.assertEqual(s["pct_disservizi"], 60.0)

    def test_soglie_dei_ritardi(self):
        # da almeno 5' e da almeno 15': 4' e 14' non contano, 5' e 15' sì
        s = A.statistiche([riga("1", rit=4), riga("2", rit=5), riga("3", rit=14), riga("4", rit=15)])
        self.assertEqual((s["n_ritardi_5"], s["n_ritardi_15"], s["disservizi"]), (3, 1, 1))

    def test_corsa_con_due_problemi_conta_una_volta(self):
        rows = [riga("1", rit=30, parziale="1"), riga("2", rit=0)]
        s = A.statistiche(rows)
        self.assertEqual(s["disservizi"], 1)
        self.assertEqual(s["sopp_parziali"], 1)
        self.assertEqual(s["n_ritardi_15"], 1)

    def test_anticipo_conta_come_puntuale(self):
        s = A.statistiche([riga(rit=-4), riga("2", rit=10)])
        self.assertEqual(s["ritardo_medio"], 5.0)         # (0 + 10) / 2
        self.assertEqual(s["n_ritardi_5"], 1)

    def test_nessuna_corsa(self):
        s = A.statistiche([])
        self.assertEqual((s["programmate"], s["pct_disservizi"], s["ritardo_medio"]), (0, None, None))


class TestUnifica(unittest.TestCase):
    def test_stesso_treno_in_piu_stazioni_conta_una_volta(self):
        righe = [riga("2000", staz=B, controparte="MILANO CENTRALE"),
                 riga("2000", staz=T, direzione="arrivo", controparte="BERGAMO"),
                 riga("2000", staz=P, controparte="MILANO CENTRALE")]
        self.assertEqual(len(A.unifica(righe, STAZ, REGOLE)), 1)

    def test_giorni_diversi_sono_corse_diverse(self):
        righe = [riga("2000", data_corsa_ms="1000"), riga("2000", data_corsa_ms="2000", giorno="2026-12-16")]
        self.assertEqual(len(A.unifica(righe, STAZ, REGOLE)), 2)

    def test_numeri_diversi_sono_corse_diverse(self):
        self.assertEqual(len(A.unifica([riga("2000"), riga("2002")], STAZ, REGOLE)), 2)

    def test_stesso_numero_e_giorno_con_origini_diverse_e_lo_stesso_treno(self):
        # caso reale (es. 22622): in una soppressione parziale l'origine cambia (Bergamo / Verdello Dalmine),
        # ma il treno è lo stesso e non va contato due volte
        righe = [riga("22622", staz=B, cod_origine="S01529"), riga("22622", staz=T, cod_origine="S01600")]
        self.assertEqual(len(A.unifica(righe, STAZ, REGOLE)), 1)

    def test_prevale_la_riga_con_un_esito_rispetto_a_nd(self):
        righe = [riga("2000", staz=B, stato="nd"), riga("2000", staz=T, stato="soppresso")]
        u = A.unifica(righe, STAZ, REGOLE)
        self.assertEqual((len(u), u[0]["stato"]), (1, "soppresso"))

    def test_prevale_la_stazione_con_priorita_piu_alta(self):
        righe = [riga("2000", staz=T, rit=9), riga("2000", staz=B, rit=2)]
        u = A.unifica(righe, STAZ, REGOLE)
        self.assertEqual(u[0]["_staz"], B)


class TestDirettrici(unittest.TestCase):
    def d(self, da, a, via="", numero=""):
        return A.direttrice(da, a, REGOLE, via, numero)

    def test_bergamo_milano_dipende_dal_percorso(self):
        self.assertEqual(self.d("BERGAMO", "MILANO CENTRALE", "Pioltello"), "Bergamo-Milano via Pioltello")
        self.assertEqual(self.d("MILANO PORTA GARIBALDI", "BERGAMO", "Carnate"), "Bergamo-Milano via Carnate")

    def test_ordine_dei_capolinea_indifferente(self):
        self.assertEqual(self.d("BERGAMO", "BRESCIA"), self.d("BRESCIA", "BERGAMO"))

    def test_regole_per_numero_di_treno(self):
        self.assertEqual(self.d("BERGAMO", "MILANO PORTA GARIBALDI", "-", "2258"), "Bergamo-Milano via Pioltello")
        self.assertEqual(self.d("MILANO LAMBRATE", "ROVATO", "Pioltello", "10911"), "Milano-Brescia via Treviglio")
        self.assertEqual(self.d("MILANO CENTRALE", "ROVATO", "Pioltello", "2627"), "Milano-Verona via Treviglio")
        self.assertEqual(self.d("MILANO LAMBRATE", "CREMONA", "Pioltello", "10651"), "Cremona-Treviglio-Milano Porta Garibaldi")

    def test_treni_senza_regola_vanno_in_altre(self):
        self.assertEqual(self.d("BERGAMO", "PISA CENTRALE"), A.ALTRE)
        self.assertEqual(self.d("MILANO LAMBRATE", "TREVIGLIO", "Pioltello", "94003"), A.ALTRE)

    def test_soppressione_parziale_usa_il_capolinea_del_tabellone(self):
        # capolinea accorciato (Montello Gorlago): senza correzione finirebbe in "Altre direttrici"
        righe = [riga("10112", stato="parziale", parziale="1", origine="MILANO CENTRALE", destinazione="MONTELLO GORLAGO",
                      controparte="BRESCIA", direzione="partenza", staz=B)]
        u = A.unifica(righe, STAZ, REGOLE)
        self.assertEqual(u[0]["_direttrice"], "Bergamo-Brescia")


class TestCsv(unittest.TestCase):
    def test_protezione_formule(self):
        for v in ("=1+1", "+39", "@x", "-A1"):
            self.assertEqual(A.ripristina(A.proteggi(v)), v)
            self.assertTrue(A.proteggi(v).startswith("'"))

    def test_segnaposto_e_numeri_negativi_restano_intatti(self):
        for v in ("-", "-3", "0", "Pioltello"):
            self.assertEqual(A.proteggi(v), v)


if __name__ == "__main__":
    unittest.main()
