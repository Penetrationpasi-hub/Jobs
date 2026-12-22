"""Wochenabschluss für Waiblingen. Nur aggregierte Zahlen verlassen den Prozess."""
import csv
import json
import os
import re
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

from branchen import SEGMENTE, SEGMENT_KURZ, einordnung
from umkreis import im_umkreis

WEEK = timedelta(days=7)
CODES = {v: k for k, v in SEGMENTE.items()}
FORMS = dict(vollzeit='Vollzeit', teilzeit='Teilzeit', minijob='Minijob',
             ausbildung='Ausbildung', praktikum='Praktikum')
SKILLS = {'Führerschein B': r'führerschein.{0,20}\bB\b', 'Deutsch B2': r'deutsch.{0,25}\bB2\b',
          'Staplerschein': 'staplerschein|flurfördermittelschein', 'MS Office': r'\b(ms|microsoft)[ -]?office\b',
          'SAP': r'\bSAP\b', 'Excel': r'\bexcel\b', 'Englisch': 'englischkenntnisse', 'CNC': r'\bcnc\b'}


def rows(path):
    if path.exists():
        with path.open(encoding='utf-8-sig', newline='') as fp:
            yield from csv.DictReader(fp)


def load(path, default):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def sync(**params):
    base = os.environ['BOERSEN_URL'].rstrip('/')
    if not base.startswith('https://'):
        raise ValueError('HTTPS erforderlich')
    req = urllib.request.Request(base + '/api/market-sync?' + urllib.parse.urlencode(params),
                                 method='POST' if 'segment' in params else 'GET',
                                 headers={'Authorization': 'Bearer ' + os.environ['MARKET_SYNC_TOKEN']})
    with urllib.request.build_opener(NoRedirect).open(req, timeout=40) as response:
        return json.load(response)


def app_data(end):
    stats = Counter()
    for i in range(6, -1, -1):
        cursor = ''
        while True:
            batch = sync(date=str(end - timedelta(days=i)), cursor=cursor)
            for source, values in batch['stats'].items():
                stats.update(values)
            for group in batch['batches']:
                for row in group['rows']:
                    yield row
            cursor = batch['next']
            if not cursor:
                break
    yield stats


def gap(current, history, extra):
    """Einen Ausfall nur bei belegtem Quellverlust oder starkem Einbruch ergänzen."""
    candidates = {}
    if not current['limited']:
        return None
    for code in SEGMENTE:
        counts = [w['counts'].get(code, 0) for w in history if w['exact'] and not w['lost'] and w.get('days', 7) == 7]
        actual = current['counts'].get(code, 0) + extra.get(code, 0)
        if len(counts) == 4 and actual < median(counts) / 2:
            candidates[code] = median(counts) - actual
        for source in current['lost']:
            if history and source not in history[0]['lost']:
                missing = history[0][source].get(code, 0) - extra.get(code, 0)
                if missing > 0:
                    candidates[code] = max(candidates.get(code, 0), missing)
    return max(candidates, key=candidates.get, default=None)


def snapshot(data, all_jobs, end, exact, norm_ag):
    sj = load(data / 'scrapjobs_stand.json', {})
    refs = {r['refnr'] for r in rows(data / 'jobs_beobachtungen.csv') if r['datum'] == str(end)}
    stale = (sj.get('aktualisiert') or '')[:10] < str(end - timedelta(days=2))
    lost = []
    if not refs:
        lost.append('ba')
    if exact and (stale or sj.get('abgerufen') != str(end) or not sj.get('quellen_ok')):
        lost.append('sj')
    limited = bool(lost or not exact or sj.get('quellen_ok', 0) < sj.get('quellen_gesamt', 0))
    counts, ba, scrap = Counter(), Counter(), Counter()
    employers = set()
    total = added = 0
    start = str(end - timedelta(days=6))
    for job in all_jobs:
        if start <= job['first_seen'] <= str(end):
            added += 1
        from_ba = job['ba_refnr'] in refs
        from_sj = bool(job['scrapjobs_id'] and job['first_seen'] <= str(end) <= job['last_seen'])
        if not (job['offen'] == 'ja' if exact else from_ba or from_sj):
            continue
        total += 1
        employers.add(norm_ag(job['arbeitgeber']))
        code = CODES.get(job['branche'])
        if code:
            counts[code] += 1
            ba[code] += int(from_ba)
            scrap[code] += int(from_sj)
    days = len({r['datum'] for r in rows(data / 'snapshots_50km.csv')
                if start <= r['datum'] <= str(end) and r['methode'] == 'Tagesbeobachtungen'})
    return dict(end=str(end), days=days, total=total, added=added, employers=len(employers - {''}),
                coverage=sj.get('erfolgreiche_quellen'), counts=counts, ba=ba, sj=scrap, limited=limited, lost=lost, exact=exact,
                sources=f"{sj.get('quellen_ok', 0)}/{sj.get('quellen_gesamt', 0)}" if exact else 'unbekannt')


