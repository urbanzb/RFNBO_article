"""RFNBO compliance model v9.7 - least-cost RFNBO supply without a refinery (Slovenia 2030).

Three stages (manuscript Section 2): 1) regulatory accounting, 2) supply routes, 3) economic analysis
(linear programme, refinery reference case R, Monte Carlo). Units: EUR2025 real, TJ, EUR/GJ (LHV),
million EUR per year. Rebuilt from the project workbook v4 and the documented changes of v5-v8.
"""
import copy, math
import numpy as np
from scipy.optimize import linprog

LHV_H2, LHV_D, LHV_K, LHV_CH4, LHV_MEOH, LHV_GSL, LHV_LPG = 120., 42.6, 43.2, 50., 19.9, 43., 46.
DMJL = 35.9                      # MJ per litre diesel
SHARE = 0.01                     # RFNBO sub-target
KTOE = 41.868                    # TJ per ktoe
# RES share of electricity, NECP scenario with existing measures, 2030 (Table 84): hydro + solar, wind and geothermal + solid and
# liquid RES, divided by generation minus net exports of 78 ktoe
WEM_RES_E = (4431+2018+293)/(17432-78*11.63)

BASE = dict(
    # --- Stage 1: accounting (NECP scenario with additional measures) ---
    road_rail=69720., jet=1200., adv_bio=4313., res_road=2288*0.493, res_rail=852*0.493, adj_fixed=None,
    m_road=2., m_avi=3., m_int=2., refuel_syn=0.012, refuel_saf=0.06, blend_ker=0.5,
    # --- finance / electrolysis ---
    r=0.07, el_capex=1500., el_life=20, eta_el=0.64, stack_h=60000., stack_share=0.2, el_opex=0.03,
    store_cost=600., store_opex=0.02, meth_days=0.5,
    # --- hydrogen trucks ---
    hrs_cost=2000., hrs_util=0.35, hrs_opex=0.04, comp_kwh=2.2, dist_cost=1.2, fcev_prem=65000., truck_life=8,
    truck_km=125000., fcev_cons=6.1, diesel_cons=23.2, residual=0.25,
    # --- Fischer-Tropsch ---
    eta_liq=0.60, cut_dsl=0.75, cut_ker=0.70, carbon_eff=0.85, cfrac=0.86, ft_capex=1500., ft_opex=0.03,
    # --- methanation / gas vehicles ---
    eta_meth=0.78, meth_capex=340., meth_opex=0.05, co2_ch4=0.055, gas_tariff=5., gas_prem=5000., gas_cons=20.5,
    gas_station=863000., station_trucks=40, station_opex=0.04, exist_gas=205., new_gas_cap=None, fcev_cap=None,
    meth_flh=None,               # None: methanation follows the electrolyser
    # --- methanol / MTG ---
    eta_meoh=0.82, meoh_capex=500., meoh_opex=0.03, co2_meoh=1.375/19.9, blend_cost=5., meoh_cap=145.,
    mtg_yield=0.35, mtg_lpg=0.045, mtg_capex=500., mtg_opex=0.03,
    # --- CO2 ---
    dac=200., co2_buffer=5., dac_el=0.7, dac_heat=4.7/3.6, hp_cop=3., heat_share=0.7,
    c_biogas=50., v_biogas=15., c_chp=100., v_chp=100., c_cem=90., v_cem=700., cem_last=2040,
    c_coal=80., v_coal=2700., coal_last=2032, stranded=0.5, co2_sources=('biogas', 'chp', 'cement', 'coal'),
    # --- fossil values ---
    fossil=15., gas_fossil=10., ets2=45., ets1=75., intra=0.8, ef_d=74.1, ef_p=69.3, ef_g=56.1, ef_j=71.5,
    grey_h2=3.63, ref_integr=1.0,
    ref_days=None,               # H2 storage of the refinery [days]; None: as in the electricity configuration
    # --- imports ---
    add_liq=20., add_gas=15., h2_trans=3.5, h2_imp=None, exp_bio=110., exp_co2='bio',
    # h2_trans: conversion, shipping and reconversion of hydrogen [EUR/kg]; h2_imp: None = calculated, a number = fixed delivered price [EUR/kg]
    markup=0., markup_h2=None, floor_liq=None, dsl_price=None,
    pool=0., pool_cost=20., penalty=None, imports=('h2', 'ch4', 'meoh', 'gsl', 'dsl', 'ker'), domestic=True, import_cap=None,
    aviation=True,
)
CONFIG = {  # price, electrolyser h/a, storage days, synthesis h/a
    'hybrid': (75., 4500., 7., 7000.), 'solar': (61., 2200., 30., 7000.), 'hydro': (None, 3700., 7., 7000.),
    'pvbess': (None, 8000., 0., 8000.), 'monthly': (75., 6500., 2., 7000.)}
