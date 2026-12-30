"""Recalculates everything after an input has been changed: python run_all.py

1. Change the input in rfnbo_model.py (BASE, CONFIG, EXPORT or EXPORT_GAS).
2. Run this file (about 1 to 4 minutes).
3. Take everything from the folder export:
   Figure_*.png         figures, numbered as in the manuscript
   Article_tables.xlsx  result tables as in the manuscript, changed cells in yellow
   RFNBO_results.xlsx   all results
   changes.csv          reported values before and after the change, with their place in the manuscript
   *.json, mc_draws.npz raw results, read by the scripts for figures and tables
The export of the run before is kept in export_previous.
"""
import csv, json, os, pathlib, shutil, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent


def values(o, e):
    """Reported values: (place in the manuscript, name) -> value"""
    v = {}; R, RN = o['R']['cost'], o['RN']['base']['cost']; mix = lambda s: ', '.join(f'{k} {x:.0f}' for k, x in s['X'].items())
    pm = o.get('premium', {}); mc = o['mc']
    for c, s in o['single'].items():
        v['Table 2', f'{c}, EUR per accounted GJ'] = s['per_acc']; v['Table 2', f'{c}, annual cost of the full target'] = s['full']
        v['Table 2', f'{c}, annual cost of the full target including vehicles'] = s['full']+s['enduser']-s['cost']
        for q in ('p5', 'p95'): v['Table 2', f'{c}, {q}'] = mc[c][q]
    for k in ('LC', 'LC-NI'):
        v['Table 3', f'{k}, portfolio [TJ]'] = mix(o[k]); v['Table 3', f'{k}, cost'] = o[k]['cost']
        for q in ('p5', 'p95'): v['Table 3', f'{k}, {q}'] = mc[k.replace('LC-', '')][q]
    v['Section 3.2', 'R'], v['Section 3.2', 'R-N'] = R, RN
    v['Section 3.3', 'production price at which grid e-methane is replaced [EUR/MWh]'] = o['grid_breakeven']
    for k in ('LC', 'NI', 'LC-N'):
        if k in pm: v['Section 3.4', f'premium {k}'] = pm[k]['premium']
        if 'veh' in o: v['Table 3', f'{k}, cost including vehicles'], v['Table 3', f'premium {k}, including vehicles'] = o['veh'][k]['without'], o['veh'][k]['premium']
    for k in ('P_LC', 'P_NI', 'P_LCN', 'P_3d', 'P_0d', 'P_G1', 'P_R1', 'P_NIR1'):
        for q in ('p5', 'med', 'p95', 'p_zero'):
            if k in mc: v['Tables 3 and S9', f'premium {k}, {q}'] = mc[k][q]
    for k in ('LC, 3 days', 'LC, 0 days', 'NI, 3 days', 'NI, 0 days', 'LC, grey 6', 'LC, export storage 7 days'):
        if k in pm: v['Section 3.4', f'premium {k}'] = pm[k]['premium']
    for k, x in o.get('premium_zero', {}).items(): v['Sections 3.4 and 3.5', f'premium is zero, {k}'] = x
    for t, reg in (('Table 4', 'LC'), ('Table S11', 'G1')):
        for k in ('base', 'ST25', 'ST50', 'STE'):
            for a in 'AN': v[t, f'{k}-{a}'] = o['stress'][f'{k}-{a}|{reg}']['cost']
    for k in ('ST25', 'ST50', 'STE'):
        v['Table 4', f'R-N at {k}'] = o['RN'][k]['cost']
        for a in 'AN':
            if f'{k}-{a}' in pm: v['Table 4', f'premium {k}-{a}'] = pm[f'{k}-{a}']['premium']
    v['Section 3.5', 'import mark-up at which domestic production enters'] = o['threshold']['LC']['markup']
    for k, x in o['marginal'].items(): v['Section 3.5', f'marginal cost {k} [EUR per accounted GJ]'] = x
    for k, s in o['variants'].items():
        for n, x in (('LC', s['LC']['cost']), ('LC-NI', s['NI']['cost']), ('R', s['R'])): v['Tables 5 and S10', f'{k}, {n}'] = x
        v['Tables 5 and S10', f'{k}, LC portfolio [TJ]'] = mix(s['LC'])
        if k in pm: v['Tables 5 and S10', f'{k}, premium with imports'], v['Tables 5 and S10', f'{k}, premium without imports'] = pm[k]['premium'], pm[k+'|NI']['premium']
    for k in ('LC', 'LC-NI', 'STE-N'):
        for q in ('ct_diesel', 'gdp25', 'per_inh', 'hh', 'truck'): v['Table S12', f'{k}, {q}'] = e[k][q]
    return v


def main():
    os.chdir(HERE); load = lambda f: json.load(open(f)); old = None; E, P = pathlib.Path('export'), pathlib.Path('export_previous')
    if (E/'results.json').exists() and (E/'economics.json').exists(): old = values(load(E/'results.json'), load(E/'economics.json'))
    if E.exists(): shutil.copytree(E, P, dirs_exist_ok=True)
    E.mkdir(exist_ok=True)
    for f in E.iterdir():      # a file that is open in Excel or Word cannot be replaced; say so before the long run
        try: open(f, 'a').close()
        except PermissionError: sys.exit(f'Please close {f} and start again.')
    for f, *arg in (('run_cases.py',), ('economics.py',), ('figures.py', str(E)), ('export_excel.py', str(E/'RFNBO_results.xlsx')), ('export_tables.py', str(E/'Article_tables.xlsx'))):
        print('running', f, flush=True); subprocess.run([sys.executable, f, *arg], check=True, stdout=subprocess.DEVNULL if f == 'economics.py' else None)
    figs = [f.name for f in sorted(E.glob('Figure_*.png')) if (P/f.name).exists() and (P/f.name).read_bytes() != f.read_bytes()]
    if P.exists(): print('changed figures:', ', '.join(figs) if figs else 'none')
    if old is None: return print('No earlier export/results.json, so there is nothing to compare.')
    new = values(load(E/'results.json'), load(E/'economics.json')); n = 0
    with open(E/'changes.csv', 'w', newline='', encoding='utf-8-sig') as h:
        w = csv.writer(h); w.writerow(('Place in manuscript', 'Value', 'Before', 'After', 'Changed'))
        for k, x in new.items():
            b = old.get(k); num = isinstance(x, float) and isinstance(b, (int, float)); ch = abs(x-b) > 1e-6 if num else x != b; n += ch
            w.writerow((*k, round(b, 3) if num else b, round(x, 3) if num else x, 'yes' if ch else ''))
    print(f'{n} of {len(new)} reported values changed; see export/changes.csv')


if __name__ == '__main__': main()
