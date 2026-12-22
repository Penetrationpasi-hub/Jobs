from collections import Counter
from datetime import date
import json

from openpyxl import Workbook
import wochenbericht as w


def state(n=100, limited=False, lost=None):
    return dict(counts={'S22': n}, exact=True, limited=limited, lost=lost or [],
                ba={'S22': 70}, sj={'S22': 30}, sources='20/20', total=n, added=10, employers=4)


def test_luecke():
    weeks = [state()] * 4
    assert w.gap(state(20), weeks, {}) is None
    assert w.gap(state(20, True), weeks[:3], {}) is None
    assert w.gap(state(49, True), weeks, {}) == 'S22'
    assert w.gap(state(49, True), weeks, {'S22': 1}) is None
    assert w.gap(state(70, True, ['sj']), weeks, {}) == 'S22'
    assert w.gap(state(70, True, ['sj']), weeks, {'S22': 30}) is None


def test_import_and_excel(tmp_path, monkeypatch):
    end = date(2026, 12, 13)
    job = dict(titel='Koch', arbeitgeber='Testbetrieb', ort='Waiblingen', first_seen='2026-12-10',
               last_seen='2026-12-13', scrapjobs_id='sj1')
    extra = dict(job, arbeitgeber='Anderer Betrieb')
    monkeypatch.setattr(w, 'app_data', lambda _: iter([
        job, extra, extra, dict(job, ort='Berlin'), dict(catalogId='sj1', skills=['Excel'], forms=['teilzeit']),
        Counter(call=4, hit=2, joined=1)]))
    report = w.build_report(tmp_path, [job], end, state(120), [state()], str.lower, str.lower, True)
    assert report['app'] == 1 and report['sample'] == 2
    assert report['saved'] == 3 and report['calls'] == 4
    assert report['skills'] == [('Excel', 1)]
    assert report['metrics'][0][2] == 20
    assert 'Testbetrieb' not in json.dumps(report)
    wb = Workbook()
    w.render(wb, report)
    assert wb.active.title == 'Wochenbericht'
    assert wb.active.page_setup.fitToHeight == wb.active.page_setup.fitToWidth == 1
    assert wb.active['E5'].value == 120


def test_absent_app_is_not_zero(tmp_path):
    r = w.build_report(tmp_path, [], date(2026, 12, 13), state(), [], str.lower, str.lower, False)
    assert r['app'] is None and r['calls'] is None and not r['comparison']
    assert r['cost'] == 0


def test_verschiedene_quellen_bei_gleicher_anzahl(tmp_path):
    a, b = state(), state()
    a['coverage'], b['coverage'] = ['Klinik'], ['Handel']
    report = w.build_report(tmp_path, [], date(2026, 12, 13), a, [b], str.lower, str.lower, False)
    assert not report['comparison']
    assert all(delta is None for _, _, delta in report['metrics'])


def test_luecke_nur_einmal_montags(tmp_path, monkeypatch):
    end = date(2026, 12, 13)
    class Monday:
        @staticmethod
        def now(tz):
            from datetime import datetime
            return datetime(2026, 12, 14, 9, tzinfo=tz)
    monkeypatch.setattr(w, 'datetime', Monday)
    calls = []
    def fetch(**params):
        calls.append(params)
        return dict(kosten=.015, stellen=[], status='ok', segment=params['segment'])
    monkeypatch.setattr(w, 'sync', fetch)
    monkeypatch.setattr(w, 'app_data', lambda _: iter([Counter()]))
    snapshot = state(40, limited=True)
    data = {str(end): snapshot, **{str(end-w.WEEK*n): state() for n in range(1, 5)}}
    w.save(tmp_path/'wochenstaende.json', data)
    for _ in range(2):
        w.weekly(Workbook(), tmp_path, [], '2026-12-14', str.lower, str.lower, True)
    assert calls == [dict(date='2026-12-14', segment='S22')]


def test_verschiedene_stellen_ids_trotz_gleichem_titel(tmp_path):
    job = dict(arbeitgeber="Firma", ort="Stuttgart", titel="Verkauf", first_seen="2026-12-11",
               last_seen="2026-12-13", stellen_id="BA:1")
    report = w.build_report(tmp_path, [job, dict(job, stellen_id="BA:2")], date(2026, 12, 13),
                            state(), [], str.lower, str.lower, False)
    assert report["sample"] == 2
