"""Effect of the RFNBO compliance cost on fuel prices and its size relative to the Slovenian economy.

Reads results.json (compliance costs) and writes economics.json, both in the folder export. All model costs are in EUR2025.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
EXPORT_DIR = pathlib.Path(__file__).resolve().parent/'export'; EXPORT_DIR.mkdir(exist_ok=True)      # folder for all outputs
import rfnbo_model as M

INPUT = dict(
    gdp2025=71171.,        # million EUR, current prices; SURS, revised annual estimate, 31 Aug 2026
    gdp2026=76333.,        # million EUR, IMAD Autumn Forecast 2026
    gdp_pc=33380.,         # EUR per inhabitant, 2025, SURS
    hh_cons=36226.6,       # million EUR, private consumption 2025, IMAD Autumn Forecast 2026
    petrol=1.470, diesel=1.507,     # EUR/l incl. taxes, average 2025, Ministry (energy portal)
    excise_petrol=.41759, excise_diesel=.33,   # EUR/l, mid-December 2026 (excl. VAT)
    excise_rev=1105.6,     # million EUR, excise on energy products and electricity, budget plan 2025
    hh_fuel=2481/1.043,    # EUR per year and household with motor-fuel expenditure, 2025; draft Social Climate Plan
    vat=.22, ets2=45.)
MJ_D, MJ_P = 35.9, 32.2     # MJ per litre of diesel and petrol
KG_D = 2.66                # kg CO2 per litre of diesel (74.1 g/MJ)
truck_l = 125000*23.2/100  # litres per year of the heavy truck of the model


def run():
    o = json.load(open(EXPORT_DIR/'results.json')); a = o['accounting']; i = INPUT; fuel = 66600.  # TJ road and rail fuels 2030 (Section 3.7)
    ST = o['stress']; mc = o['mc']; inhab = i['gdp2025']*1e6/i['gdp_pc']; lit = fuel/MJ_D*1e6
    cases = {'LC': o['LC']['cost'], 'SV-G1': o['variants']['SV-G1']['LC']['cost'], 'LC-NI': o['LC-NI']['cost'], 'STE-N': ST['STE-N|LC']['cost'], 'STE-N, no grid e-methane': ST['STE-N|G1']['cost'], 'Penalty': ST['none-N|LC']['cost']}
    out = {'input': i, 'inhabitants': inhab, 'litres_deq': lit, 'fuel_bill': lit*i['diesel']/1e6}
    for k, c in cases.items():
        ex = c*1e6/lit*100; d = ex*(1+i['vat']); pe = ex*MJ_P/MJ_D*(1+i['vat'])
        out[k] = dict(cost=c, ct_ex=ex, ct_diesel=d, ct_petrol=pe, pct_diesel=d/i['diesel'], pct_petrol=pe/i['petrol'], gdp25=c/i['gdp2025']*100, gdp26=c/i['gdp2026']*100, per_inh=c*1e6/inhab,
                      hh=i['hh_fuel']*d/100/i['diesel'], truck=truck_l*ex/100, share_excise=c/i['excise_rev']*100, tank50=d*.5, share_bill=c/out['fuel_bill']*100, share_cons=c/i['hh_cons']*100)
    out['range_ct'] = {k: [mc[k][q]*1e6/lit*100 for q in ('p5', 'p95')] for k in ('LC', 'NI')}
    out['ets2_ct'] = i['ets2']*KG_D/1000*100; out['one_cent'] = lit/100/1e6
    # credit price = cost of the marginal accounted GJ
    p = M.params(); A = M.accounting(p); RI = M.routes(p)
    for k, kw in (('LC', {}), ('LC-NI', dict(imports=()))):
        q = M.params(**kw); c0 = M.solve(q, need=A['net'], RI=RI)['cost']; c1 = M.solve(q, need=A['net']+5, RI=RI)['cost']; mu = (c1-c0)/5*1000
        out['marg_'+k] = dict(eur_gj=mu, total=mu*A['net']/1000, ct=mu*A['net']*1000/lit*100)
    # delivered cost of the pure fuels per litre of diesel equivalent, before tax
    R = RI[0]; out['pure'] = {n: R[n]['gross']*MJ_D/1000 for n in R}; out['fossil'] = p['fossil']*MJ_D/1000
    # payments abroad and domestic investment
    X = o['LC']['X'] if 'X' in o['LC'] else M.solve(p, RI=RI)['X']
    return out, X


if __name__ == '__main__':
    out, _ = run(); json.dump(out, open(EXPORT_DIR/'economics.json', 'w'), indent=1); print(json.dumps(out, indent=1))
