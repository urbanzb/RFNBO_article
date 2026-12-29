"""Writes the result tables of the manuscript, rounded and laid out as in draft 4_12, to an Excel workbook with one sheet per table.

python export_tables.py [output.xlsx]. If results.json and economics.json exist in the folder export_previous, changed cells are marked yellow.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
EXPORT_DIR = pathlib.Path(__file__).resolve().parent/'export'; EXPORT_DIR.mkdir(exist_ok=True)      # folder for all outputs
PREVIOUS = EXPORT_DIR.with_name('export_previous')      # outputs of the run before
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import rfnbo_model as M

ROUTE = {'H2': 'H2 trucks', 'CH4': 'e-methane', 'MeOH': 'e-methanol', 'GSL': 'e-gasoline', 'DSL': 'e-diesel', 'KER': 'e-kerosene'}
VARIANT = {'SV-E1': 'solar-dominated PPA', 'SV-E2': 'new run-of-river hydro', 'SV-E3': 'PV + battery', 'SV-E4': 'monthly correlation', 'SV-C1': 'DAC only (domestic)',
           'SV-C2': 'biogenic CO2 and DAC only', 'SV-S1': 'continuous methanation', 'SV-A1': '0.7% synthetic share', 'SV-A2': 'no synthetic fuel at airports', 'SV-A3': 'ReFuelEU pooling (100 TJ)',
           'SV-G1': 'grid e-methane not claimable', 'SV-X1': 'export WACC 11% / 10%', 'SV-X2': 'domestic technology costs', 'SV-X3': 'DAC at export sites', 'SV-X4': 'literature e-diesel price',
           'SV-D1': 'NECP existing measures', 'SV-M1': 'without methanol', 'SV-M2': '3 vol% methanol', 'SV-R1': 'refinery multiplier 1'}
PRICE = (('base', 'Production cost'), ('ST25', '+25% (ST25)'), ('ST50', '+50% (ST50)'), ('STE', 'EASA price (STE)'))


def num(x, d=1, sign=False):
    s = f'{x:,.{d}f}'
    if float(s.replace(',', '')) == 0: return s.lstrip('-')
    return ('+' if sign and x > 0 else '')+s.replace('-', '−')


def rng(m, sep='–'): return f"[{num(m['p5'])}{sep}{num(m['p95'])}]"


def portfolio(X):
    """Portfolio in words, e.g. imported e-methanol 145 + imported e-kerosene 153"""
    out = []; truck = M.BASE['truck_km']/100*M.BASE['gas_cons']*M.LHV_CH4/1e6      # TJ per CNG truck and year
    for a, n in (('imp', 'grid e-methane'), ('dom', 'domestic e-methane')):
        e, w = X.get(f'ch4_{a}_e', 0.), X.get(f'ch4_{a}_n', 0.)
        if e+w > .5: out.append(f'{n} {e+w:.0f} ({e:.0f} in existing vehicles'+(f', {w:.0f} in about {round(w/truck, -1):.0f} new CNG trucks)' if w > .5 else ')'))
    for f in ('H2', 'MeOH', 'GSL', 'DSL', 'KER'):
        for a, n in (('imp', 'imported'), ('dom', 'domestic')):
            x = X.get(f'{f.lower()}_{a}', 0.)
            if x > .5: out.append(f"{n} {'hydrogen in trucks' if f == 'H2' else ROUTE[f]} {x:.0f}")
    return ' + '.join(out)


def tables(o, e):
    A, mc, R, RN, st = o['accounting'], o['mc'], o['R']['cost'], o['RN']['base']['cost'], o['stress']; LC, NI = o['LC']['cost'], o['LC-NI']['cost']; T = {}
    D = A['D']; low = .007*M.BASE['jet']; mr, ma = M.BASE['m_road'], M.BASE['m_avi']; pp = lambda x: num(ma*x/(D+(ma-1)*x)*100, 2)
    T['Table 1'] = ('Regulatory accounting of the 1 percentage point RFNBO target in 2030', [('Item', 'Physical [TJ]', 'Multiplier', 'Accounted [TJ]', 'Contribution [pp]'),
        ('RFNBO in road transport (any route)', num(A['X_road']), f'{mr:g}', num(mr*A['X_road']), '1.00'), ('E-kerosene in aviation', num(A['X_avi']), f'{ma:g}', num(ma*A['X_avi']), '1.00'),
        ('ReFuelEU synthetic share, minimum 0.7% / average 1.2%', f"{num(low)} / {num(A['refuel'])}", f'{ma:g}', f"{num(ma*low)} / {num(ma*A['refuel'])}", f"{pp(low)} / {pp(A['refuel'])}"),
        (f"Remaining requirement after the average ReFuelEU synthetic share of 1.2% ({num(A['refuel'])} TJ), road transport / aviation", f"{num(A['X_road_net'])} / {num(A['X_avi_net'])}", f'{mr:g} / {ma:g}', f"{num(mr*A['X_road_net'])} / {num(ma*A['X_avi_net'])}", num(1-float(pp(A['refuel'])), 2)),
        ('Renewable H2 as refinery intermediate (case R)', f"{num(A['X_int'])} / {num(A['need'])}", '2 / 1', f"{num(2*A['X_int'])} / {num(A['need'])}", '1.00')])
    rows = [('Case', 'Route', 'Fuel supplied [TJ]', 'Net cost [EUR/GJ physical]', 'Net cost [EUR/GJ accounted]', 'Total annual cost [million EUR per year]', 'Difference to case R')]
    for h, a in (('Domestic production', 'D'), ('Imports', 'I')):
        rows.append((h,)+('',)*6)
        for f, n in ROUTE.items():
            c = f'{a}-{f}'; s = o['single'][c]; z = '*' if s['full'] > s['cost']+.005 else ''
            rows.append((c, n, f"{s['TJ']:.0f}"+(f" / {A['X_road_net']:.0f}*" if z else ''), num(s['per_phys']), num(s['per_acc']), num(s['cost'])+(f" / {num(s['full'])}*" if z else '')+' '+rng(mc[c]), num(s['full']-R, sign=True)+z))
    T['Table 2'] = ('Costs of the single-route cases', rows)
    pm = o['premium']; zero = lambda m: '<1%' if m['p_zero'] < .005 else f"{m['p_zero']*100:.0f}%"; mr = lambda m: f"{num(m['med'])} {rng(m)}"; pv = lambda k: '<0.1' if 1e-3 < pm[k]['premium'] < .05 else num(pm[k]['premium'])
    T['Table 3'] = ('Least-cost portfolios and refinery-access premium [million EUR per year]', [('Imports and new plants', 'Least-cost portfolio [TJ]', 'Cost without a refinery', 'Cost with the refinery route as an additional option', 'Premium, central value', 'Premium, median [5th–95th percentile]', 'Draws without a premium'),
        *((n, portfolio(o[c]['X']), f"{num(pm[k]['without'])} {rng(mc[b])}", num(pm[k]['with_ref']), pv(k), mr(mc[m]), zero(mc[m])) for n, c, k, b, m in (('All imports (LC, central case)', 'LC', 'LC', 'LC', 'P_LC'), ('No imports (LC-NI)', 'LC-NI', 'NI', 'NI', 'P_NI'), ('All imports, no new plants by 2030', 'LC', 'LC-N', 'LCN', 'P_LCN')))])
    pen = num(st['none-N|LC']['cost'])+' (penalty)'; pk = {'base': ('LC', 'LC-N'), **{k: (k+'-A', k+'-N') for k in ('ST25', 'ST50', 'STE')}}
    T['Table 4'] = ('Compliance cost and refinery-access premium in the stress tests [million EUR per year]', [('Import price', 'Cost, plants available (-A)', 'Premium', 'Cost, plants not available (-N)', 'Premium, refinery purchases hydrogen', 'Reference case R-N'),
        *((n, num(st[f'{k}-A|LC']['cost']), pv(pk[k][0]), num(st[f'{k}-N|LC']['cost']), pv(pk[k][1]), num(o['RN'][k]['cost'])) for k, n in PRICE), ('No supply from abroad', num(NI), pv('NI'), pen, '0.0', '–')])
    V = o['variants']; hv = ('Variant', 'Changed assumption', 'LC', 'LC-NI', 'R', 'Premium with imports', 'Premium without imports')
    allv = [hv, ('–', 'central case', num(LC), num(NI), num(R), pv('LC'), pv('NI')), *((k, n, num(V[k]['LC']['cost']), num(V[k]['NI']['cost']), num(V[k]['R']), pv(k), pv(k+'|NI')) for k, n in VARIANT.items())]
    T['Table 5'] = ('Effect of selected sensitivity variants [million EUR per year]', [r for r in allv if r[0] in ('Variant', '–', 'SV-E1', 'SV-E4', 'SV-C1', 'SV-S1', 'SV-A3', 'SV-G1', 'SV-X2', 'SV-X3', 'SV-D1', 'SV-R1')])
    head = ('Case', 'Central value', 'Median [5th–95th percentile]', 'Draws without a premium'); row = lambda n, k, m: (n, pv(k), mr(mc[m]), zero(mc[m]))
    T['Table S9'] = ('Refinery-access premium in the Monte Carlo simulation [million EUR per year]', [head, row('All imports (LC)', 'LC', 'P_LC'), row('No imports (LC-NI)', 'NI', 'P_NI'), row('All imports, no new plants by 2030 (refinery purchases hydrogen)', 'LC-N', 'P_LCN'), row('All imports, 3 days of hydrogen storage in the refinery', 'LC, 3 days', 'P_3d'), row('All imports, no hydrogen storage in the refinery', 'LC, 0 days', 'P_0d'),
        row('Without grid e-methane (SV-G1)', 'SV-G1', 'P_G1'), row('All imports, no multiplier for the refinery (SV-R1)', 'SV-R1', 'P_R1'), row('No imports, no multiplier for the refinery (SV-R1)', 'SV-R1|NI', 'P_NIR1')])
    T['Table S10'] = ('Effect of the 19 sensitivity variants [million EUR per year]', allv)
    T['Table S11'] = ('Stress tests for variant SV-G1 without grid e-methane [million EUR per year]', [('Import price', 'Cost, plants available (-A)', 'Cost, plants not available (-N)', 'Reference case R-N'), *((n, num(st[f'{k}-A|G1']['cost']), num(st[f'{k}-N|G1']['cost']), num(o['RN'][k]['cost'])) for k, n in PRICE)])
    T['Table S12'] = ('Effect of the RFNBO compliance cost on fuel prices and its size relative to the Slovenian economy', [('Indicator', 'LC', 'LC-NI', 'STE-N', 'Full penalty'),
        *((n, *(num(e[c][k], d) for c in ('LC', 'LC-NI', 'STE-N', 'Penalty'))) for n, k, d in (('Compliance cost [million EUR per year]', 'cost', 1), ('Cost before VAT [euro cents per litre of diesel equivalent]', 'ct_ex', 1), ('Diesel pump price incl. VAT [euro cents per litre]', 'ct_diesel', 1),
            ('Petrol pump price incl. VAT [euro cents per litre]', 'ct_petrol', 1), ('Change in the average diesel price of 2025 [%]', 'pct_diesel', 1), ('Share of GDP in 2025 [%]', 'gdp25', 3), ('Cost per inhabitant [EUR per year]', 'per_inh', 0),
            ('Household with motor-fuel expenditure [EUR per year]', 'hh', 0), ('Heavy-duty truck, 125,000 km per year [EUR per year, before VAT]', 'truck', 0), ('Share of planned energy excise revenue in 2025 [%]', 'share_excise', 1)))])
    S, B = o['acc_sens'], M.BASE; pair = lambda k, d: ' / '.join(num(S[x][k], d) for x in ('res40', 'res55')); one = lambda n, k: (n, '', '', num(S[k]['adj'], 0), num(S[k]['X']))
    T['Table S7'] = ('Multiplier adjustment of the denominator and sensitivity of the physical road requirement', [('Component', 'Energy [TJ]', 'Multiplier', 'Adjustment [TJ]', 'Road requirement X [TJ]'),
        ('Physical transport energy (road, rail, international aviation)', num(A['phys'], 0), '1', '–', num(S['physical']['X'])+' (physical only)'), ('Advanced biofuels (Annex IX Parts A and B)', num(B['adv_bio'], 0), '2', num(B['adv_bio'], 0), ''),
        ('Renewable electricity, road', num(B['res_road'], 0), '4', num(3*B['res_road'], 0), ''), ('Renewable electricity, rail', num(B['res_rail'], 0), '1.5', num(.5*B['res_rail'], 0), ''), one('Total, central case', 'central'),
        one('Half of advanced biofuels counted twice', 'half_adv'), one('No advanced biofuels counted twice', 'no_adv'), ('Renewable share of electricity 40% / 55%', '', '', pair('adj', 0), pair('X', 1)), one('Rail electricity +50%', 'rail50'), one('Transport electricity +25%', 'el25')])
    return T


def write(T, old, path):
    """Writes the tables as text and returns the names of the tables with changed cells."""
    wb = Workbook(); wb.remove(wb.active); wrap = Alignment(wrap_text=True, vertical='top'); yellow = PatternFill('solid', fgColor='FFF2A8'); changed = []
    for name, (title, rows) in T.items():
        ws = wb.create_sheet(name); ws['A1'] = f'{name}: {title}'; ws['A1'].font = Font(name='Arial', size=11, bold=True); hit = False; before = old[name][1] if old and name in old else rows
        for i, row in enumerate(rows):
            for j, v in enumerate(row):
                c = ws.cell(i+3, j+1); c.value = v; c.data_type = 's'; c.number_format = '@'; c.font = Font(name='Arial', size=10, bold=i == 0); c.alignment = wrap
                if i < len(before) and j < len(before[i]) and v != before[i][j]: c.fill = yellow; hit = True
        for j in range(len(rows[0])): ws.column_dimensions[get_column_letter(j+1)].width = 46 if j == 0 and len(rows[1][0]) > 12 or name == 'Table 3' and j == 1 else 20
        if hit: changed.append(name); ws.sheet_properties.tabColor = 'FFC000'
    wb.save(path); return changed


def main(path=EXPORT_DIR/'Article_tables.xlsx'):
    load = lambda f: json.load(open(f)); old = None
    if (PREVIOUS/'results.json').exists() and (PREVIOUS/'economics.json').exists():
        try: old = tables(load(PREVIOUS/'results.json'), load(PREVIOUS/'economics.json'))
        except KeyError: print('The previous results come from an older model version, so changed cells are not marked.')
    ch = write(tables(load(EXPORT_DIR/'results.json'), load(EXPORT_DIR/'economics.json')), old, path)
    print('written:', path, '- changed tables:', ', '.join(ch) if ch else 'none')


if __name__ == '__main__': main(*sys.argv[1:2])
