"""Regression test: with grey hydrogen at 3.76 EUR/kg the model reproduces the values published in manuscript draft 4 (model v7)."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import rfnbo_model as M
V, S, NI = M.VARIANTS, M.STRESS, dict(imports=()); G, P = V['SV-G1'], dict(penalty=60.)
D1 = dict(road_rail=90700., adj_fixed=1826.1)     # denominator with existing measures as used in draft 4
T = [('LC', 13.7, {}), ('LC-NI', 23.4, NI), ('SV-G1', 14.9, G), ('SV-G1 without aviation', 15.0, dict(aviation=False, **G)), ('SV-X1', 15.1, V['SV-X1']), ('SV-X2', 15.7, V['SV-X2']), ('SV-X3', 16.6, V['SV-X3']),
     ('SV-G1 with DAC at export sites', 18.3, dict(exp_co2='dac', **G)), ('SV-X4', 12.3, V['SV-X4']), ('SV-D1', 16.6, D1), ('SV-D1 without imports', 28.2, {**D1, **NI}), ('SV-M1', 14.7, V['SV-M1']), ('SV-M2', 12.9, V['SV-M2']),
     ('SV-E4', 12.1, dict(cfg='monthly')), ('SV-E4 without imports', 20.1, dict(cfg='monthly', **NI)), ('SV-E1 without imports', 30.2, dict(cfg='solar', **NI)), ('SV-E2 without imports', 29.4, dict(cfg='hydro', **NI)),
     ('no new CNG trucks, no imports', 24.2, dict(new_gas_cap=0., **NI)), ('SV-C1 without imports', 26.5, dict(co2_sources=(), **NI)), ('ST25-A', 17.9, {**S['ST25'], **P}), ('ST50-A', 22.1, {**S['ST50'], **P}), ('ST50-N', 22.2, dict(domestic=False, **S['ST50'], **P)),
     ('STE-A', 23.4, {**S['STE'], **P}), ('STE-N', 32.0, dict(domestic=False, **S['STE'], **P)), ('ST50-N without grid gas', 24.3, dict(domestic=False, **S['ST50'], **P, **G)), ('STE-N without grid gas', 38.9, dict(domestic=False, **S['STE'], **P, **G)),
     ('no supply (penalty)', 44.7, dict(domestic=False, **P, **NI)), ('pooling 100 TJ, SV-G1', 8.8, dict(pool=100., **G))]
_now = dict(M.EXPORT_GAS); M.EXPORT_GAS.update(price=35., flh=5000.)     # draft 4 used 35 EUR/MWh for e-methane from Iberia
ROWS = [(n, t, M.solve(M.params(grey_h2=3.76, h2_imp=8., **k))['cost']) for n, t, k in T] + [('R', 12.7, M.refinery(M.params(grey_h2=3.76))['cost'])]
M.EXPORT_GAS.update(_now)
if __name__ == '__main__':
    for n, t, v in ROWS: print(f'{n:34s} {t:6.1f} {v:7.2f}  {"ok" if abs(t-v) < 0.13 else "DIFFERENT"}')
    assert all(abs(t-v) < 0.13 for _, t, v in ROWS); print('all', len(ROWS), 'values reproduced within 0.13 million EUR per year')