EXPORT = dict(price=25., flh=5500., days=3., syn=8000., r=0.08, el=1100., ft=1000., meoh=400., mtg=400.)
EXPORT_GAS = dict(price=42., flh=4800., days=0.5, r=0.07, el=1200., meth=250.)


def params(**kw):
    p = copy.deepcopy(BASE)
    p['cfg'] = 'hybrid'; p['cfg_over'] = {}; p['exp'] = dict(EXPORT); p['expg'] = dict(EXPORT_GAS)
    for k, v in kw.items():
        if k in ('exp', 'expg', 'cfg_over'):
            p[k].update(v)
        elif k in p:
            p[k] = v
        else:
            raise KeyError(k)
    if p['cfg'] == 'monthly':     # applied to export sites as well
        p['exp']['flh'] += 1000.; p['exp']['days'] = 1.; p['expg']['flh'] += 1000.
    return p


def crf(r, n):
    return 1/n if r == 0 else r/(1-(1+r)**(-n))


# ------------------------------------------------------------------ Stage 1
def accounting(p):
    phys = p['road_rail'] + p['jet']
    adj = p['adv_bio'] + 3*p['res_road'] + 0.5*p['res_rail'] if p['adj_fixed'] is None else p['adj_fixed']
    D = phys + adj
    w = lambda m: m - SHARE*(m-1)
    refuel = p['refuel_syn']*p['jet']
    need = SHARE*D
    net = need - w(p['m_avi'])*refuel
    return dict(phys=phys, adj=adj, D=D, need=need, net=net, refuel=refuel, w_road=w(p['m_road']), w_avi=w(p['m_avi']),
                w_int=w(p['m_int']), X_road=need/w(p['m_road']), X_avi=need/w(p['m_avi']), X_int=need/w(p['m_int']),
                X_road_net=net/w(p['m_road']), X_avi_net=net/w(p['m_avi']), X_int_net=net/w(p['m_int']),
                ker_room=(p['blend_ker']-p['refuel_saf'])*p['jet'])


# ------------------------------------------------------------------ Stage 2
def supply(p):
    price, flh, days, syn = CONFIG[p['cfg']]
    r = p['r']
    if p['cfg'] == 'hydro':
        capex = 95*1.348; price = (capex*crf(r, 40) + 0.03*capex)*1000/144
    if p['cfg'] == 'pvbess':
        price = (440*crf(r, 25) + 0.03*440 + 99*crf(r, 15) + 0.03*99)*1000/(26*8.76)
    s = dict(price=price, flh=flh, days=days, syn=syn, r=r, el=p['el_capex'], ft=p['ft_capex'], meth=p['meth_capex'],
             meoh=p['meoh_capex'], mtg=p['mtg_capex'])
    s.update(p['cfg_over'])
    return s


