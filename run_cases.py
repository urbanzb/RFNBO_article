"""Runs all simulation cases of Section 2.5 and writes results.json, components.json and the Monte Carlo draws (npz) to the folder export."""
import json, sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
EXPORT_DIR = pathlib.Path(__file__).resolve().parent/'export'; EXPORT_DIR.mkdir(exist_ok=True)      # folder for all outputs
import numpy as np
import rfnbo_model as M
from rfnbo_model import params, routes, solve, refinery, single, accounting, VARIANTS, STRESS

CASES = list(M.CASE_ROUTES); NI = dict(imports=()); G1 = VARIANTS['SV-G1']; PEN = dict(penalty=60.)
N, SEED = 3000, 20261119
out = {}
pk = lambda s: dict(cost=s['cost'], enduser=s['enduser'], X=s['X'], co2={f'{a}|{b}': v for (a, b), v in s['co2'].items()}, extra=s['extra'], acc=s['acc'])
P0 = params(); A = accounting(P0); RI = routes(P0); R0 = refinery(P0)
out['accounting'] = A
out['routes'] = {k: {kk: float(vv) for kk, vv in v.items()} for k, v in RI[0].items()}
out['info'] = {k: v for k, v in RI[1].items() if not isinstance(v, (dict, tuple))}; out['src'] = RI[1]['src']; out['h2parts'] = RI[1]['h2parts']
out['R'] = R0

# ---- accounting sensitivities (Table A.2)
def acc(**k): a = accounting(params(**k)); return dict(D=a['D'], adj=a['adj'], X=a['X_road'])
out['acc_sens'] = dict(central=acc(), physical=acc(adj_fixed=0.), half_adv=acc(adv_bio=4313/2), no_adv=acc(adv_bio=0.), res40=acc(res_road=2288*.4, res_rail=852*.4),
    res55=acc(res_road=2288*.55, res_rail=852*.55), rail50=acc(res_rail=852*1.5*.493, res_road=(2288-426)*.493), el25=acc(res_road=(3140*1.25-852)*.493), wem=acc(**VARIANTS['SV-D1']))

# ---- 12 single-route cases, incl. requirements
kwh = M.LHV_H2/3.6/P0['eta_el']
def tech(s, p, RI):
    R, info = RI; S = info['s']; h2 = 0; dac_el = 0; co2 = 0; comp = 0
    for n, x in s['X'].items():
        if '_dom' not in n: continue
        h2 += x*(R[n].get('h2', 1.))/M.LHV_H2*1000            # t
        co2 += x*R[n]['co2']
        if n == 'h2_dom': comp += x/M.LHV_H2*p['comp_kwh']    # GWh
    used = sum(s['co2'].values()); dac = co2-used
    return dict(h2_t=h2, co2_kt=co2, dac_kt=dac, el_GWh=h2*kwh/1000+comp, MW=h2*1000*kwh/S['flh']/1000, comp=comp)
out['single'] = {}
for c in CASES:
    s = single(P0, c, RI); d = pk(s); d.update({k: s[k] for k in ('TJ', 'per_phys', 'per_acc', 'veh', 'share')}, tech=tech(s, P0, RI))
    d['full'] = s['full']; d['diff'] = d['full']-R0['cost']; out['single'][c] = d
q = params(co2_sources=()); qi = routes(q)
out['single_dac'] = {c: {k: single(q, c, qi)[k] for k in ('cost', 'per_phys', 'per_acc')} for c in CASES}
out['single_cfg'] = {}
for cfg in M.CONFIG:
    q = params(cfg=cfg); qi = routes(q); out['single_cfg'][cfg] = {c: single(q, c, qi)['per_phys'] for c in CASES}

