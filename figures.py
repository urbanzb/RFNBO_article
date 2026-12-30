"""Figures of the manuscript and the supplementary material from results.json, components.json and mc_draws.npz."""
import json, os, pathlib, sys
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
EXPORT_DIR = pathlib.Path(__file__).resolve().parent/'export'; EXPORT_DIR.mkdir(exist_ok=True)      # folder for all outputs
o = json.load(open(EXPORT_DIR/'results.json')); cp = json.load(open(EXPORT_DIR/'components.json')); mc = np.load(os.environ.get('MC_DRAWS', EXPORT_DIR/'mc_draws.npz'))
fam = [f for f in ('Liberation Serif', 'Times New Roman', 'STIXGeneral') if any(f == x.name for x in matplotlib.font_manager.fontManager.ttflist)][0]
plt.rcParams.update({'font.family': fam, 'mathtext.fontset': 'stix', 'font.size': 9, 'axes.labelsize': 9, 'axes.titlesize': 9, 'xtick.labelsize': 8, 'ytick.labelsize': 8.5,
    'legend.fontsize': 8, 'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False, 'savefig.dpi': 300, 'savefig.bbox': 'tight', 'hatch.linewidth': .8, 'axes.titlelocation': 'left'})
BLUE, ORANGE, GREEN, DGREEN, GREY, INK, GRID = '#2a78d6', '#eb6834', '#1baf7a', '#007a3d', '#6b6b6b', '#111111', '#e3e3e3'
DOM = ['D-H2', 'D-CH4', 'D-MeOH', 'D-GSL', 'D-DSL', 'D-KER']; IMP = [c.replace('D-', 'I-') for c in DOM]
NAMES = {'H2': r'H$_2$ trucks', 'CH4': 'e-methane', 'MeOH': 'e-methanol', 'GSL': 'e-gasoline', 'DSL': 'e-diesel', 'KER': 'e-kerosene'}
lab = lambda c: f"{NAMES[c.split('-')[1]]}, {'domestic' if c[0] == 'D' else 'imported'} ({c})" if c[:2] in ('D-', 'I-') else c
R = o['R']['cost']; FIGS = {}
OUT = pathlib.Path(sys.argv[1] if __name__ == '__main__' and len(sys.argv) > 1 else EXPORT_DIR)      # folder for the figures: python figures.py [folder]
def done(fig, nm):
    fig.savefig(OUT/nm); FIGS[nm] = fig


# ---- aviation contribution (not in the article since draft 4_6)
def figAv():
    a = o['accounting']; x = np.linspace(0, 620, 200); y = 3*x/(a['D']+2*x)*100
    fig, ax = plt.subplots(figsize=(4.6, 3.0)); ax.axvspan(a['ker_room']+a['refuel'], 620, color='#f1f1f1', zorder=0)
    ax.axhline(1, color=GREY, ls='--', lw=1); ax.plot(x, y, color=DGREEN, lw=2)
    ax.plot([a['X_avi']], [1], 'o', color=DGREEN, ms=6); ax.annotate(f"{a['X_avi']:.0f} TJ = 22% of\nprojected jet fuel", (a['X_avi'], 1), (290, .62), arrowprops=dict(arrowstyle='-', lw=.7, color=INK), fontsize=8.5)
    ax.plot([a['refuel']], [3*a['refuel']/(a['D']+2*a['refuel'])*100], 'D', color=ORANGE, ms=6)
    ax.annotate(f"ReFuelEU synthetic share\n(1.2%): {a['refuel']:.1f} TJ", (a['refuel'], .055), (100, .07), arrowprops=dict(arrowstyle='-', lw=.7, color=INK), fontsize=8.5)
    ax.text(318, 1.04, 'RED III sub-target (1 pp)', fontsize=8.5, color='#444444'); ax.text(581, .12, '50% blending limit', rotation=90, ha='center', va='bottom', fontsize=8.5, color='#444444')
    ax.set(xlim=(0, 620), ylim=(0, 2.4), xlabel='E-kerosene supplied at Ljubljana Airport in 2030 [TJ]', ylabel='Contribution to the target\n[percentage points]'); ax.set_yticks(np.arange(0, 2.5, .5)); ax.grid(color=GRID, lw=.6); ax.set_axisbelow(True)
    done(fig, 'Figure_aviation_not_in_article.png')


# ---- Figure 3: cost components of the single-route cases
CC = {'Electricity for electrolysis': ('#1f5fae', None), 'Electrolyser': ('#6ea6e6', None), 'Hydrogen storage': ('#c3dbf6', None), 'Synthesis plant': (ORANGE, None),
      'CO2 supply': ('#7a7a7a', None), 'Transport, distribution and refuelling': (GREEN, None), 'Credits': ('#ffffff', '....')}
VEH = '#8a5bb0'
def fig3():
    rows = DOM+IMP+['R', 'RN']; y = np.array([0, 1, 2, 3, 4, 5, 6.7, 7.7, 8.7, 9.7, 10.7, 11.7, 13.4, 14.4]); fig, ax = plt.subplots(figsize=(6.3, 5.4)); left = np.zeros(14)
    assert abs(sum(cp['RN'].values())-o['RN']['base']['cost']/o['R']['acc']*1000) < .05
    for k, (c, h) in CC.items():
        v = np.array([cp[r][k] for r in rows]); base = np.where(v >= 0, left, 0); ed = '#777777' if h else 'white'
        ax.barh(y, v, .66, left=base, color=c, hatch=h, edgecolor=ed, lw=.5); left += np.where(v > 0, v, 0)
    # additional vehicle cost (hydrogen trucks, new CNG trucks), not part of the net fuel-supply cost. For the new CNG trucks (0.1 EUR/GJ) the segment is
    # outlined in its own colour to stay visible. The marker and the Monte Carlo percentiles show the net cost including vehicles
    veh = np.array([0. if r in ('R', 'RN') else (o['single'][r]['enduser']-o['single'][r]['cost'])*1000/o['single'][r]['acc'] for r in rows])
    ax.barh(y[veh > 0], veh[veh > 0], .66, left=left[veh > 0], color=VEH, edgecolor=['white' if w > .5 else VEH for w in veh[veh > 0]], lw=.5)
    for yy, r, w in zip(y, rows, veh):
        if r in ('R', 'RN'): net = (o['R'] if r == 'R' else o['RN']['base'])['cost']/o['R']['acc']*1000; m = {k: o['mc'][r][k]/o['R']['acc']*1000 for k in ('p5', 'med', 'p95')}
        else: net = o['single'][r]['per_acc']; m = o['mc']['pav_'+r]      # percentiles including the additional vehicle cost
        ax.plot([m['p5'], m['p95']], [yy+.42]*2, color=INK, lw=1); ax.plot([m['med']], [yy+.42], 'o', ms=2.6, color=INK)
        ax.plot([net+w], [yy], marker='D', ms=5.5, color='#ffd23f', mec=INK, mew=.9, zorder=5)
    ax.axvline(0, color=INK, lw=.8); ax.set_yticks(y, [lab(r)+('*' if o['single'][r]['full'] > o['single'][r]['cost']+.005 else '') for r in rows[:-2]]+['Refinery reference (R)', 'Refinery, imported H$_2$ (R-N)']); ax.invert_yaxis(); ax.set_xlabel('Cost per GJ of accounted RFNBO [EUR/GJ]'); ax.set_xlim(-17, 95); ax.grid(axis='x', color=GRID, lw=.6); ax.set_axisbelow(True)
    ax.tick_params(axis='y', length=0); ax.spines['left'].set_visible(False)
    hd = [Patch(fc=c, hatch=h, ec='#777777' if h else c, label={'CO2 supply': r'CO$_2$ supply', 'Credits': 'Displaced fossil fuel and co-products'}.get(k, k)) for k, (c, h) in CC.items()]
    hd.insert(6, Patch(fc=VEH, ec=VEH, label='Additional vehicle cost'))
    hd += [Line2D([], [], marker='D', color='none', mfc='#ffd23f', mec=INK, ms=5.5, label='Net cost including vehicles'),
           Line2D([], [], marker='o', color=INK, lw=1, ms=3, label='Net cost including vehicles, Monte Carlo\nmedian, 5th–95th percentile')]
    fig.legend(handles=hd, loc='upper center', bbox_to_anchor=(.5, .015), ncol=2, fontsize=8, columnspacing=1.6, handlelength=1.8)
    fig.text(.5, -.225, f"* Hypothetical as a single route: the blending limit allows only {o['single']['D-MeOH']['TJ']:.0f} of the {o['accounting']['X_road_net']:.0f} TJ required. Costs apply to {o['single']['D-MeOH']['TJ']:.0f} TJ.", ha='center', va='top', fontsize=8)
    done(fig, 'Figure_3.png')


# ---- Figure S8: annual cost of the 12 single-route cases compared with R
def figS8():
    rows = DOM+IMP; y = np.array([0, 1, 2, 3, 4, 5, 6.6, 7.6, 8.6, 9.6, 10.6, 11.6]); fig, ax = plt.subplots(figsize=(6.3, 4.4))
    ax.axvspan(o['mc']['R']['p5'], o['mc']['R']['p95'], color='#ececec', zorder=0, lw=0); ax.axvline(R, color=INK, ls='--', lw=1.2, zorder=4)
    for yy, r in zip(y, rows):
        v, full = o['single'][r]['cost'], o['single'][r]['full']; m = o['mc'][r]; col = BLUE if r[0] == 'D' else ORANGE
        ax.barh(yy, v, .66, color=col, zorder=2)
        if full > v+.01: ax.barh(yy, full-v, .66, left=v, color='white', edgecolor=col, hatch='////', lw=.8, zorder=2)
        ax.plot([m['p5'], m['p95']], [yy]*2, color=INK, lw=1, zorder=5); ax.plot([m['med']], [yy], 'o', ms=3, color=INK, zorder=5)
        d = full-R; ax.text(max(m['p95'], full)+.9, yy, f"{full:.1f}  ({d:+.1f})".replace('-', '−'), va='center', fontsize=8.5)
    ax.set_yticks(y, [lab(r) for r in rows]); ax.invert_yaxis(); ax.set_xlim(0, 76); ax.set_xlabel('Total annual cost [million EUR per year]; difference to case R in brackets'); ax.grid(axis='x', color=GRID, lw=.6); ax.set_axisbelow(True); ax.tick_params(axis='y', length=0)
    hd = [Patch(fc=BLUE, label='Domestic route'), Patch(fc=ORANGE, label='Imported route'), Patch(fc='white', ec=GREY, hatch='////', label='Beyond methanol\nblending limit'), Line2D([], [], color=INK, ls='--', lw=1.2, label=f'Case R ({R:.1f})'), Patch(fc='#ececec', label='Case R, 5th–95th\npercentile'), Line2D([], [], color=INK, marker='o', ms=3, lw=1, label='Median, 5th–95th\npercentile')]
    ax.legend(handles=hd, loc='lower right', bbox_to_anchor=(1.02, .0), fontsize=8, handlelength=1.6, labelspacing=.55); done(fig, 'Figure_S8.png')


# ---- Figure 4: annual cost without and with the refinery route, and distribution of the refinery-access premium
def fig4():
    NAVY = '#17365d'; pr = o['premium']; fig, (ax, bx) = plt.subplots(2, 1, figsize=(6.3, 4.5), height_ratios=[5, 3], gridspec_kw=dict(hspace=.5))
    y0 = np.array([0, .95, 2.4, 3.35, 4.8, 5.75]); L = []
    for i, (n, k, b, p) in enumerate((('All imports', 'LC', 'LC', 'P_LC'), ('No imports', 'NI', 'NI', 'P_NI'), ('All imports, no new\nplants by 2030', 'LC-N', 'LCN', 'P_LCN'))):
        for j, (c, x, col) in enumerate(((pr[k]['without'], mc['out_'+b], NAVY), (pr[k]['with_ref'], mc['out_'+b]-mc['out_'+p], GREY))):
            y = y0[2*i+j]; q = np.percentile(x, [5, 50, 95]); ax.barh(y, c, .8, color=col, zorder=2); ax.plot(q[[0, 2]], [y]*2, color='white', lw=2.6, zorder=4); ax.plot(q[[0, 2]], [y]*2, color=INK, lw=1, zorder=5); ax.plot([q[1]], [y], 'o', ms=4, color=INK, mec='white', mew=.7, zorder=6)
            ax.text(q[2]+.6, y, f'{c:.1f}', va='center', fontsize=8.5, fontweight='bold')
        L.append(n)
    ax.set_yticks([.475, 2.875, 5.275], L); ax.set_ylim(6.35, -.6); ax.set_xlim(0, 46); ax.set_xlabel('Annual cost of the least-cost portfolio [million EUR per year]'); ax.grid(axis='x', color=GRID, lw=.6); ax.set_axisbelow(True); ax.tick_params(axis='y', length=0)
    ax.legend(handles=[Patch(fc=NAVY, label='Without a refinery'), Patch(fc=GREY, label='With the refinery route\nas an additional option'), Line2D([], [], color=INK, marker='o', ms=3.5, lw=1, label='Median, 5th–95th\npercentile')], loc='center right', fontsize=8, handlelength=1.4)
    ax.text(-.3, 1.04, 'a', transform=ax.transAxes, fontweight='bold', fontsize=11); bx.text(-.3, 1.06, 'b', transform=bx.transAxes, fontweight='bold', fontsize=11)
    for i, (k, p) in enumerate((('LC', 'P_LC'), ('NI', 'P_NI'), ('LC-N', 'P_LCN'))):
        x = mc['out_'+p]; q = np.percentile(x, [5, 25, 50, 75, 95]); c = pr[k]['premium']
        bx.barh(i, q[3]-q[1], .5, left=q[1], color='#9db7d8', zorder=2); bx.plot(q[[0, 4]], [i]*2, color=INK, lw=1, zorder=1); bx.plot([q[2]]*2, [i-.25, i+.25], color=INK, lw=1.6, zorder=3); bx.plot([c], [i], 'D', ms=5.5, color='#ffd23f', mec=INK, mew=.9, zorder=5, clip_on=False); bx.text(q[4]+.5, i, '<0.1' if 1e-3 < c < .05 else f'{c:.1f}', va='center', fontsize=8.5, fontweight='bold')
    bx.axvline(0, color=INK, lw=1); bx.set_yticks(range(3), L); bx.set_ylim(2.6, -.6); bx.set_xlim(0, 23); bx.set_xlabel('Refinery-access premium [million EUR per year]'); bx.grid(axis='x', color=GRID, lw=.6); bx.set_axisbelow(True); bx.tick_params(axis='y', length=0)
    bx.legend(handles=[Line2D([], [], marker='D', color='none', mfc='#ffd23f', mec=INK, ms=5.5, label='Central value'), Line2D([], [], color=INK, lw=1.6, label='Median'), Patch(fc='#9db7d8', label='25th–75th percentile'), Line2D([], [], color=INK, lw=1, label='5th–95th percentile')], loc='center right', fontsize=8, handlelength=1.4); done(fig, 'Figure_4.png')


# ---- Figure 5: stress tests
def fig5():
    s = o['stress']; g = ['Production cost\n(LC)', '+25%\n(ST25)', '+50%\n(ST50)', 'EASA price\n(STE)', 'No imports']; pen = s['none-N|LC']['cost']; ks = ('base', 'ST25', 'ST50', 'STE')
    A = [s[k+'-A|LC']['cost'] for k in ks]+[o['LC-NI']['cost']]; N = [s[k+'-N|LC']['cost'] for k in ks]+[pen]; RN = [o['RN'][k]['cost'] for k in ks]+[pen]
    fig, ax = plt.subplots(figsize=(6.3, 3.7)); x = np.arange(5)
    for d, v, c in ((-.28, A, BLUE), (0, N, ORANGE), (.28, RN, GREY)):
        for i, (xx, vv) in enumerate(zip(x+d, v)):
            p = d >= 0 and i == 4; ax.bar(xx, vv, .26, color='white' if p else c, edgecolor=c, hatch='////' if p else None, zorder=2); ax.text(xx, vv+.7, f'{vv:.1f}', ha='center', fontsize=8, zorder=6)
    ax.axhline(R, color=INK, ls='--', lw=1.2, zorder=3); ax.axhline(pen, color=GREY, ls=':', lw=1.2, zorder=1)
    ax.text(-.42, pen+.8, 'Full penalty, 60 EUR per accounted GJ', fontsize=8.5, color='#444444'); ax.set_xticks(x, g); ax.set(ylim=(0, 52), xlim=(-.5, 4.5), ylabel='Compliance cost [million EUR per year]', xlabel='Price level of imported RFNBOs and hydrogen'); ax.grid(axis='y', color=GRID, lw=.6); ax.set_axisbelow(True); ax.tick_params(axis='x', length=0)
    fig.legend(handles=[Patch(fc=BLUE, label='No refinery, domestic plants available (-A)'), Patch(fc=ORANGE, label='No refinery, domestic plants not available (-N)'), Patch(fc=GREY, label='Refinery reference with imported hydrogen only (R-N)'), Line2D([], [], color=INK, ls='--', lw=1.2, label=f'Refinery reference with own electrolyser (R, {R:.1f})'), Patch(fc='white', ec=GREY, hatch='////', label='Penalty only')], loc='upper center', bbox_to_anchor=(.5, .0), ncol=2, fontsize=8.2, columnspacing=1.2); done(fig, 'Figure_5.png')


# ---- Figure S9: portfolio by import price of e-kerosene, variant SV-G1
def figS9():
    r = o['ker_sweep']; q = np.array([x['q'] for x in r]); g = lambda k: np.array([x.get(k, 0.) for x in r]); fig, ax = plt.subplots(figsize=(4.6, 3.1))
    ax.stackplot(q, g('meoh_imp'), g('ker_imp'), g('gsl_imp'), colors=['#f6b79c', DGREEN, '#c94a17'], step='post', lw=0)
    c = o['info']['exp_ker']; ax.axvline(c, color=INK, ls='--', lw=1); ax.annotate(f'Central production\ncost ({c:.0f})', (c, 395), (c-4, 395), ha='right', va='center', fontsize=8.5)
    ax.text(187, 120, 'Imported\ne-kerosene', color='white', ha='center', va='center', fontsize=9); ax.text(258, 225, 'Imported\ne-kerosene', color='white', ha='center', va='center', fontsize=9); ax.text(257, 72, 'Imported e-methanol', color=INK, ha='center', va='center', fontsize=8.5); ax.text(321.5, 260, 'Imported\ne-gasoline', color='white', ha='center', va='center', fontsize=9)
    ax.set(xlim=(150, 350), ylim=(0, 430), xlabel='Production cost of imported e-kerosene [EUR/MWh]', ylabel='RFNBO supplied [TJ]'); done(fig, 'Figure_S9.png')


# ---- Figure S10: domestic portfolio (case LC-NI) under changed conditions
def figS10():
    V, X = o['variants'], o['extra']; q = lambda d: (d['cost'], d['X'])
    rows = [('Central case LC-NI', *q(o['LC-NI'])), ('No new CNG trucks', *q(X['NI_noCNG'])), ('Continuous methanation (SV-S1)', *q(V['SV-S1']['NI'])), ('CO$_2$ from DAC only (SV-C1)', *q(V['SV-C1']['NI'])),
            ('Monthly correlation (SV-E4)', *q(V['SV-E4']['NI'])), ('New hydropower (SV-E2)', *q(V['SV-E2']['NI'])), ('Solar-dominated PPA (SV-E1)', *q(V['SV-E1']['NI']))]
    comp = [('ch4_dom_e', 'E-methane, existing gas vehicles', '#1f5fae'), ('ch4_dom_n', 'E-methane, new CNG trucks', '#8fbcf0'), ('meoh_dom', 'E-methanol in petrol', ORANGE), ('h2_dom', 'Hydrogen trucks', GREEN)]
    fig, ax = plt.subplots(figsize=(4.5, 3.2)); y = [0, 1.35, 2.35, 3.35, 4.7, 5.7, 6.7]
    for yy, (n, c, x) in zip(y, rows):
        l = 0; assert set(x) <= {k for k, _, _ in comp}, x
        for k, _, col in comp:
            v = x.get(k, 0.)
            if v > 0: ax.barh(yy, v, .68, left=l, color=col, edgecolor='white', lw=.6); ax.text(l+v/2, yy, f'{v:.0f}', ha='center', va='center', fontsize=8.5, color='white' if k == 'ch4_dom_e' else INK); l += v
        ax.text(390, yy, f'{c:.1f}', va='center', fontsize=9.5, fontweight='bold')
    ax.text(390, -.85, 'Cost [million\nEUR per year]', fontsize=8.5, va='center', ha='left'); ax.set_yticks(y, [r[0] for r in rows]); ax.set_ylim(7.2, -1.2); ax.set_xlim(0, 380); ax.set_xlabel('RFNBO supplied from domestic production [TJ]'); ax.tick_params(axis='y', length=0); ax.grid(axis='x', color=GRID, lw=.6); ax.set_axisbelow(True)
    fig.legend(handles=[Patch(fc=c, label=l) for _, l, c in comp], loc='upper center', bbox_to_anchor=(.42, .0), ncol=2, fontsize=8.5); done(fig, 'Figure_S10.png')


# ---- Figure S5: CO2 sources
def figS5():
    src = o['src']; d = [('Biogas\nupgrading', src['biogas'], 50, DGREEN), ('Biomass\nCHP', src['chp'], 100, GREEN), ('Cement kiln', src['cement'], 90, '#8a8a8a'), ('Coal power plant', src['coal'], 80, '#4a4a4a')]; fig, ax = plt.subplots(figsize=(4.8, 3.2)); w = [.95, .95, 1.6, 2.1]; x = 0
    for (n, (c, v), c0, col), ww in zip(d, w):
        ax.bar(x+ww/2, c, ww, color=col, edgecolor='white', lw=1.5); ax.text(x+ww/2, c+6, f'{c:.0f}', ha='center', fontsize=9, fontweight='bold')
        if c0 < c-1: ax.plot([x+.02, x+ww-.02], [c0]*2, color='white', ls='--', lw=1.4)
        ax.text(x+ww/2, -8, f'{n}\n{v:,.0f} kt/yr', ha='center', va='top', fontsize=8); x += ww
    ax.bar(x+.6, o['info']['dac_ft'], 1.2, color='white', edgecolor=BLUE, hatch='////'); ax.text(x+.6, o['info']['dac_ft']+6, f"{o['info']['dac_ft']:.0f}–{o['info']['dac_meoh']:.0f}", ha='center', fontsize=9, fontweight='bold'); ax.text(x+.6, -8, 'Direct air\ncapture\n(unlimited)', ha='center', va='top', fontsize=8)
    ax.set(ylim=(0, 310), xlim=(-.05, x+1.3), ylabel='Levelised cost over 20 years [EUR/t CO$_2$]'); ax.set_xticks([]); ax.grid(axis='y', color=GRID, lw=.6); ax.set_axisbelow(True); done(fig, 'Figure_S5.png')


# ---- Supplementary figures
PN = dict(grey_h2='Grey hydrogen cost', hyb_days='Hydrogen storage days', store_cost='Hydrogen storage cost', ref_integr='Refinery integration', eta_meth='Methanation efficiency', ets2='ETS2 price', hyb_price='PPA price', gas_fossil='Fossil gas value', hyb_flh='Electrolyser full-load hours', el_capex='Electrolyser cost', r='Discount rate',
          exp_capex_f='Export-site technology cost', exp_bio='CO$_2$ cost at export site', expg_price='Export-site electricity (gas)', expg_flh='Export-site hours (gas)', eta_el='Electrolyser efficiency', fossil='Fossil fuel value', exp_price='Export-site electricity (liquids, H$_2$)', exp_r='Export-site WACC (liquids, H$_2$)', expg_r='Export-site WACC (gas)', add_liq='Import adder, liquids', add_gas='Import adder, gas', h2_trans='Hydrogen transport cost', c_chp='CO$_2$ cost, biomass CHP', v_biogas='CO$_2$ volume, biogas', c_biogas='CO$_2$ cost, biogas', gas_tariff='Gas grid tariff', meth_capex='Methanation cost', gas_station='CNG station cost', eta_meoh='Methanol efficiency')
def tornado(nm, fn, xl):
    t = o['tornado']; b = fn([o['LC']['cost'], o['LC-NI']['cost'], R]); ks = sorted(t, key=lambda k: -abs(fn(t[k][0])-fn(t[k][1])))[:10]; fig, ax = plt.subplots(figsize=(5.6, 3.6))
    for i, k in enumerate(ks):
        lo, hi = fn(t[k][0]), fn(t[k][1]); ax.barh(i, lo-b, .62, left=b, color=BLUE); ax.barh(i, hi-b, .62, left=b, color=ORANGE)
        a, c = sorted((lo, hi)); rg = max(abs(fn(t[q][j])-b) for q in ks for j in (0, 1)); ax.text(min(a, b)-.03*rg, i, f'{a:.1f}'.replace('-', '−'), ha='right', va='center', fontsize=8); ax.text(max(c, b)+.03*rg, i, f'{c:.1f}', ha='left', va='center', fontsize=8)
    ax.set_yticks(range(len(ks)), [PN.get(k, k) for k in ks]); ax.invert_yaxis(); ax.axvline(b, color=INK, lw=1); ax.margins(x=.12); ax.set_xlabel(f'{xl} (central {b:.1f})'); ax.grid(axis='x', color=GRID, lw=.6); ax.set_axisbelow(True); ax.tick_params(axis='y', length=0)
    fig.legend(handles=[Patch(fc=BLUE, label='Low end of the range'), Patch(fc=ORANGE, label='High end of the range')], loc='upper center', bbox_to_anchor=(.55, .0), ncol=2); done(fig, nm)
def figS1():
    q = sorted((int(k), v) for k, v in o['q_prob'].items() if int(k) <= 400); fig, ax = plt.subplots(figsize=(4.6, 3.1)); ax.plot(*zip(*q), color=BLUE, lw=2); ax.axvspan(130, 200, color='#f6e3da', lw=0); ax.text(151.5, .5, 'Literature\nprojections', fontsize=8.5, rotation=90, va='center', ha='left'); c = o['info']['exp_dsl']; ax.axvline(c, color=INK, ls='--', lw=1); ax.text(c+4, .93, f'Modelled production\ncost ({c:.0f})', fontsize=8.5, va='center'); ax.set(xlim=(150, 400), ylim=(0, 1.03), xlabel='Production cost of imported e-diesel [EUR/MWh]', ylabel='Probability that imported e-diesel is\ncheaper than domestic e-methane'); ax.grid(color=GRID, lw=.6); ax.set_axisbelow(True); done(fig, 'Figure_S1.png')
def figS4():
    p = {int(k): v for k, v in o['pool'].items() if int(k) <= 250}; x = sorted(p); fig, ax = plt.subplots(figsize=(4.6, 3.1)); ax.plot(x, [p[i]['LC'] for i in x], 'o-', color='#17365d', ms=4, label='LC (all imports)'); ax.plot(x, [p[i]['G1'] for i in x], 's--', color=ORANGE, ms=4, label='SV-G1 (no grid e-methane)'); ax.set(xlabel='Pooled ReFuelEU synthetic fuel at Ljubljana Airport [TJ]', ylabel='National compliance cost\n[million EUR per year]', ylim=(0, 16)); ax.legend(); ax.grid(color=GRID, lw=.6); ax.set_axisbelow(True); done(fig, 'Figure_S4.png')


# ---- Figure S6: effect on the diesel price compared with other price components
def figS6():
    e = json.load(open(EXPORT_DIR/'economics.json')); i = e['input']; vat = 1+i['vat']
    rows = [('RFNBO target, imports at production cost (LC)', e['LC']['ct_diesel'], DGREEN), ('RFNBO target, no imports (LC-NI)', e['LC-NI']['ct_diesel'], DGREEN), ('RFNBO target, scarcity, no plants (STE-N)', e['STE-N']['ct_diesel'], DGREEN), ('Full penalty, no RFNBOs supplied', e['Penalty']['ct_diesel'], ORANGE),
            ('Price adjustment in one week (2 June 2026)', 10.6, '#9a9a9a'), ('ETS2 at 45 EUR/t', e['ets2_ct']*vat, '#9a9a9a'), ('Excise duty (December 2026)', i['excise_diesel']*100*vat, '#9a9a9a')]
    y = np.array([0, 1, 2, 3, 4.5, 5.5, 6.5]); fig, ax = plt.subplots(figsize=(5.9, 2.9))
    ax.barh(y, [r[1] for r in rows], .64, color=[r[2] for r in rows])
    for yy, r in zip(y, rows): ax.text(r[1]+.5, yy, f'{r[1]:.1f}', va='center', fontsize=9, fontweight='bold')
    ax.set_yticks(y, [r[0] for r in rows]); ax.invert_yaxis(); ax.set(xlim=(0, 45), xlabel='Effect on the diesel pump price incl. VAT [euro cents per litre]'); ax.tick_params(axis='y', length=0); ax.spines['left'].set_visible(False); ax.grid(axis='x', color=GRID, lw=.6); ax.set_axisbelow(True)
    done(fig, 'Figure_S6.png')


# ---- Figure S7: timing of the investment decision and supply in the target year 2030
def figS7():
    ni, pen = o['LC-NI']['cost'], o['stress']['none-N|LC']['cost']; build = 3.
    rows = [('Decision in January 2027', 2027.), ('Decision in July 2027', 2027.5), ('Decision in January 2028', 2028.)]
    fig, ax = plt.subplots(figsize=(6.3, 2.75)); ax.axvspan(2030, 2031, color='#e9f1ea', zorder=0); ax.text(2030.5, -.78, 'Target year', ha='center', va='center', fontsize=8.5, color='#444444')
    for y, (n, t) in enumerate(rows):
        st = t+build; ax.barh(y, build, .42, left=t, color='#9a9a9a'); ax.barh(y, 2034-st, .42, left=st, color=DGREEN); sh = min(max(2031-st, 0), 1)
        ax.plot([t+1.5, t+3.5], [y+.34]*2, color=INK, lw=1); [ax.plot([v, v], [y+.27, y+.41], color=INK, lw=1) for v in (t+1.5, t+3.5)]
        ax.text(2034.65, y, f'{sh*100:.0f}%', ha='center', va='center', fontsize=9, fontweight='bold'); ax.text(2036.0, y, f'{sh*ni+(1-sh)*pen:.1f}', ha='center', va='center', fontsize=9, fontweight='bold')
    y = 3; ax.barh(y, 3, .42, left=2027, color='#dddddd'); ax.barh(y, 3, .42, left=2030, color='#9a9a9a'); ax.barh(y, 1, .42, left=2033, color=DGREEN); ax.plot([2029, 2031], [y+.34]*2, color=INK, lw=1); [ax.plot([v, v], [y+.27, y+.41], color=INK, lw=1) for v in (2029, 2031)]
    ax.text(2034.65, y, '0%', ha='center', va='center', fontsize=9, fontweight='bold'); ax.text(2036.0, y, f'{pen:.1f}', ha='center', va='center', fontsize=9, fontweight='bold')
    for yy in range(3): pass
    ax.text(2034.65, -.78, 'Share of\n2030', ha='center', va='center', fontsize=8.5); ax.text(2036.0, -.78, 'Cost [million\nEUR per year]', ha='center', va='center', fontsize=8.5)
    ax.set_yticks(range(4), [r[0] for r in rows]+['New project started in 2027']); ax.set_ylim(3.6, -1.15); ax.set_xlim(2027, 2034.05); ax.set_xticks(range(2027, 2035)); ax.tick_params(axis='y', length=0); ax.spines['left'].set_visible(False)
    fig.legend(handles=[Patch(fc='#dddddd', label='Development before the decision (3 years)'), Patch(fc='#9a9a9a', label='Construction (3 years)'), Patch(fc=DGREEN, label='Operation'), Line2D([], [], color=INK, lw=1, marker='|', ms=5, label='Range from the literature')], loc='upper center', bbox_to_anchor=(.5, .02), ncol=2, fontsize=8.5)
    done(fig, 'Figure_S7.png')


def main():
    figAv(); fig3(); fig4(); fig5(); figS1(); figS4(); figS5(); figS6(); figS7(); figS8(); figS9(); figS10()
    tornado('Figure_S2.png', lambda v: v[1]-v[2], 'Refinery-access premium without imports [million EUR per year]'); tornado('Figure_S3.png', lambda v: v[0], 'Cost of case LC [million EUR per year]')


if __name__ == '__main__': main()