def h2_cost(p, s, days):
    """EUR per kg H2: electrolyser, electricity, storage."""
    kwh = LHV_H2/3.6/p['eta_el']; r = s['r']
    cap = s['el']*kwh/s['flh']
    n = int((s['flh']*p['el_life']-1)//p['stack_h'])
    pv = p['stack_share']*cap*sum((1+r)**(-k*p['stack_h']/s['flh']) for k in range(1, n+1))
    el = (cap+pv)*crf(r, p['el_life']) + p['el_opex']*cap
    st = p['store_cost']*days/365*(crf(r, 20)+p['store_opex'])
    return el, s['price']*kwh/1000, st


def h2_import(p):
    """Delivered imported hydrogen [EUR/kg]: production at the export site of the liquid fuels (EXPORT), split into electrolyser,
    electricity and storage, then transport (shipping with reconversion, tube trailer). The import mark-up of the
    stress tests applies to the whole delivered price. With a fixed price h2_imp there is no split."""
    mk = 1+(p['markup'] if p['markup_h2'] is None else p['markup_h2'])
    if p['h2_imp'] is not None: return dict(parts=(0., 0., 0.), transport=p['h2_imp']*mk, total=p['h2_imp']*mk)
    parts = tuple(x*mk for x in h2_cost(p, p['exp'], p['exp']['days'])); tr = (p['h2_trans']+p['dist_cost'])*mk
    return dict(parts=parts, transport=tr, total=sum(parts)+tr)


def plant(capex, hours, r, opex):
    return capex*1e6/3600/hours*(crf(r, 20)+opex)


def dac_cost(p, s, share, hours):
    h = share*min(1., hours/8000)
    return p['dac'] + p['co2_buffer'] + (p['dac_el'] + (1-h)*p['dac_heat']/p['hp_cop'])*s['price']


def co2_sources(p, dac_ref):
    """Levelised cost [EUR/t] over a 20-year life from 2030 and annual volume [kt]."""
    ann = lambda n: (1-(1+p['r'])**(-n))/p['r']
    def lev(c, last):
        f = ann(max(0, last-2030+1))/ann(20)
        return f*c + (1-f)*(dac_ref + p['stranded']*c)
    allsrc = dict(biogas=(p['c_biogas'], p['v_biogas']), chp=(p['c_chp'], p['v_chp']),
                  cement=(lev(p['c_cem'], p['cem_last']), p['v_cem']), coal=(lev(p['c_coal'], p['coal_last']), p['v_coal']))
    return {k: allsrc[k] for k in p['co2_sources']}


def routes(p):
    """Gross and net fuel-supply cost of all routes [EUR/GJ physical RFNBO]; domestic CO2 priced at DAC and
    replaced by cheaper sources in the optimisation."""
    s = supply(p); e = dict(p['exp']); g = dict(p['expg'])
    val_d = p['fossil'] + p['ets2']*p['ef_d']/1000; val_p = p['fossil'] + p['ets2']*p['ef_p']/1000
    val_g = p['gas_fossil'] + p['ets2']*p['ef_g']/1000; val_j = p['fossil'] + p['ets1']*p['ef_j']/1000*p['intra']
    R = {}; info = {}
    # hydrogen
    kg = 1000/LHV_H2
    h_c = sum(h2_cost(p, s, s['days']))*kg; h_m_days = p['meth_days'] if p['meth_flh'] is None else s['days']
    h_m = sum(h2_cost(p, s, h_m_days))*kg
    hrs = p['hrs_cost']*kg/365/p['hrs_util']*(crf(s['r'], 20)+p['hrs_opex'])
    comp = p['comp_kwh']*kg*s['price']/1000
    disp_h = p['diesel_cons']*DMJL/(p['fcev_cons']*LHV_H2)
    veh = (1-p['residual']/(1+s['r'])**p['truck_life'])*crf(s['r'], p['truck_life'])
    fcev = p['fcev_prem']*veh/(p['truck_km']/100*p['fcev_cons'])*kg
    mk = 1+p['markup']; h2i = h2_import(p)
    R['h2_dom'] = dict(gross=h_c+hrs+comp+p['dist_cost']*kg, value=disp_h*val_d, veh=fcev, co2=0., dac=0.)
    R['h2_imp'] = dict(gross=h2i['total']*kg+hrs+comp, value=disp_h*val_d, veh=fcev, co2=0., dac=0.)
    # synthesis helpers
    def liq(site, dom):
        hc = sum(h2_cost(p, site, site['days']))*kg
        dac_ft = dac_cost(p, site, p['heat_share'], site['syn']); dac_me = dac_cost(p, site, 0., site['syn'])
        cft = dac_ft if (dom or p['exp_co2'] == 'dac') else p['exp_bio']
        cme = dac_me if (dom or p['exp_co2'] == 'dac') else p['exp_bio']
        out = {}
        for nm, cut, lhv in (('dsl', p['cut_dsl'], LHV_D), ('ker', p['cut_ker'], LHV_K)):
            l = 1/cut; need = l/lhv*p['cfrac']*44/12/p['carbon_eff']
            out[nm] = (hc*l/p['eta_liq'] + plant(site['ft'], site['syn'], site['r'], p['ft_opex'])*l + need*cft - (l-1)*p['fossil'], need, dac_ft,
                       l/p['eta_liq'])
        me = hc/p['eta_meoh'] + plant(site['meoh'], site['syn'], site['r'], p['meoh_opex']) + p['co2_meoh']*cme
        out['meoh'] = (me, p['co2_meoh'], dac_me, 1/p['eta_meoh'])
        k = LHV_MEOH/(p['mtg_yield']*LHV_GSL)
        lpg = p['mtg_lpg']*LHV_LPG/(p['mtg_yield']*LHV_GSL)*p['fossil']
        out['gsl'] = (me*k + plant(site['mtg'], site['syn'], site['r'], p['mtg_opex']) - lpg, p['co2_meoh']*k, dac_me, k/p['eta_meoh'])
        return out
    D = liq(s, True); E = liq(e, False)
    val = dict(dsl=val_d, ker=val_j, meoh=val_p, gsl=val_p)
    extra = dict(dsl=0., ker=0., gsl=0., meoh=p['blend_cost']/3.6)
    for nm in ('meoh', 'gsl', 'dsl', 'ker'):
        prod, need, dc, h2r = D[nm]
        R[nm+'_dom'] = dict(gross=prod+extra[nm], value=val[nm], veh=0., co2=need, dac=dc, prod=prod, h2=h2r)
        prod = E[nm][0]; info['exp_'+nm] = prod*3.6
        landed = prod*mk + p['add_liq']/3.6
        if nm == 'dsl' and p['dsl_price'] is not None: landed = (p['dsl_price']+p['add_liq'])/3.6
        if p['floor_liq'] is not None: landed = p['floor_liq']/3.6
        R[nm+'_imp'] = dict(gross=landed+extra[nm], value=val[nm], veh=0., co2=0., dac=0.)
    # e-methane
    disp_g = p['diesel_cons']*DMJL/(p['gas_cons']*LHV_CH4)
    gj_truck = p['truck_km']/100*p['gas_cons']*LHV_CH4/1000
    stat = p['gas_station']/(p['station_trucks']*gj_truck)*(crf(s['r'], 20)+p['station_opex'])
    cng = p['gas_prem']*veh/gj_truck; tar = p['gas_tariff']/3.6
    mh = s['flh'] if p['meth_flh'] is None else p['meth_flh']
    dac_m = dac_cost(p, s, p['heat_share'], mh)
    prod = h_m/p['eta_meth'] + plant(s['meth'], mh, s['r'], p['meth_opex']) + p['co2_ch4']*dac_m
    gco2 = dac_cost(p, g, p['heat_share'], g.get('syn', g['flh'])) if p['exp_co2'] == 'dac' else p['exp_bio']
    gp = sum(h2_cost(p, g, g['days']))*kg/p['eta_meth'] + plant(g['meth'], g.get('syn', g['flh']), g['r'], p['meth_opex']) + p['co2_ch4']*gco2
    info['exp_ch4'] = gp*3.6
    landed = gp*mk + p['add_gas']/3.6
    for sfx, st, v, vh in (('e', 0., val_g, 0.), ('n', stat, disp_g*val_d, cng)):
        R['ch4_dom_'+sfx] = dict(gross=prod+tar+st, value=v, veh=vh, co2=p['co2_ch4'], dac=dac_m, prod=prod, h2=1/p['eta_meth'])
        R['ch4_imp_'+sfx] = dict(gross=landed+tar+st, value=v, veh=vh, co2=0., dac=0.)
    for k in R: R[k]['net'] = R[k]['gross'] - R[k]['value']
    dac_ft = dac_cost(p, s, p['heat_share'], s['syn'])
    info.update(h2_import=h2i, h_cont=h_c, h_meth=h_m, s=s, gj_truck=gj_truck, disp_h=disp_h, disp_g=disp_g, hrs=hrs, comp=comp, dac_ft=dac_ft, dac_meth=dac_m,
                dac_meoh=dac_cost(p, s, 0., s['syn']), src=co2_sources(p, dac_ft), h2parts=h2_cost(p, s, s['days']), h2parts_m=h2_cost(p, s, h_m_days))
    return R, info


ROUTES = ['h2_dom', 'h2_imp', 'ch4_dom_e', 'ch4_dom_n', 'ch4_imp_e', 'ch4_imp_n', 'meoh_dom', 'meoh_imp', 'gsl_dom', 'gsl_imp',
          'dsl_dom', 'dsl_imp', 'ker_dom', 'ker_imp']
CASE_ROUTES = {'D-H2': ['h2_dom'], 'D-CH4': ['ch4_dom_e', 'ch4_dom_n'], 'D-MeOH': ['meoh_dom'], 'D-GSL': ['gsl_dom'], 'D-DSL': ['dsl_dom'],
               'D-KER': ['ker_dom'], 'I-H2': ['h2_imp'], 'I-CH4': ['ch4_imp_e', 'ch4_imp_n'], 'I-MeOH': ['meoh_imp'], 'I-GSL': ['gsl_imp'],
               'I-DSL': ['dsl_imp'], 'I-KER': ['ker_imp']}


# ------------------------------------------------------------------ Stage 3
def solve(p, allowed=None, need=None, RI=None, vehicles=False, ref=None):
    """Least-cost portfolio. Existing gas vehicles are supplied before new CNG trucks are bought.
    ref='own' or 'purchased' adds the refinery route (own electrolyser or trucked hydrogen) to the other routes. Its integration
    cost is proportional to the supplied hydrogen, so that the refinery route alone costs the same as case R or R-N.
    vehicles=True adds the vehicle price premium to the objective, so that `cost` equals the end-user cost."""
    A = accounting(p); R, info = RI if RI is not None else routes(p)
    names = list(ROUTES) if allowed is None else list(allowed)
    if allowed is None:
        names = [n for n in names if (p['domestic'] if '_dom' in n else n.split('_')[0] in p['imports'])]
        if not p['aviation']: names = [n for n in names if not n.startswith('ker')]
    need = A['net'] if need is None else need
    src = info['src']; syn = [n for n in names if R[n]['co2'] > 0]
    pairs = [(n, k) for n in syn for k in src if src[k][0] < R[n]['dac']]
    nR, nP = len(names), len(pairs)
    extra = ['pool'] if p['pool'] > 0 else []
    if p['penalty'] is not None: extra.append('short')
    if ref: extra.append('ref')
    N = nR+nP+len(extra)
    c = np.zeros(N); ub = [None]*N
    for i, n in enumerate(names): c[i] = R[n]['net'] + (R[n]['veh'] if vehicles else 0.)
    for j, (n, k) in enumerate(pairs): c[nR+j] = (src[k][0]-R[n]['dac'])     # EUR/t = 1000 EUR/kt -> TJ basis: kt*EUR/t = 1000 EUR
    # units: X in TJ (EUR/GJ*TJ = 1000 EUR), CO2 in kt (EUR/t*kt = 1000 EUR)
    w = np.zeros(N)
    for i, n in enumerate(names): w[i] = A['w_avi'] if n.startswith('ker') else A['w_road']
    for x, nm in enumerate(extra):
        i = nR+nP+x
        if nm == 'pool': c[i] = p['pool_cost']/3.6; w[i] = A['w_avi']; ub[i] = p['pool']
        elif nm == 'ref': c[i] = refinery_unit(p, ref == 'purchased', info) + p['ref_integr']*1000/A['X_int_net']; w[i] = A['w_int']
        else: c[i] = p['penalty']; w[i] = 1.
    Au, bu = [], []
    def cap(sel, lim):
        row = np.zeros(N)
        for i, n in enumerate(names):
            if sel(n): row[i] = 1
        if row.any(): Au.append(row); bu.append(lim)
    cap(lambda n: n.startswith('meoh'), p['meoh_cap']); cap(lambda n: n.endswith('_e') and n.startswith('ch4'), p['exist_gas'])
    if p['new_gas_cap'] is not None: cap(lambda n: n.startswith('ch4') and n.endswith('_n'), p['new_gas_cap'])
    if p['fcev_cap'] is not None: cap(lambda n: n.startswith('h2'), p['fcev_cap'])
    if p['import_cap'] is not None: cap(lambda n: '_imp' in n, p['import_cap'])
    row = np.zeros(N)
    for i, n in enumerate(names): row[i] = n.startswith('ker')
    if 'pool' in extra: row[nR+nP] = 1
    if row.any(): Au.append(row); bu.append(A['ker_room'])
    for n in syn:
        row = np.zeros(N); row[names.index(n)] = -R[n]['co2']
        for j, (m, k) in enumerate(pairs):
            if m == n: row[nR+j] = 1
        Au.append(row); bu.append(0.)
    for k in src:
        row = np.zeros(N)
        for j, (m, kk) in enumerate(pairs):
            if kk == k: row[nR+j] = 1
        if row.any(): Au.append(row); bu.append(src[k][1])
    Aeq = [w]; beq = [need]
    bounds = [(0, u) for u in ub]
    def run(extra_eq=None, zero=()):
        b = list(bounds)
        for i in zero: b[i] = (0, 0)
        Ae, be = (Aeq, beq) if extra_eq is None else (Aeq+[extra_eq[0]], beq+[extra_eq[1]])
        return linprog(c, A_ub=np.array(Au) if Au else None, b_ub=bu if Au else None, A_eq=np.array(Ae), b_eq=be, bounds=b, method='highs')
    res = run()
    ie = [i for i, n in enumerate(names) if n.startswith('ch4') and n.endswith('_e')]
    inew = [i for i, n in enumerate(names) if n.startswith('ch4') and n.endswith('_n')]
    if res.status == 0 and inew and sum(res.x[i] for i in inew) > 1e-6 and sum(res.x[i] for i in ie) < p['exist_gas']-1e-6:
        row = np.zeros(N); row[ie] = 1
        cands = [run(None, inew), run((row, p['exist_gas']))]
        cands = [x for x in cands if x.status == 0]
        res = min(cands, key=lambda x: x.fun)
    if res.status != 0: return None
    X = {n: res.x[i] for i, n in enumerate(names) if res.x[i] > 1e-6}
    co2 = {pr: res.x[nR+j] for j, pr in enumerate(pairs) if res.x[nR+j] > 1e-9}
    ex = {nm: res.x[nR+nP+x] for x, nm in enumerate(extra)}
    acc = sum(v*(p['m_avi'] if n.startswith('ker') else p['m_road']) for n, v in X.items()) + ex.get('pool', 0)*p['m_avi'] + ex.get('ref', 0)*p['m_int']
    return dict(cost=res.fun/1000, enduser=res.fun/1000 + (0. if vehicles else sum(R[n]['veh']*v for n, v in X.items())/1000), X=X, co2=co2, extra=ex, acc=acc)


def refinery_unit(p, imported, info):
    """Net cost of renewable hydrogen in the refinery, without integration [EUR/GJ]."""
    if imported: h = h2_import(p)['total']*1000/LHV_H2
    elif p['ref_days'] is None: h = info['h_cont']
    else: h = sum(h2_cost(p, info['s'], p['ref_days']))*1000/LHV_H2
    return h - p['grey_h2']*1000/LHV_H2


def premium(p, imported=False, RI=None):
    """Refinery-access premium: least cost without the refinery route minus least cost with it as an additional option."""
    RI = RI if RI is not None else routes(p)
    a, b = solve(p, RI=RI), solve(p, RI=RI, ref='purchased' if imported else 'own')
    return dict(without=a['cost'], with_ref=b['cost'], premium=max(0., a['cost']-b['cost']), X=b['X'], ref=b['extra']['ref'])


def refinery(p, imported=False, RI=None):
    """Case R: renewable H2 replaces grey H2; imported=True uses trucked hydrogen instead of on-site electrolysis."""
    A = accounting(p); R, info = RI if RI is not None else routes(p)
    pool = min(p['pool'], A['X_avi_net'])     # pooled ReFuelEU volumes are open to a Member State with a refinery as well
    X = (A['net'] - A['w_avi']*pool)/A['w_int']
    return dict(cost=refinery_unit(p, imported, info)*X/1000 + p['ref_integr'] + pool*p['pool_cost']/3600, X=X, t=X/LHV_H2*1000,
                acc=X*p['m_int'] + pool*p['m_avi'])


def single(p, case, RI=None):
    """Single-route case: the route meets the net requirement alone (methanol up to the blending cap)."""
    A = accounting(p); RI = RI if RI is not None else routes(p)
    need = A['net']
    if 'MeOH' in case: need = min(need, p['meoh_cap']*A['w_road'])
    q = dict(p, new_gas_cap=None, fcev_cap=None, import_cap=None, penalty=None, pool=0.)
    s = solve(q, CASE_ROUTES[case], need, RI)
    if s is None: return None
    full = s['cost']          # cost of the full requirement; for methanol without the blending cap, so that costlier CO2 sources are included
    if need < A['net']: full = solve(dict(q, meoh_cap=1e9), CASE_ROUTES[case], A['net'], RI)['cost']
    X = sum(s['X'].values())
    return dict(s, TJ=X, per_phys=s['cost']*1000/X, per_acc=s['cost']*1000/s['acc'], veh=(s['enduser']-s['cost'])*1000/X, share=need/A['net'], full=full)


# ------------------------------------------------------------------ Monte Carlo (PERT, 53 parameters)
MC = dict(r=(.04, .07, .10), hyb_price=(60, 75, 95), hyb_flh=(3500, 4500, 5500), hyb_days=(3, 7, 14), el_capex=(1000, 1500, 2000), eta_el=(.60, .64, .68),
          stack_share=(.15, .2, .3), store_cost=(400, 600, 900), hrs_cost=(1000, 2000, 3500), hrs_util=(.25, .35, .5), comp_kwh=(1.8, 2.2, 3.0),
          dist_cost=(.6, 1.2, 2.0), fcev_prem=(30000, 65000, 100000), residual=(.1, .25, .4), diesel_cons=(20, 23.2, 26), eta_liq=(.52, .60, .67),
          cut_dsl=(.65, .75, .85), cut_ker=(.55, .70, .85), carbon_eff=(.80, .85, .90), ft_capex=(1000, 1500, 2200), eta_meth=(.74, .78, .82),
          meth_capex=(250, 340, 530), gas_prem=(2000, 5000, 15000), gas_station=(575000, 863000, 1300000), gas_tariff=(2, 5, 10), eta_meoh=(.78, .82, .86),
          meoh_capex=(300, 500, 800), mtg_yield=(.32, .35, .37), mtg_capex=(300, 500, 800), dac=(100, 200, 400), heat_share=(.4, .7, .9),
          c_biogas=(30, 50, 80), v_biogas=(5, 15, 30), c_chp=(70, 100, 150), v_chp=(0, 100, 180), c_cem=(60, 90, 140), fossil=(12, 15, 20),
          gas_fossil=(7, 10, 14), ets2=(0, 45, 90), ets1=(50, 75, 120), add_liq=(10, 20, 35), add_gas=(8, 15, 25), h2_trans=(2, 3.5, 5),
          exp_price=(18, 25, 35), exp_flh=(4500, 5500, 6500), exp_r=(.06, .08, .11), exp_capex_f=(.6, .75, 1.0), expg_price=(35, 42, 50),
          expg_flh=(4000, 5000, 6000), expg_r=(.05, .07, .10), exp_bio=(70, 110, 180), grey_h2=(3.0, 3.63, 6.0), ref_integr=(0, 1, 3))


def _link_modes():
    """The most likely value of each distribution is the central value set above (BASE, CONFIG, EXPORT, EXPORT_GAS), so an input is changed in one place only."""
    central = {k: BASE[k] for k in MC if k in BASE}
    central.update(zip(('hyb_price', 'hyb_flh', 'hyb_days'), CONFIG['hybrid']))
    central.update({f'exp_{k}': EXPORT[k] for k in ('price', 'flh', 'r')}); central.update({f'expg_{k}': EXPORT_GAS[k] for k in ('price', 'flh', 'r')})
    for k, v in central.items():
        lo, _, hi = MC[k]
        if not lo <= v <= hi: raise ValueError(f'{k}: the central value {v} lies outside its Monte Carlo range {lo}-{hi}; adapt the range in MC as well')
        MC[k] = (lo, v, hi)


_link_modes()


def from_draw(d, **kw):
    base = {k: v for k, v in d.items() if k in BASE}
    over = {}
    for a, b in (('hyb_price', 'price'), ('hyb_flh', 'flh'), ('hyb_days', 'days')):
        if a in d: over[b] = d[a]
    ex, eg = {}, {}
    for a, b in (('exp_price', 'price'), ('exp_flh', 'flh'), ('exp_r', 'r')):
        if a in d: ex[b] = d[a]
    for a, b in (('expg_price', 'price'), ('expg_flh', 'flh'), ('expg_r', 'r')):
        if a in d: eg[b] = d[a]
    if 'exp_capex_f' in d:
        f = d['exp_capex_f']; g = lambda k: d.get(k, BASE[k])
        ex.update(el=f*g('el_capex'), ft=f*g('ft_capex'), meoh=f*g('meoh_capex'), mtg=f*g('mtg_capex')); eg.update(el=f*g('el_capex'), meth=f*g('meth_capex'))
    base.update(kw)
    return params(cfg_over=over, exp=ex, expg=eg, **base)


def sample(n, seed):
    rng = np.random.default_rng(seed); out = {}
    for k, (a, m, b) in MC.items():
        al = 1+4*(m-a)/(b-a); be = 1+4*(b-m)/(b-a)
        if k == 'h2_trans':      # own random stream; the old draw is skipped, so all other parameters keep the values of the earlier runs
            rng.beta(1+4*2.5/5.5, 1+4*3/5.5, n); out[k] = a+(b-a)*np.random.default_rng([seed, 1]).beta(al, be, n); continue
        out[k] = a+(b-a)*rng.beta(al, be, n)
    return out


# ------------------------------------------------------------------ case definitions (Section 2.5, Figure 3)
NI = dict(imports=())
VARIANTS = {
    'SV-E1': dict(cfg='solar'), 'SV-E2': dict(cfg='hydro'), 'SV-E3': dict(cfg='pvbess'), 'SV-E4': dict(cfg='monthly'),
    'SV-C1': dict(co2_sources=()), 'SV-C2': dict(co2_sources=('biogas', 'chp')),
    # methanation operated like the liquid syntheses: 7,000 h and 7 days of H2 storage (export site: 8,000 h, 3 days)
    'SV-S1': dict(meth_flh=7000., expg=dict(syn=8000., days=3.)),
    'SV-A1': dict(refuel_syn=0.007), 'SV-A2': dict(refuel_syn=0.0), 'SV-A3': dict(pool=100.),
    'SV-G1': dict(imports=('h2', 'meoh', 'gsl', 'dsl', 'ker')),
    'SV-X1': dict(exp=dict(r=0.11), expg=dict(r=0.10)),
    'SV-X2': dict(exp=dict(el=1500., ft=1500., meoh=500., mtg=500.), expg=dict(el=1500., meth=340.)),
    'SV-X3': dict(exp_co2='dac'), 'SV-X4': dict(dsl_price=165.),
    # SV-D1: NECP scenario with existing measures, 2030 (Table 84): 60 ktoe electricity, 114 ktoe biofuels, all counted twice
    'SV-D1': dict(road_rail=91900.-1200., adv_bio=114*KTOE, res_road=(60*KTOE-852)*WEM_RES_E, res_rail=852*WEM_RES_E),
    # SV-M2: 3 vol% methanol; within 3.7 wt% oxygen this allows at most about 5.8 vol% ethanol (see methanol_room)
    'SV-M1': dict(meoh_cap=0.), 'SV-M2': dict(meoh_cap=272.), 'SV-R1': dict(m_int=1.)}
STRESS = {'ST25': dict(markup=0.25), 'ST50': dict(markup=0.50), 'STE': dict(markup=1.0, floor_liq=630.)}


def methanol_room(ethanol, oxygen, rho=(745., 792., 789.)):
    """Methanol share [vol%] that keeps the oxygen content [wt%] of petrol with the given ethanol share [vol%]."""
    e = ethanol/100; k = oxygen/100; rp, rm, re = rho
    m = (k*(rp*(1-e)+re*e) - .3473*re*e)/(.4993*rm - k*(rm-rp))
    return min(3., max(0., m*100))


# ------------------------------------------------------------------ cost components (Figure 4, Spreadsheet S1)
COMPONENTS = ['Electricity for electrolysis', 'Electrolyser', 'Hydrogen storage', 'Synthesis plant', 'CO2 supply',
              'Transport, distribution and refuelling', 'Credits']


def components(p, case):
    """Net fuel-supply cost of a single-route case split into components [EUR per GJ of accounted RFNBO]."""
    RI = routes(p); R, info = RI; s = info['s']; kg = 1000/LHV_H2; out = dict.fromkeys(COMPONENTS, 0.); acc = 0.
    if case in ('R', 'RN'):
        r = refinery(p, case == 'RN', RI); h2i = info['h2_import']; el, pw, st = (x*kg for x in (h2_cost(p, s, s['days']) if case == 'R' else h2i['parts'])); acc = r['acc']; X = r['X']
        for k, v in (('Electricity for electrolysis', pw*X), ('Electrolyser', el*X), ('Hydrogen storage', st*X),
                     ('Transport, distribution and refuelling', p['ref_integr']*1000+(h2i['transport']*kg*X if case == 'RN' else 0.)), ('Credits', -p['grey_h2']*kg*X)): out[k] += v
        return {k: v/acc for k, v in out.items()}
    q = single(p, case, RI); acc = q['acc']
    co2c = sum(v*info['src'][k][0] for (n, k), v in q['co2'].items()); used = sum(q['co2'].values())
    for n, X in q['X'].items():
        dom = '_dom' in n; fam = n.split('_')[0]; site = s if dom else (p['expg'] if fam == 'ch4' else p['exp'])
        out['Credits'] -= R[n]['value']*X
        if fam == 'h2':
            el, pw, st = (x*kg for x in (h2_cost(p, s, s['days']) if dom else info['h2_import']['parts']))
            out['Electrolyser'] += el*X; out['Electricity for electrolysis'] += pw*X; out['Hydrogen storage'] += st*X
            out['Transport, distribution and refuelling'] += (R[n]['gross']-el-pw-st)*X
            continue
        days = p['meth_days'] if (fam == 'ch4' and dom) else site['days']
        el, pw, st = (x*kg for x in h2_cost(p, site, days))
        if fam in ('dsl', 'ker'):
            l = 1/p['cut_'+fam]; h = l/p['eta_liq']; pl = plant(site['ft'], site['syn'], site['r'], p['ft_opex'])*l
            need = l/(LHV_D if fam == 'dsl' else LHV_K)*p['cfrac']*44/12/p['carbon_eff']; cred = (l-1)*p['fossil']
        elif fam == 'ch4':
            h = 1/p['eta_meth']; pl = plant(site['meth'], site['flh'], site['r'], p['meth_opex']); need = p['co2_ch4']; cred = 0.
        else:
            k = 1. if fam == 'meoh' else LHV_MEOH/(p['mtg_yield']*LHV_GSL)
            h = k/p['eta_meoh']; pl = plant(site['meoh'], site['syn'], site['r'], p['meoh_opex'])*k; need = p['co2_meoh']*k; cred = 0.
            if fam == 'gsl': pl += plant(site['mtg'], site['syn'], site['r'], p['mtg_opex']); cred = p['mtg_lpg']*LHV_LPG/(p['mtg_yield']*LHV_GSL)*p['fossil']
        if dom: cc = need*X*R[n]['dac']            # replaced below
        else: cc = need*X*p['exp_bio']
        out['Electrolyser'] += el*h*X; out['Electricity for electrolysis'] += pw*h*X; out['Hydrogen storage'] += st*h*X
        out['Synthesis plant'] += pl*X; out['CO2 supply'] += cc; out['Credits'] -= cred*X
        out['Transport, distribution and refuelling'] += (R[n]['gross'] - (el+pw+st)*h - pl + cred)*X - cc
        if dom: out['CO2 supply'] += sum(v*(info['src'][k][0]-R[n]['dac']) for (m, k), v in q['co2'].items() if m == n)
    out = {k: v/acc for k, v in out.items()}
    assert abs(sum(out.values())-q['per_acc']) < 1e-6, (case, sum(out.values()), q['per_acc'])
    return out
