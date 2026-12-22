"""Tests fuer das gemeinsame Format (python -m pytest -q)."""
import csv

import collect_jobs as c
from orte import ANDERE, OHNE_ORT, kreis_von


def test_kreis_von_ba_und_freitext():
    assert kreis_von("Waiblingen, Rems") == "Rems-Murr-Kreis"
    assert kreis_von("71332 Waiblingen DE-BW") == "Rems-Murr-Kreis"
    assert kreis_von("Winnenden, DE, 71364") == "Rems-Murr-Kreis"
    assert kreis_von("70376 Stuttgart-Bad Cannstatt Baden-Württemberg DE") == "Stuttgart"
    # laengster Name gewinnt, "Murr" nur als ganzes Wort
    assert kreis_von("Weissach im Tal") == "Rems-Murr-Kreis"
    assert kreis_von("Weissach, Württemberg") == "Landkreis Böblingen"
    assert kreis_von("Kirchberg an der Murr") == "Rems-Murr-Kreis"
    assert kreis_von("Murr, Württemberg") == "Landkreis Ludwigsburg"
    assert kreis_von("Wien, AT") == ANDERE
    assert kreis_von("") == OHNE_ORT


def _ba(refnr, ag, titel, beruf, first, last, ort="Waiblingen, Rems"):
    return {"refnr": refnr, "region": "waiblingen_30km", "beruf": beruf,
            "titel": titel, "arbeitgeber": ag, "ort": ort,
            "first_seen": first, "last_seen": last}


def _sj(sid, ag, titel, first, last, aktiv="ja", ort="71332 Waiblingen DE"):
    return {"id": sid, "quelle": "x", "arbeitgeber": ag, "titel": titel,
            "ort": ort, "url": "https://example.org/" + sid,
            "veroeffentlicht": "", "first_seen": first, "last_seen": last,
            "aktiv": aktiv}


def test_baue_stellen_alle(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "DATA", str(tmp_path))
    log = [
        _ba("1", "Muster Maschinenbau GmbH", "Industriemechaniker (m/w/d)",
            "Industriemechaniker/in", "2026-11-01", "2026-11-17"),
        # gleicher Titel, aber laengst beendet -> kein Partner
        _ba("2", "Muster Maschinenbau GmbH", "Elektroniker (m/w/d)",
            "Elektroniker/in", "2026-07-01", "2026-07-10"),
        _ba("3", "Andere Firma AG", "Pflegefachkraft (m/w/d)",
            "Pflegefachmann/-frau", "2026-11-01", "2026-11-17"),
    ]
    sj = [
        _sj("a", "Muster Maschinenbau", "Industriemechaniker (w/m/d)",
            "2026-11-08", "2026-11-08"),
        _sj("b", "Muster Maschinenbau", "Elektroniker (m/w/d)",
            "2026-11-08", "2026-11-08"),
        _sj("c", "Klinik XY", "Pflegefachkraft (m/w/d)",
            "2026-11-08", "2026-11-08", aktiv="nein"),
    ]
    alle = c.baue_stellen_alle(log, sj, "2026-11-17")
    by = {r["stellen_id"]: r for r in alle}
    assert len(alle) == 5                      # 3 BA + 3 SJ - 1 Doppelte
    assert by["BA:1"]["herkunft"] == "beide"
    assert by["BA:1"]["scrapjobs_id"] == "a"
    assert by["BA:1"]["offen"] == "ja"
    assert by["BA:2"]["herkunft"] == "BA" and by["BA:2"]["offen"] == "nein"
    assert by["SJ:b"]["herkunft"] == "Karriereseite"
    assert by["SJ:b"]["beruf"] == "Elektroniker/in"      # ueber Titel
    assert by["SJ:b"]["beruf_quelle"] == "Titel-Abgleich"
    assert by["SJ:c"]["offen"] == "nein"
    assert by["SJ:c"]["branche"] == "Medizinische u. nicht-medizinische Gesundheitsberufe"
    assert all(r["kreis"] == "Rems-Murr-Kreis" for r in alle)
    with open(tmp_path / "stellen_alle.csv", encoding="utf-8") as fh:
        assert len(list(csv.DictReader(fh))) == 5


def test_eindeutige_paare_und_verschiedene_filialen(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "DATA", str(tmp_path))
    date = "2026-12-22"
    b = _ba("a", "Markt GmbH", "Verkauf", "Verkäufer", date, date)
    s = _sj("b", "Markt", "Verkauf (w/m/d)", date, date)
    assert len(c.baue_stellen_alle([b], [s], date)) == 1
    assert len(c.baue_stellen_alle([b, dict(b, refnr="c")], [s], date)) == 3
    assert len(c.baue_stellen_alle([b], [s, dict(s, id="c")], date)) == 3
    for changes in (dict(ort="Fellbach"), dict(ort="71334 Waiblingen"),
                    dict(arbeitgeber="Markt Süd GmbH")):
        assert len(c.baue_stellen_alle([dict(b, **changes)], [s], date)) == 2
    assert len(c.baue_stellen_alle([dict(b, anstellung="Teilzeit")], [dict(s, anstellung="Vollzeit")], date)) == 2


def test_standorte_ablauf_und_ausfall(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "DATA_DIR", tmp_path)
    job = dict(id="1", title="Koch", company="Küche", url="https://firma.de/1",
               location="Köln", arbeitsorte=["Köln", "Stuttgart", "Waiblingen"],
               zuletztGesehen="2026-12-15", erstmalsGesehen="2026-11-30")
    monkeypatch.setattr(c, "lade_scrapjobs_json", lambda: {
        "aktualisiert": "2026-12-22", "stellen": [job, dict(job, id="2", arbeitsmodell="remote"),
            dict(job, id="3", ortQuelle="arbeitgebersitz"), dict(job, id="4", bewerbungsfrist="2026-12-21"),
            dict(job, id="5", url="javascript:alert()"), dict(job, id="6", title=""),
            dict(job, id="7", zuletztGesehen="2026-12-14")]})
    def read():
        with (tmp_path / "scrapjobs_log.csv").open() as f:
            return list(csv.DictReader(f))
    c.update_scrapjobs("2026-12-22")
    assert [(r["id"], r["ort"], r["aktiv"]) for r in read()] == [("1", "Waiblingen", "ja")]
    def offline():
        raise OSError("offline")
    monkeypatch.setattr(c, "lade_scrapjobs_json", offline)
    c.update_scrapjobs("2026-12-23")
    assert [(r["first_seen"], r["last_seen"], r["aktiv"]) for r in read()] == [
        ("2026-11-30", "2026-12-15", "nein")]
