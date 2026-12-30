"""Exports the model results to an Excel workbook with the layout of 1_Excel_results.

Reads results.json, components.json and economics.json; the sheets Inputs and Regression come from rfnbo_model.py and
regression_test.py. Run after run_cases.py and economics.py:  python export_excel.py [output.xlsx]
"""
import datetime, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
EXPORT_DIR = pathlib.Path(__file__).resolve().parent/'export'; EXPORT_DIR.mkdir(exist_ok=True)      # folder for all outputs
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import rfnbo_model as M

OUTPUT = EXPORT_DIR/'RFNBO_results.xlsx'
TITLE, NOTE, SECTION = Font(name='Arial', size=13, bold=True), Font(name='Arial', size=10, italic=True, color='555555'), Font(name='Arial', size=11, bold=True)
BODY, HEAD = Font(name='Arial', size=10), Font(name='Arial', size=10, bold=True, color='FFFFFF')
FILL, WRAP = PatternFill('solid', fgColor='1F3864'), Alignment(vertical='center', wrap_text=True)


class Sheet:
    """Writes title, sections, header rows and data rows from top to bottom."""
    def __init__(self, wb, name, title, note, widths, freeze='B5'):
        self.ws = wb.create_sheet(name); self.ws.sheet_view.showGridLines = False; self.ws.freeze_panes = freeze
        for i, w in enumerate(widths, 1): self.ws.column_dimensions[get_column_letter(i)].width = w
        self.ws['A1'], self.ws['A2'] = title, note
        self.ws['A1'].font, self.ws['A2'].font = TITLE, NOTE
        self.row = 4

    def section(self, text, gap=True):
        if gap: self.row += 1
        c = self.ws.cell(self.row, 1, text); c.font = SECTION; self.row += 1

    def header(self, *names):
        for i, n in enumerate(names, 1):
            if n is None: continue
            c = self.ws.cell(self.row, i, n); c.font, c.fill, c.alignment = HEAD, FILL, WRAP
        self.row += 1

    def add(self, *values):
        for i, v in enumerate(values, 1):
            if v is None: continue
            if isinstance(v, float) and abs(v) < 1e-9: v = 0.       # rounding residuals
            c = self.ws.cell(self.row, i, v); c.font = BODY
            if isinstance(v, (int, float)): c.number_format = '#,##0' if abs(v) >= 1000 else '#,##0.00'
        self.row += 1


def portfolio(s):
    parts = [f'{k} {v:.0f}' for k, v in s['X'].items()]
    if s['extra'].get('short', 0.) > 1e-6: parts.append(f"shortfall (accounted) {s['extra']['short']:.0f}")
    return ', '.join(parts)


def check_consistency(o, e):
    """Stops if the result files do not belong to the present model or to each other."""
    now = M.solve(M.params())['cost']
    if abs(now-o['LC']['cost']) > 1e-6: sys.exit(f"results.json is outdated (LC {o['LC']['cost']:.4f}, model {now:.4f}): run run_cases.py and economics.py first.")
    if abs(e['LC']['cost']-o['LC']['cost']) > 1e-6: sys.exit('economics.json is outdated: run economics.py first.')


