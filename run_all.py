"""Recalculates everything after an input has been changed: python run_all.py

1. Change the input in rfnbo_model.py (BASE, CONFIG, EXPORT or EXPORT_GAS).
2. Run this file (about 2 minutes).
3. Take everything from the folder export:
   Figure_*.png         figures, numbered as in the manuscript
   Article_tables.xlsx  result tables as in the manuscript, changed cells in yellow
   RFNBO_results.xlsx   all results
   changes.csv          reported values before and after the change, with their place in the manuscript
The export of the run before is kept in export_previous.
"""
import csv, json, os, pathlib, shutil, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent


def values(o, e):
    """Reported values: (place in the manuscript, name) -> value"""
    v = {}; R, RN = o['R']['cost'], o['RN']['base']['cost']; mix = lambda s: ', '.join(f'{k} {x:.0f}' for k, x in s['X'].items())
    for c, s in o['single'].items():
        v['Table 4', f'{c}, EUR per accounted GJ'] = s['per_acc']; v['Table 4', f'{c}, annual cost of the full target'] = s['full']
        for q in ('p5', 'p95'): v['Table 4', f'{c}, {q}'] = o['mc'][c][q]
    for k in ('LC', 'LC-NI'):
        v['Table 5', f'{k}, portfolio [TJ]'] = mix(o[k]); v['Table 5', f'{k}, cost'] = o[k]['cost']; v['Table 5', f'{k}, incl. end-user cost'] = o[k]['enduser']
        for q in ('p5', 'p95'): v['Table 5', f'{k}, {q}'] = o['mc'][k.replace('LC-', '')][q]
    v['Section 3.2', 'R'], v['Section 3.2', 'R-N'] = R, RN
    v['Section 3.3', 'production price at which grid e-methane is replaced [EUR/MWh]'] = o['grid_breakeven']
    for n, x in (('LC-R', o['LC']['cost']-R), ('NI-R', o['LC-NI']['cost']-R), ('LC-RN', o['LC']['cost']-RN)):
        v['Table 6', f'premium {n}'] = x
        for q in ('p5', 'med', 'p95', 'p_neg'): v['Table 6', f'premium {n}, {q}'] = o['mc'][n][q]
    for d, s in o['R_storage'].items(): v['Section 3.4', f'premium LC-R with {d} days of storage in the refinery'] = s['LC']
    for t, reg in (('Table 8', 'LC'), ('Table 10', 'G1')):
        for k in ('base', 'ST25', 'ST50', 'STE'):
            for a in 'AN': v[t, f'{k}-{a}'] = o['stress'][f'{k}-{a}|{reg}']['cost']
    for k in ('ST25', 'ST50', 'STE'): v['Table 8', f'R-N at {k}'] = o['RN'][k]['cost']
    v['Section 3.5', 'import mark-up at which domestic production enters'] = o['threshold']['LC']['markup']
    for k, x in o['marginal'].items(): v['Section 3.5', f'marginal cost {k} [EUR per accounted GJ]'] = x
    for k, s in o['variants'].items():
        for n, x in (('LC', s['LC']['cost']), ('LC-NI', s['NI']['cost']), ('R', s['R'])): v['Table 9', f'{k}, {n}'] = x
        v['Table 9', f'{k}, LC portfolio [TJ]'] = mix(s['LC'])
    for k in ('G1-R', 'LC-R1', 'NI-R1', 'LC-RN1', 'G1-R1'):
        for q in ('p5', 'med', 'p95', 'p_neg'): v['Table 11', f'premium {k}, {q}'] = o['mc'][k][q]
    for k in ('LC', 'LC-NI', 'STE-N'):
        for q in ('ct_diesel', 'gdp25', 'per_inh', 'hh', 'truck'): v['Table 12', f'{k}, {q}'] = e[k][q]
    return v


def main():
    os.chdir(HERE); load = lambda f: json.load(open(f)); old = None; E, P = pathlib.Path('export'), pathlib.Path('export_previous')
    if pathlib.Path('results.json').exists() and pathlib.Path('economics.json').exists():
        old = values(load('results.json'), load('economics.json'))
        for f in ('results', 'economics'): shutil.copy(f'{f}.json', f'{f}_previous.json')
    if E.exists(): shutil.copytree(E, P, dirs_exist_ok=True)
    E.mkdir(exist_ok=True)
    for f in E.iterdir():      # a file that is open in Excel cannot be replaced; say so before the long run
        try: open(f, 'a').close()
        except PermissionError: sys.exit(f'Please close {f} and start again.')
    for f, *arg in (('run_cases.py',), ('economics.py',), ('figures.py', str(E)), ('export_excel.py', str(E/'RFNBO_results.xlsx')), ('export_tables.py', str(E/'Article_tables.xlsx'))):
        print('running', f, flush=True); subprocess.run([sys.executable, f, *arg], check=True, stdout=subprocess.DEVNULL if f == 'economics.py' else None)
    figs = [f.name for f in sorted(E.glob('Figure_*.png')) if (P/f.name).exists() and (P/f.name).read_bytes() != f.read_bytes()]
    if P.exists(): print('changed figures:', ', '.join(figs) if figs else 'none')
    if old is None: return print('No earlier results.json, so there is nothing to compare.')
    new = values(load('results.json'), load('economics.json')); n = 0
    with open(E/'changes.csv', 'w', newline='', encoding='utf-8-sig') as h:
        w = csv.writer(h); w.writerow(('Place in manuscript', 'Value', 'Before', 'After', 'Changed'))
        for k, x in new.items():
            b = old.get(k); num = isinstance(x, float) and isinstance(b, (int, float)); ch = abs(x-b) > 1e-6 if num else x != b; n += ch
            w.writerow((*k, round(b, 3) if num else b, round(x, 3) if num else x, 'yes' if ch else ''))
    print(f'{n} of {len(new)} reported values changed; see export/changes.csv')


if __name__ == '__main__': main()