# ---- least-cost cases and variants
out['LC'] = pk(solve(P0)); s = solve(params(**NI)); out['LC-NI'] = pk(s); out['LC-NI']['tech'] = tech(s, P0, RI)
out['variants'] = {}
for v, k in VARIANTS.items():
    p = params(**k); d = dict(LC=pk(solve(p)), R=refinery(p)['cost'])
    if v not in ('SV-G1', 'SV-X1', 'SV-X2', 'SV-X3', 'SV-X4'): d['NI'] = pk(solve(params(**{**k, **NI})))
    else: d['NI'] = out['LC-NI']
    out['variants'][v] = d
out['extra'] = {}
def ex(nm, **k): s = solve(params(**k)); out['extra'][nm] = pk(s); return s
ex('G1_noavi', aviation=False, **G1); ex('NI_noCNG', new_gas_cap=0., **NI); ex('LC_noCNG', new_gas_cap=0.); ex('G1_DAC', exp_co2='dac', **G1)
ex('G1_noETS', ets1=0., **G1); ex('LC_noavi', aviation=False); ex('NI_exist50', exist_gas=102.5, new_gas_cap=0., **NI)
for r in (.04, .10):
    ex(f'NI_r{r}', r=r, **NI); ex(f'LC_r{r}', r=r); out['extra'][f'R_r{r}'] = refinery(params(r=r))['cost']
for g in (3., 6.): out['extra'][f'R_grey{g}'] = refinery(params(grey_h2=g))['cost']
# objective including the vehicle price premium (Section 3.3)
for v in ('SV-C1', 'SV-S1'): out['extra'][f'{v}_NI_with_vehicles'] = pk(solve(params(**VARIANTS[v], **NI), vehicles=True))
# hydrogen storage of the refinery [days] (Section 3.4); the cases without a refinery stay unchanged
out['R_storage'] = {}
for d in (7., 3., 0.):
    c = refinery(params(cfg_over=dict(days=d)))['cost']; out['R_storage'][int(d)] = dict(R=c, LC=out['LC']['cost']-c, G1=out['variants']['SV-G1']['LC']['cost']-c, NI=out['LC-NI']['cost']-c)
# no stranded capture cost (Table A.1) and methanol room in petrol (Section 2.6)
z = params(stranded=0.); out['stranded_zero'] = dict(src=routes(z)[1]['src'], LC=solve(z)['cost'], NI=solve(params(stranded=0., **NI))['cost'])
out['methanol_room'] = {f'E{e:g}, {ox} wt% oxygen': M.methanol_room(e, ox) for e, ox in ((5., 2.7), (5.8, 3.7), (10., 3.7))}
out['grey_zero'] = dict(LC=None, NI=None)
for nm, tgt in (('LC', out['LC']['cost']), ('NI', out['LC-NI']['cost'])):       # grey H2 price at which the premium is zero
    out['grey_zero'][nm] = (R0['cost']-tgt)*1000/R0['X']*M.LHV_H2/1000 + P0['grey_h2']

# ---- stress tests
out['stress'] = {}
for nm, k in {'base': {}, **STRESS}.items():
    for sfx, dom in (('A', True), ('N', False)):
        for reg, g in (('LC', {}), ('G1', G1)):
            out['stress'][f'{nm}-{sfx}|{reg}'] = pk(solve(params(domestic=dom, **k, **PEN, **g)))
    out['stress'][f'{nm}|Rimp'] = refinery(params(**k), imported=True)['cost']
out['stress']['none-N|LC'] = pk(solve(params(domestic=False, **PEN, **NI)))
out['stress']['STE-N-H2cost|LC'] = pk(solve(params(domestic=False, markup_h2=0., **STRESS['STE'], **PEN)))
out['stress']['STE-N-H2cost|Rimp'] = refinery(params(markup_h2=0., **STRESS['STE']), imported=True)['cost']
# second reference case R-N: refinery without its own electrolyser, supplied with trucked hydrogen
def rn_break(k):          # trucked hydrogen price [EUR/kg] at which R-N costs the same as the case without a refinery and without plants
    c = solve(params(domestic=False, **k, **PEN))['cost']; return ((c-P0['ref_integr'])*1000/R0['X']+P0['grey_h2']*1000/M.LHV_H2)*M.LHV_H2/1000