def change(value, previous, usable):
    return round(100 * (value - previous) / previous, 1) if usable and previous else None


def build_report(data, jobs, end, current, history, norm_ag, norm_title, online):
    start = str(end - timedelta(days=6))
    def identity(r):
        town = re.sub(r'\b(?:\d{2,5}|de|deutschland|baden-württemberg)\b', '', r['ort'].lower())
        return norm_ag(r['arbeitgeber']), norm_title(r['titel']), norm_title(town.split(',')[0])

    base = set()
    catalog = {}
    features = {}
    by_text = {}
    def include(row, key=None):
        key = key or row.get('stellen_id') or identity(row)
        by_text.setdefault(identity(row), set()).add(key)
        skills, forms = features.setdefault(key, (set(), set()))
        skills.update(set(row.get('skills', [])) & SKILLS.keys())
        forms.update(set(row.get('forms', [])) & FORMS.keys())
        for name, pattern in SKILLS.items():
            if re.search(pattern, row['titel'], re.I):
                skills.add(name)
        for form in FORMS:
            if re.search(r'\b' + form + r'\b', row['titel'], re.I):
                forms.add(form)
        return key

    for r in jobs:
        if r['first_seen'] <= str(end) and r['last_seen'] >= start:
            key = include(r)
            base.add(key)
            if r.get('scrapjobs_id'):
                catalog[r['scrapjobs_id']] = key
    extra = Counter()
    def supplement(r):
        if not im_umkreis(r['ort']) or not r['arbeitgeber'] or not r['titel']:
            return
        matches = by_text.get(identity(r), set())
        if len(matches) > 1:
            return  # Zusatzinformationen keiner von mehreren Filialen zuschreiben.
        include(r, next(iter(matches), None))
        if not matches:
            extra[einordnung(r['titel']).segment] += 1

    for row in rows(data / 'api_jobs_log.csv'):
        if start <= row['last_seen'] <= str(end):
            supplement(row)
    exchange = len(features) - len(base)
    stats = Counter()
    connected = False
    if online:
        try:
            for item in app_data(end):
                if isinstance(item, Counter):
                    stats = item
                    connected = True
                elif 'catalogId' in item:
                    key = catalog.get(item['catalogId'])
                    if key:
                        skills, forms = features[key]
                        skills.update(set(item['skills']) & SKILLS.keys())
                        forms.update(set(item['forms']) & FORMS.keys())
                else:
                    supplement(item)
        except (OSError, ValueError, KeyError, TypeError):
            print('App-Export unvollständig, keine bezahlte Ergänzung.')
    app = len(features) - len(base) - exchange
    runs = [r for r in rows(data / 'api_laeufe.csv') if start <= r['datum'] <= str(end)]
    cost = sum(float(r['kosten_usd']) for r in runs)
    failed = sum(r['status'] != 'ok' for r in runs)
    fill = 'Keine Nachsuche'
    before = len(features)
    code = gap(current, history, extra)
    if code and connected and current['exact'] and (end + timedelta(days=1)) == datetime.now(ZoneInfo('Europe/Berlin')).date():
        try:
            result = sync(date=str(end + timedelta(days=1)), segment=code)
            cost += result['kosten']
            fill = SEGMENT_KURZ[result.get('segment', code)] + ' · ' + result['status']
            for row in result['stellen']:
                supplement(row)
        except (OSError, ValueError, KeyError, TypeError):
            fill = 'Verbindung fehlgeschlagen, Kosten unklar'
    skills, forms = Counter(), Counter()
    for sk, fm in features.values():
        skills.update(sorted(sk))
        forms.update(sorted(fm))
    previous = history[0] if history else {}
    usable = (previous and current['exact'] and previous['exact'] and not current['lost']
              and not previous['lost'] and current['sources'] == previous['sources']
              and current.get('coverage') == previous.get('coverage'))
    metrics = [[label, current[key], change(current[key], previous.get(key),
                usable and (key != 'added' or current.get('days') == previous.get('days') == 7))]
               for label, key in [('Offene Stellen', 'total'), ('Neu erfasst', 'added'), ('Arbeitgeber', 'employers')]]
    groups = [[SEGMENT_KURZ[k], n, change(n, previous.get('counts', {}).get(k), usable)]
              for k, n in Counter(current['counts']).most_common(5)]
    hints = []
    if groups:
        hints.append(f'Für die Vermittlung zuerst {groups[0][0]} prüfen ({groups[0][1]} beobachtete Stellen).')
    increases = [g for g in groups if g[2] and g[2] > 0]
    if increases:
        best = max(increases, key=lambda g: g[2])
        hints.append(f'{best[0]} verzeichnet unter den Top 5 den stärksten Zuwachs (+{best[2]:g} %).')
    if skills:
        name, n = skills.most_common(1)[0]
        hints.append(f'{name} in {n} Anzeigen erwähnt. Im Gespräch klären, ob ein Nachweis vorliegt.')
    return dict(week=end.strftime('%G-W%V'), start=start, end=str(end), metrics=metrics, groups=groups,
                skills=skills.most_common(5), forms=[[v, forms[k]] for k, v in FORMS.items()],
                hints=hints, app=app if connected else None, exchange=exchange, gapJobs=len(features)-before,
                calls=stats['call'] if connected else None,
                saved=stats['hit']+stats['joined'] if connected else None, cost=round(cost, 4), fill=fill,
                days=current.get('days', 0), sources=current['sources'], lost=current['lost'], failed=failed, runs=len(runs),
                comparison=bool(usable), exact=current['exact'], sample=len(features),
                updated=datetime.now(ZoneInfo('Europe/Berlin')).isoformat(timespec='minutes'))


