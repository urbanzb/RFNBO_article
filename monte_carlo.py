"""Monte Carlo simulation: runs the draws on several processor cores and writes them to export/mc_draws.npz (called by run_cases.py).

python monte_carlo.py [output.npz]; needs about 1 to 4 minutes, depending on the number of cores.
"""
import os, pathlib, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
EXPORT_DIR = pathlib.Path(__file__).resolve().parent/'export'; EXPORT_DIR.mkdir(exist_ok=True)      # folder for all outputs
import numpy as np
import rfnbo_model as M
from rfnbo_model import refinery, routes, single, solve

N, SEED = 3000, 20261119
CASES = list(M.CASE_ROUTES); NI = dict(imports=()); G1 = M.VARIANTS['SV-G1']
# refinery-access premium: name -> changed parameters, matching case without the refinery route, hydrogen supply of the refinery
PREMIUM = {'P_LC': ({}, 'LC', 'own'), 'P_NI': (NI, 'NI', 'own'), 'P_G1': (G1, 'G1', 'own'), 'P_R1': (dict(m_int=1.), 'LC', 'own'), 'P_NIR1': (dict(m_int=1., **NI), 'NI', 'own'),
           'P_3d': (dict(ref_days=3.), 'LC', 'own'), 'P_0d': (dict(ref_days=0.), 'LC', 'own'), 'P_LCN': (dict(domestic=False), 'LCN', 'purchased')}

VEHICLES = (('LC', {}, 'own'), ('NI', NI, 'own'), ('LCN', dict(domestic=False), 'purchased'))


def qstar(p, RI):
    """Production cost at which imported e-diesel costs the same as domestic e-methane [EUR/MWh]"""
    return (single(p, 'D-CH4', RI)['per_phys']+RI[0]['dsl_imp']['value'])*3.6-p['add_liq']


def draw(d):
    """All results of one draw: values and the portfolios of LC, LC-NI and SV-G1"""
    p = M.from_draw(d); ri = routes(p); v = {}; x = {}
    for nm, g in (('LC', {}), ('NI', NI), ('G1', G1)):
        s = solve(dict(p, **g), RI=ri); v[nm] = s['cost']; x[nm] = s['X']
        if nm != 'G1': v[nm+'_eu'] = s['enduser']
    v['LCN'] = solve(dict(p, domestic=False), RI=ri)['cost']; one = dict(p, m_int=1.)
    v['R'], v['R1'] = refinery(p, RI=ri)['cost'], refinery(one, RI=ri)['cost']; v['RN'], v['RN1'] = refinery(p, True, ri)['cost'], refinery(one, True, ri)['cost']; v['q'] = qstar(p, ri)
    for nm, (k, base, how) in PREMIUM.items(): v[nm] = max(0., v[base]-solve(dict(p, **k), RI=ri, ref=how)['cost'])
    for nm, k, how in VEHICLES:      # additional vehicle cost included in the objective (Section 3.3)
        q = dict(p, **k); s = solve(q, RI=ri, vehicles=True); v[nm+'v'], x[nm+'v'] = s['cost'], s['X']; v['PV_'+nm] = max(0., s['cost']-solve(q, RI=ri, vehicles=True, ref=how)['cost'])
    for c in CASES: s = single(p, c, ri); v[c] = s['full']; v['pa_'+c] = s['per_acc']; v['pav_'+c] = s['enduser']*1000/s['acc']      # pav_: including the additional vehicle cost
    return v, x


def main(path=EXPORT_DIR/'mc_draws.npz'):
    D = M.sample(N, SEED); ds = [{k: float(v[i]) for k, v in D.items()} for i in range(N)]
    with ProcessPoolExecutor(max(1, os.cpu_count() or 1)) as ex: res = list(ex.map(draw, ds, chunksize=25))
    mc = {k: np.array([v[k] for v, _ in res]) for k in res[0][0]}; mc['ker_acc'], mc['gsl_acc'] = mc['pa_I-KER'], mc['pa_I-GSL']
    np.savez_compressed(path, **{'in_'+k: v for k, v in D.items()}, **{'out_'+k: v for k, v in mc.items()}, **{f'x_{r}_{n}': np.array([x[r].get(n, 0.) for _, x in res]) for r in ('LC', 'NI', 'G1', 'LCv', 'NIv') for n in M.ROUTES})


if __name__ == '__main__': main(*sys.argv[1:2])