out['RN'] = {nm: dict(cost=refinery(params(**k), imported=True)['cost'], h2_price=P0['h2_imp']*(1+k.get('markup', 0.)), h2_break=rn_break(k)) for nm, k in {'base': {}, **STRESS}.items()}
for nm, k in {'base': {}, **STRESS}.items():      # premium if trucked hydrogen stays at 8 EUR/kg
    out['RN'][nm]['prem_h2_const'] = solve(params(domestic=False, markup_h2=0., **k, **PEN))['cost']-out['RN']['base']['cost']
out['RN']['mult1'] = refinery(params(m_int=1.), imported=True)['cost']
out['volume'] = {f: pk(solve(params(import_cap=f*A['X_road']))) for f in (.25, .5, .75)}
def threshold(g):
    lo, hi = 0., 3.
    for _ in range(40):
        m = (lo+hi)/2; s = solve(params(markup=m, **g)); lo, hi = (lo, m) if any('_dom' in n for n in s['X']) else (m, hi)
    return hi
out['threshold'] = {}
for nm, g in (('LC', {}), ('G1', G1)):
    m = threshold(g); out['threshold'][nm] = dict(markup=m, cost=solve(params(markup=m-1e-6, **g))['cost'])
out['markup_curve'] = [dict(m=m, A=solve(params(markup=m, **PEN))['cost'], N=solve(params(markup=m, domestic=False, **PEN))['cost'], Rimp=refinery(params(markup=m), True)['cost'])
                       for m in np.round(np.arange(0, 1.51, .05), 2)]

# ---- marginal cost per accounted GJ = penalty level needed
def marg(**k):
    p = params(**k); d = 1.; a = accounting(p)['net']; r = routes(p); return (solve(p, need=a, RI=r)['cost']-solve(p, need=a-d, RI=r)['cost'])*1000/d
out['marginal'] = {'LC': marg(), 'NI': marg(**NI), 'G1': marg(**G1)}
for nm, k in STRESS.items(): out['marginal'][nm+'-A'] = marg(**k); out['marginal'][nm+'-N'] = marg(domestic=False, **k)

# ---- price thresholds
def exp_price_sweep(route, grid, g):
    rows = []
    for q in grid:
        p = params(**g); R, info = routes(p); f = (q+p['add_liq'])/3.6
        R[route]['net'] = f-R[route]['value']; rows.append(dict(q=float(q), **{k: v for k, v in solve(p, RI=(R, info))['X'].items()}))
    return rows
out['ker_sweep'] = exp_price_sweep('ker_imp', np.arange(150, 350.1, .5), G1)
out['dsl_sweep'] = exp_price_sweep('dsl_imp', np.arange(100, 351, 2.5), {})
out['dsl_sweep_G1'] = exp_price_sweep('dsl_imp', np.arange(100, 351, 2.5), G1)
def be_grid():   # e-methane production price at which another import replaces it
    lo, hi = 100., 400.
    for _ in range(40):
        m = (lo+hi)/2; p = params(); R, info = routes(p); d = m/3.6-info['exp_ch4']/3.6
        for k in ('ch4_imp_e', 'ch4_imp_n'): R[k]['net'] += d
        s = solve(p, RI=(R, info)); lo, hi = (m, hi) if any(n.startswith('ch4_imp') for n in s['X']) else (lo, m)
    return lo
out['grid_breakeven'] = be_grid()
def qstar(p, RI): return (single(p, 'D-CH4', RI)['per_phys']+RI[0]['dsl_imp']['value'])*3.6-p['add_liq']
out['qstar'] = qstar(P0, RI)

# ---- pooling
out['pool'] = {}
for v in (0, 25, 50, 100, 150, 200, 250, 265):
    v2 = min(v, A['X_avi_net']); out['pool'][v] = dict(LC=solve(params(pool=float(v2)))['cost'], G1=solve(params(pool=float(v2), **G1))['cost'])