def build(o, cp, e):
    from regression_test import ROWS
    wb = Workbook(); wb.remove(wb.active)
    A, R, mc, st = o['accounting'], o['R']['cost'], o['mc'], o['stress']

    s = Sheet(wb, 'README', f'RFNBO results, exported from the Python model ({datetime.date.today():%d %B %Y})',
              'Values calculated with rfnbo_model.py; costs in million EUR(2025) per year unless stated otherwise', (26, 90))
    s.header('Sheet', 'Content')
    for r in (('Inputs', f'{len(M.MC)} Monte Carlo parameters: minimum, mode, maximum'), ('Accounting', 'Stage 1: denominator, requirement and its sensitivities'),
              ('Single routes', f"{len(o['single'])} single-route cases (Table 2) with Monte Carlo percentiles"), ('Components', 'Cost components per GJ of accounted RFNBO (Figure 3)'),
              ('Least cost and variants', f"LC, LC-NI, R, R-N, {len(o['variants'])} variants and further runs (Tables 3, 5 and S10)"), ('Premium', 'Refinery-access premium: least cost without minus least cost with the refinery route as an additional option'), ('Stress tests', 'Table 4, reference case R-N, volume limits, mark-up curve'),
              ('Monte Carlo', 'Statistics of 3,000 draws, seed 20261119, and portfolio shares'), ('Sensitivity', f"One-at-a-time variation of all {len(o['tornado'])} parameters"),
              ('Economic effect', 'Effect on fuel prices and comparison with GDP (Section 3.7)'), ('Suggestions', 'Additional runs behind the methodological suggestions'),
              ('Regression', 'Reproduction of draft 4 values with grey hydrogen at 3.76 EUR/kg')): s.add(*r)

    s = Sheet(wb, 'Inputs', 'Monte Carlo parameters (PERT)', 'Names as in rfnbo_model.py; units as in Table S6. Central values of export-site technology costs are set per technology (EXPORT, EXPORT_GAS).', (20, 14, 14, 14))
    s.header('Parameter', 'Minimum', 'Mode', 'Maximum')
    for k, v in M.MC.items(): s.add(k, *v)

    s = Sheet(wb, 'Accounting', 'Regulatory accounting 2030', 'NECP scenario with additional measures; TJ', (46, 16, 16, 18), 'B6')
    s.section('Central case', gap=False); s.header('Item', 'Value')
    for n, k in (('Physical transport energy', 'phys'), ('Multiplier adjustment', 'adj'), ('Denominator D', 'D'), ('Requirement, road', 'X_road'), ('Requirement, e-kerosene', 'X_avi'), ('ReFuelEU synthetic share', 'refuel'),
                 ('Remaining requirement, road', 'X_road_net'), ('Remaining requirement, e-kerosene', 'X_avi_net'), ('Room for e-kerosene (50% limit minus 6% SAF)', 'ker_room')): s.add(n, A[k])
    s.section('Sensitivity of the road requirement'); s.header('Variant', 'Adjustment', 'D', 'Road requirement')
    for k, v in o['acc_sens'].items(): s.add(k, v['adj'], v['D'], v['X'])

    s = Sheet(wb, 'Single routes', 'Single-route cases', 'Full target and percentiles for e-methanol: cost of the whole requirement without the blending limit', (14,)+(13,)*16)
    s.header('Case', 'Fuel [TJ]', 'EUR/GJ physical', 'EUR/GJ accounted', 'Annual cost', 'Annual cost, full target', 'Difference to R', 'P5', 'Median', 'P95', 'Share of draws below R', 'Vehicle premium [EUR/GJ]',
             'EUR/GJ physical, DAC only', 'Hydrogen [t/yr]', 'Electrolyser [MW]', 'Electricity [GWh/yr]', 'CO2 [kt/yr]')
    for c, d in o['single'].items():
        t = d['tech']; s.add(c, d['TJ'], d['per_phys'], d['per_acc'], d['cost'], d['full'], d['diff'], mc[c]['p5'], mc[c]['med'], mc[c]['p95'], mc[c+'-R']['p_neg'], d['veh'], o['single_dac'][c]['per_phys'],
                             t['h2_t'], t['MW'], t['el_GWh'], t['co2_kt'])
    s.section('By electricity configuration [EUR/GJ physical]'); s.header('Case', *o['single_cfg'])
    for c in o['single']: s.add(c, *(v[c] for v in o['single_cfg'].values()))

    s = Sheet(wb, 'Components', 'Cost components', 'EUR per GJ of accounted RFNBO; the sum equals the net fuel-supply cost', (12,)+(16,)*9)
    s.header('Case', *M.COMPONENTS, 'Net cost')
    for c, d in cp.items(): s.add(c, *(d[k] for k in M.COMPONENTS), sum(d.values()))

    s = Sheet(wb, 'Least cost and variants', 'Least-cost cases, reference case R and sensitivity variants', 'Differences to case R; the refinery-access premium is in the sheet Premium', (44, 12, 14, 12, 12, 12, 12, 52, 46))
    s.header('Case or variant', 'LC', 'Change to LC', 'LC-NI', 'R', 'LC − R', 'LC-NI − R', 'Portfolio LC [TJ]', 'Portfolio LC-NI [TJ]')
    for n, d in {'Central case': dict(LC=o['LC'], NI=o['LC-NI'], R=R), **o['variants']}.items():
        lc, ni = d['LC']['cost'], d['NI']['cost']; s.add(n, lc, lc-o['LC']['cost'], ni, d['R'], lc-d['R'], ni-d['R'], portfolio(d['LC']), portfolio(d['NI']))
    s.section('Further runs'); s.header('Run', 'Cost', 'Portfolio [TJ]')
    for n, d in o['extra'].items(): s.add(n, *((d['cost'], portfolio(d)) if isinstance(d, dict) else (d,)))
    s.section('Thresholds'); s.header('Quantity', 'Value')
    s.add('Grid e-methane stays least-cost up to [EUR/MWh]', o['grid_breakeven']); s.add('e-diesel price equal to D-CH4 [EUR/MWh]', o['qstar']); s.add('Grey hydrogen price at which LC and R cost the same [EUR/kg]', o['grey_zero']['LC'])

    s.section('Hydrogen storage of the refinery (case R), cases without a refinery unchanged'); s.header('Storage [days]', 'R', 'LC − R', 'SV-G1 − R', 'LC-NI − R')
    for d, v in o['R_storage'].items(): s.add(int(d), v['R'], v['LC'], v['G1'], v['NI'])

    s = Sheet(wb, 'Premium', 'Refinery-access premium', 'Least cost without the refinery route minus least cost with it as an additional option; NI: no imports; -N: no new domestic plants, refinery purchases hydrogen', (44, 18, 20, 14, 24, 60))
    s.header('Case', 'Cost without', 'Cost with refinery', 'Premium', 'Hydrogen in refinery [TJ]', 'Other routes with refinery [TJ]')
    for n, d in o['premium'].items(): s.add(n.replace('|', ', '), d['without'], d['with_ref'], d['premium'], d['ref'], ', '.join(f'{k} {v:.0f}' for k, v in d['X'].items()) or '–')
    s.section('Values at which the premium becomes zero'); s.header('Quantity', 'Value')
    for n, v in o['premium_zero'].items(): s.add(n, v)
    s.section('Monte Carlo'); s.header('Premium', 'P5', 'Median', 'P95', 'Draws without a premium')
    for n in o['mc']:
        if n.startswith('P_'): d = mc[n]; s.add(n, d['p5'], d['med'], d['p95'], d['p_zero'])

    s = Sheet(wb, 'Stress tests', 'Stress tests', 'Penalty of 60 EUR per accounted GJ; -A: domestic plants available, -N: not available; G1: without grid e-methane', (34, 16, 18, 60, 16, 14, 20, 20))
    s.header('Run', 'Cost', 'Difference to R', 'Portfolio [TJ]')
    for n, d in st.items():
        c, x = (d['cost'], portfolio(d)) if isinstance(d, dict) else (d, 'refinery supplied with trucked hydrogen'); s.add(n, c, c-R, x)
    s.section('Import volume limited to a share of the road requirement'); s.header('Share', 'Cost', None, 'Portfolio [TJ]')
    for f, d in o['volume'].items(): s.add(float(f), d['cost'], None, portfolio(d))
    s.section('Refinery reference case R-N (trucked hydrogen, own electrolyser not built by 2030)')
    s.header('Import price level', 'Cost of R-N', 'Trucked H2 [EUR/kg]', 'LC without plants', 'LC − R-N', 'SV-G1 − R-N', 'H2 price at which LC-N and R-N cost the same [EUR/kg]', 'LC − R-N if the H2 price stays constant')
    for k in ('base', *M.STRESS):
        r = o['RN'][k]; lc, g1 = st[k+'-N|LC']['cost'], st[k+'-N|G1']['cost']; s.add(k, r['cost'], r['h2_price'], lc, lc-r['cost'], g1-r['cost'], r['h2_break'], r['prem_h2_const'])
    s.section('Uniform import mark-up'); s.header('Mark-up', 'Plants available', 'Plants not available', 'Refinery with trucked H2')
    for d in o['markup_curve']: s.add(d['m'], d['A'], d['N'], d['Rimp'])

    s = Sheet(wb, 'Monte Carlo', 'Monte Carlo results', '3,000 draws; RN: case R-N; -R and -RN: difference to case R or R-N; pa_: EUR per accounted GJ; pav_: same including vehicles; LCv, NIv, LCNv, PV_: least cost and premium with the vehicle cost in the objective; R1: refinery multiplier 1; q: e-diesel price equal to D-CH4 [EUR/MWh]', (30, 12, 12, 12, 12, 14))
    s.header('Quantity', 'P5', 'Median', 'Mean', 'P95', 'Share below zero')
    for k, d in mc.items():
        if not k.endswith('+'): s.add(k, d['p5'], d['med'], d['mean'], d['p95'], d.get('p_neg'))
    s.section('Share of draws in which a route enters the portfolio'); s.header('Portfolio and route', 'Share')
    for k, v in o['mc_prob'].items(): s.add(k, v)

    s = Sheet(wb, 'Sensitivity', 'One-at-a-time sensitivity', 'Each parameter at the ends of its PERT range', (18,)+(12,)*8)
    s.header('Parameter', 'Low', 'High', 'LC at low', 'LC at high', 'LC-NI at low', 'LC-NI at high', 'R at low', 'R at high')
    for k, (lo, hi) in o['tornado'].items(): s.add(k, M.MC[k][0], M.MC[k][2], *(x[j] for j in range(3) for x in (lo, hi)))

    s = Sheet(wb, 'Economic effect', 'Effect on fuel prices and size relative to the Slovenian economy', 'Full pass-through, 22% VAT, cost spread over 66.6 PJ of road and rail fuels in 2030', (60,)+(16,)*6)
    cases = ('LC', 'SV-G1', 'LC-NI', 'STE-N', 'STE-N, no grid e-methane', 'Penalty'); s.header('Indicator', *cases)
    for n, k in (('Compliance cost [million EUR per year]', 'cost'), ('Before VAT [euro cents per litre diesel equivalent]', 'ct_ex'), ('Diesel pump price incl. VAT [euro cents per litre]', 'ct_diesel'), ('Petrol pump price incl. VAT [euro cents per litre]', 'ct_petrol'),
                 ('Change in average diesel price 2025 [%]', 'pct_diesel'), ('Change in average petrol price 2025 [%]', 'pct_petrol'), ('Share of GDP 2025 [%]', 'gdp25'), ('Share of GDP 2026, forecast [%]', 'gdp26'), ('Per inhabitant [EUR per year]', 'per_inh'),
                 ('Household with motor-fuel expenditure [EUR per year]', 'hh'), ('Heavy-duty truck, 125,000 km per year [EUR per year, before VAT]', 'truck'), ('Share of planned energy excise revenue 2025 [%]', 'share_excise'),
                 ('Share of the road fuel bill at the 2025 diesel price [%]', 'share_bill'), ('Share of private consumption 2025 [%]', 'share_cons')): s.add(n, *(e[c][k] for c in cases))
    s.section('Input data'); s.header('Quantity', 'Value')
    for k, v in e['input'].items(): s.add(k, v)
    s.section('Delivered cost before tax [EUR per litre of diesel equivalent]'); s.header('Fuel', 'Value'); s.add('fossil reference', e['fossil'])
    for k, v in e['pure'].items(): s.add(k, v)

    s = Sheet(wb, 'Suggestions', 'Additional runs behind the methodological suggestions', 'Not part of the 16 cases', (50, 24, 26, 14, 44), 'B6'); h = o['probes']['hedge']
    s.section('Building the domestic hedge first', gap=False); s.header('Quantity', 'Value')
    s.add('Investment [million EUR]', h['capex']); s.add('Annual fixed cost if idle [million EUR per year]', h['fixed']); s.add('Break-even probability of STE-N conditions', h['p_break'])
    s.section('CO2'); s.header('Quantity', 'Value'); s.add('Levelised coal CO2 with supply until 2035 [EUR/t]', o['probes']['coal_2035'])
    z = o['stranded_zero']; s.add('Cement CO2 without stranded capture cost [EUR/t]', z['src']['cement'][0]); s.add('Coal CO2 without stranded capture cost [EUR/t]', z['src']['coal'][0])
    s.add('LC without stranded capture cost', z['LC']); s.add('LC-NI without stranded capture cost', z['NI'])
    s.section('Methanol room in petrol [vol%], limited to 3 vol%'); s.header('Ethanol [vol%] and oxygen limit', 'Methanol')
    for n, v in o['methanol_room'].items(): s.add(n, v)

    s = Sheet(wb, 'Regression', 'Regression test against draft 4', 'Grey hydrogen at 3.76 EUR/kg; million EUR per year', (36, 12, 12, 12))
    s.header('Case', 'Draft 4', 'Model v9.4', 'Difference')
    for n, t, v in ROWS: s.add(n, t, float(v), float(v-t))
    return wb


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else OUTPUT
    o, cp, e = (json.load(open(EXPORT_DIR/f)) for f in ('results.json', 'components.json', 'economics.json'))
    check_consistency(o, e); wb = build(o, cp, e)
    try: wb.save(out)
    except PermissionError: sys.exit(f'{out} cannot be written; close it in Excel and run again.')
    print('written:', out, '-', len(wb.sheetnames), 'sheets')