def weekly(wb, directory, jobs, stand, norm_ag, norm_title, online=False):
    data = Path(directory)
    today = date.fromisoformat(stand)
    archive = load(data / 'wochenberichte.json', [])
    snapshots = load(data / 'wochenstaende.json', {})
    if today.weekday() == 6:
        snapshots[stand] = snapshot(data, jobs, today, True, norm_ag)
        save(data / 'wochenstaende.json', dict(sorted(snapshots.items())[-6:]))
    end = today - timedelta(days=today.weekday()+1)
    if not archive or archive[0]['end'] < str(end):
        current = snapshots.get(str(end)) or snapshot(data, jobs, end, False, norm_ag)
        history = []
        for n in range(1, 5):
            item = snapshots.get(str(end - WEEK*n))
            if not item:
                break
            history.append(item)
        report = build_report(data, jobs, end, current, history, norm_ag, norm_title, online)
        archive = [report, *archive[:51]]
        save(data / 'wochenberichte.json', archive)
    render(wb, archive[0])


def render(wb, report):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.formatting.rule import DataBarRule
    from openpyxl.worksheet.properties import PageSetupProperties
    from openpyxl.worksheet.page import PageMargins
    ws = wb.create_sheet('Wochenbericht', 0)
    wb.active = 0
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.orientation = 'portrait'
    ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
    ws.page_margins = PageMargins(left=.35, right=.35, top=.4, bottom=.4, header=.1, footer=.1)
    for col, width in zip('ABCDEF', [25, 12, 14, 22, 12, 13]):
        ws.column_dimensions[col].width = width

    def cell(row, left, right, value, bg='F0F6F7', fg='163747', size=11, bold=False, height=23):
        if left != right:
            ws.merge_cells(start_row=row, end_row=row, start_column=left, end_column=right)
        c = ws.cell(row, left, value)
        c.font = Font(name='Calibri', size=size, bold=bold, color=fg)
        c.fill = PatternFill('solid', fgColor=bg)
        c.alignment = Alignment(vertical='center', horizontal='center' if left == right else 'left',
                                indent=0 if left == right else 1, wrap_text=True)
        ws.row_dimensions[row].height = height

    def heading(row, text):
        cell(row, 1, 6, text, '126759', 'FFFFFF', 11, True)

    def number(row, value, delta, col):
        cell(row, col, col, value, 'DDEEEB', bold=True)
        color = '445966' if not delta else '09725C' if delta > 0 else 'A33D24'
        cell(row, col+1, col+1, '–' if delta is None else f'{delta:+.1f} %'.replace('.', ','), fg=color)

    r = report
    cell(1, 1, 6, 'Arbeitsmarkt   /   Waiblingen + 50 km', '153646', 'FFFFFF', 20, True, 44)
    cell(2, 1, 6, f"{r['week']}     {r['start']} bis {r['end']}     ·     Erstellt {r['updated'][:16].replace('T', ' ')}")
    heading(4, 'BA und Karriereseiten    /    Sonntagsbestand und Veränderung zur Vorwoche')
    for i, (label, value, delta) in enumerate(r['metrics'], 5):
        cell(i, 1, 4, label)
        number(i, value, delta, 5)
    heading(9, 'Die fünf größten Berufssegmente')
    for i, (label, value, delta) in enumerate(r['groups'], 10):
        cell(i, 1, 4, label)
        number(i, value, delta, 5)
    ws.conditional_formatting.add('E10:E14', DataBarRule(start_type='num', start_value=0, end_type='max', color='81CABB'))
    heading(16, 'Qualifikationen und Beschäftigungsformen    /    Nennungen, Mehrfachauswahl möglich')
    for i, (label, value) in enumerate(r['skills'] or [('Keine Angaben', '–')], 17):
        cell(i, 1, 2, label)
        cell(i, 3, 3, value)
    for i, (label, value) in enumerate(r['forms'], 17):
        cell(i, 4, 5, label)
        cell(i, 6, 6, value)
    cell(22, 1, 6, f"{r['sample']} Anzeigen mit verfügbaren Titeln bzw. Merkmalen. Fehlende Angaben sind möglich.", size=10)
    heading(24, 'Hinweise für die Vermittlung')
    for i, line in enumerate(r['hints'], 25):
        cell(i, 1, 6, line, height=32)
    heading(29, 'Abdeckung und Kosten    /    Ergänzungen separat vom Bestand')
    app = r['app'] if r['app'] is not None else 'nicht verfügbar'
    cell(30, 1, 6, f"Zusätzliche Treffer   ·   Börsen {r['exchange']}    ·    App {app}    ·    Nachsuche {r['gapJobs']}")
    cell(31, 1, 6, f"BA {r['days']}/7 Tage · Karriereseiten {r['sources']} · Börsenfehler {r['failed']} von {r['runs']}    ·    {r['fill']}", height=32)
    usage = f"App-Aufrufe {r['calls']}    ·    Wiederverwendet {r['saved']}" if r['app'] is not None else 'App-Statistik fehlt'
    cell(32, 1, 6, f"Analyse ca. {r['cost']:.4f} USD    ·    {usage}")
    info = 'Vergleich mit der Vorwoche' if r['comparison'] else 'Kein belastbarer Vorwochenvergleich'
    if not r['exact']:
        info += ' · Rekonstruierter Bestand'
    if r['lost']:
        info += ' · Ausfall ' + ', '.join(r['lost']).upper()
    cell(33, 1, 6, info, '153646', 'FFFFFF', 10, True, 30)
    ws.print_area = 'A1:F33'