# ---- abatement cost and GHG savings
comp = 94.; ab = {}
for c in CASES:
    s = out['single'][c]; e = 0
    for n, x in s['X'].items():
        disp = RI[1]['disp_h'] if n.startswith('h2') else (RI[1]['disp_g'] if n.endswith('_n') else 1.); e += x*(disp*comp-0.3*comp)
    ab[c] = dict(fuel=s['cost']*1e6/e, enduser=s['enduser']*1e6/e)
out['abatement'] = ab
out['slip'] = {sl: 1-(2.98+596.*sl)/comp for sl in (0., .01, .02, .03, .04, .05)}

# ---- literature reconciliation of import costs
def lit(**k): i = routes(params(**k))[1]; return {a: i['exp_'+a] for a in ('dsl', 'ker', 'gsl', 'meoh', 'ch4')}
out['imports'] = dict(central=lit(), dac=lit(exp_co2='dac'), typical=lit(exp=dict(r=.06, days=1.), expg=dict(r=.06), exp_co2='dac', dac=70., cut_dsl=1., cut_ker=1.),
                      slate=lit(cut_dsl=1., cut_ker=1.))

# ---- Monte Carlo
t0 = time.time(); D = M.sample(N, SEED); keys = ['LC', 'NI', 'G1', 'R', 'R1', 'RN', 'LC_eu', 'NI_eu', 'q', 'RN1', 'ker_acc', 'gsl_acc'] + CASES + ['pa_'+c for c in CASES]
mc = {k: np.full(N, np.nan) for k in keys}; ent = {r: {n: np.zeros(N) for n in M.ROUTES} for r in ('LC', 'NI', 'G1')}; bio = np.zeros(N)
for i in range(N):
    d = {k: float(v[i]) for k, v in D.items()}; p = M.from_draw(d); ri = routes(p)
    for nm, g in (('LC', {}), ('NI', NI), ('G1', G1)):
        s = solve(dict(p, **g), RI=ri); mc[nm][i] = s['cost']
        if nm != 'G1': mc[nm+'_eu'][i] = s['enduser']
        for n, x in s['X'].items(): ent[nm][n][i] = x
        if nm == 'NI': bio[i] = sum(s['co2'].values())
    mc['R'][i] = refinery(p, RI=ri)['cost']; mc['R1'][i] = refinery(dict(p, m_int=1.), RI=ri)['cost']; mc['RN'][i] = refinery(p, imported=True, RI=ri)['cost']; mc['RN1'][i] = refinery(dict(p, m_int=1.), imported=True, RI=ri)['cost']; mc['q'][i] = qstar(p, ri)
    for c in CASES: s = single(p, c, ri); mc[c][i] = s['full']; mc['pa_'+c][i] = s['per_acc']
mc['ker_acc'] = mc.pop('pa_I-KER').copy(); mc['pa_I-KER'] = mc['ker_acc']; mc['gsl_acc'] = mc['pa_I-GSL'].copy()
st = lambda x: dict(p5=float(np.percentile(x, 5)), med=float(np.median(x)), mean=float(np.mean(x)), p95=float(np.percentile(x, 95)))
out['mc'] = {k: st(v) for k, v in mc.items()}
for nm, x in (('LC-R', mc['LC']-mc['R']), ('NI-R', mc['NI']-mc['R']), ('G1-R', mc['G1']-mc['R']), ('LC-R1', mc['LC']-mc['R1']), ('NI-R1', mc['NI']-mc['R1']), ('NI-LC', mc['NI']-mc['LC']), ('LC-RN', mc['LC']-mc['RN']), ('G1-RN', mc['G1']-mc['RN']), ('RN-R', mc['RN']-mc['R']), ('G1-R1', mc['G1']-mc['R1']), ('LC-RN1', mc['LC']-mc['RN1'])):
    out['mc'][nm] = st(x); out['mc'][nm]['p_neg'] = float(np.mean(x < 0))
    out['mc'][nm+'+'] = st(np.maximum(x, 0))
for c in CASES: out['mc'][c+'-R'] = {**st(mc[c]-mc['R']), 'p_neg': float(np.mean(mc[c] < mc['R']))}
pr = lambda r, *n: float(np.mean(sum(ent[r][k] for k in n) > 1e-3))
out['mc_prob'] = dict(LC_grid=pr('LC', 'ch4_imp_e', 'ch4_imp_n'), LC_ker=pr('LC', 'ker_imp'), LC_gsl=pr('LC', 'gsl_imp'), LC_meoh=pr('LC', 'meoh_imp'), LC_h2=pr('LC', 'h2_imp', 'h2_dom'),
    LC_dom=pr('LC', *[n for n in M.ROUTES if '_dom' in n]), NI_ch4=pr('NI', 'ch4_dom_e', 'ch4_dom_n'), NI_h2=pr('NI', 'h2_dom'), NI_meoh=pr('NI', 'meoh_dom'),
    NI_dsl=pr('NI', 'dsl_dom'), NI_gsl=pr('NI', 'gsl_dom'), NI_ker=pr('NI', 'ker_dom'), G1_ker=pr('G1', 'ker_imp'), G1_gsl=pr('G1', 'gsl_imp'), G1_h2=pr('G1', 'h2_imp', 'h2_dom'),
    ker_lt_gsl=float(np.mean(mc['ker_acc'] < mc['gsl_acc'])))
out['q_prob'] = {int(q): float(np.mean(mc['q'] > q)) for q in range(150, 451, 10)}
half = N//2; out['mc_conv'] = {k: [st(mc[k][:half]), st(mc[k][half:])] for k in ('LC', 'NI', 'R')}
np.savez_compressed(sys.argv[1] if len(sys.argv) > 1 else EXPORT_DIR/'mc_draws.npz', **{'in_'+k: v for k, v in D.items()}, **{'out_'+k: v for k, v in mc.items()}, **{f'x_{r}_{n}': ent[r][n] for r in ent for n in M.ROUTES})
print('Monte Carlo', round(time.time()-t0, 1), 's')

# ---- tornado (one-at-a-time, full PERT range)
def one(k, v):
    b = {}; 
    p = M.from_draw({k: v}) if k != 'exp_capex_f' else M.from_draw({k: v})
    ri = routes(p); return solve(p, RI=ri)['cost'], solve(dict(p, **NI), RI=ri)['cost'], refinery(p, RI=ri)['cost']
out['tornado'] = {k: [one(k, lo), one(k, hi)] for k, (lo, m, hi) in M.MC.items()}

# ---- probes for the methodological suggestions (not part of the 15 cases)
pb = {}
def three(**k): p = params(**k); return dict(LC=solve(p)['cost'], NI=solve(params(**{**k, **NI}))['cost'], NIX=solve(params(**{**k, **NI}))['X'], R=refinery(p)['cost'])
pb['part_b_extra'] = three(adv_bio=4313.+1909.9)
S = RI[1]['s']; t = out['LC-NI']['tech']; r = P0['r']
cap = t['MW']*1000*P0['el_capex']/1e6; mcap = out['LC-NI']['X']; mw = sum(mcap.values())*1e6/3600/4500/1000*P0['meth_capex']; sto = t['h2_t']*1000*.5/365*600/1e6
fixed = cap*(M.crf(r, 20)+.03)+mw*(M.crf(r, 20)+.05)+sto*(M.crf(r, 20)+.02)
sav = out['stress']['STE-N|LC']['cost']-out['LC-NI']['cost']; pb['hedge'] = dict(capex=cap+mw+sto, fixed=fixed, saving=sav, p_break=fixed/(fixed+sav))
pb['coal_2035'] = M.co2_sources(params(coal_last=2035), RI[1]['dac_ft'])['coal'][0]
out['probes'] = pb
json.dump({c: M.components(P0, c) for c in CASES+['R']}, open(EXPORT_DIR/'components.json', 'w'), indent=1, default=float)
json.dump(out, open(EXPORT_DIR/'results.json', 'w'), indent=1, default=float)
