# RFNBO compliance model v9.7

Least-cost RFNBO supply for the RED III 1 pp sub-target in a Member State without a refinery (Slovenia, 2030). It covers the 16 simulation cases, 6 stress tests, 19 sensitivity variants and the Monte Carlo simulation of Section 2.5.

Files
- `rfnbo_model.py`: parameters, regulatory accounting, route costs, linear programme, reference cases R and R-N, PERT sampling, case definitions
- `run_all.py`: recalculates everything after a changed input and puts all outputs in the folder `export`; about 1 to 4 minutes
- `run_cases.py`: runs everything and writes `results.json` and `components.json` to `export`; starts `monte_carlo.py`
- `monte_carlo.py`: Monte Carlo simulation on all processor cores, writes `mc_draws.npz` to `export`; about 1 to 4 minutes
- `figures.py`: Figures 3-5 and S1-S10 as numbered in draft 4_12, plus the aviation figure that is no longer in the article
- `economics.py`: effect on fuel prices and comparison with GDP (Section 3.7); reads `results.json`, writes `economics.json`; run it before `figures.py`
- `export_excel.py`: writes the results workbook `RFNBO_results.xlsx`
- `export_tables.py`: writes the result tables with the layout and rounding of the manuscript, `Article_tables.xlsx`, and Tables 2 and 3 as Word files for copying, `Table_2.docx` and `Table_3.docx`
- `regression_test.py`: reproduces the values of manuscript draft 4 with the former grey hydrogen price of 3.76 EUR/kg

All outputs, including the raw results (`.json`, `.npz`), are written to the folder `export`.

Run: `pip install numpy scipy matplotlib openpyxl`, then `python run_all.py`, or step by step `python run_cases.py`, `python economics.py`, `python figures.py`, `python regression_test.py`, `python export_excel.py`, `python export_tables.py`.

Changing an input (example: electricity price for e-methane from Iberia)
1. In `rfnbo_model.py`, change `price=42.` in `EXPORT_GAS`.
2. Run `python run_all.py`.
3. Take the outputs from `export`: figures (numbered as in the manuscript), `Article_tables.xlsx` (result tables as in the manuscript, changed cells in yellow), `RFNBO_results.xlsx` (all results) and `changes.csv` (each reported value before and after). The export of the run before is kept in `export_previous`.
4. Update the numbers in the Word text from `changes.csv`. Figures 1-2 and Tables S4, S5, S6, S8 and S13 are not exported. Tables S4-S6 contain inputs, and Table S8 contains the plant sizes of case LC-NI (see `RFNBO_results.xlsx`), so check them if you change these inputs.

Notes
- The model was rebuilt from the project workbook v4 and the documented changes of v5-v8, because the earlier code was not stored in the project.
- Monte Carlo: 3,000 draws, 53 independent PERT parameters, seed 20261119. Export-site technology costs are linked to the sampled domestic costs.
- Existing gas vehicles are supplied before new CNG trucks are bought. This explains differences of up to 0.1 million EUR per year from draft 4.
- Case R-N (added in v9.1): the refinery buys trucked hydrogen because its own electrolyser is not built by 2030. It is the reference for the stress tests without domestic plants.
- Variant SV-S1 (added in v9.2): methanation runs like the liquid syntheses, at 7,000 h with 7 days of hydrogen storage (export site 8,000 h, 3 days).
- Trucked hydrogen receives the same mark-up as other imports in ST25 and ST50 and is doubled in STE.

Changes after v9.7 (30 December 2026)
- E-methane from Iberia: electricity 42 EUR/MWh (Monte Carlo range 35-50) and 4,800 full-load hours.
- Figure 3 and Table 2 also show the additional cost of vehicles (hydrogen trucks and new CNG trucks). It is not part of the net fuel-supply cost and does not affect the least-cost portfolios. The Monte Carlo percentiles in Figure 3 include it (`pav_` in `results.json`), those in Table 2 do not.
- Table 3 includes the additional vehicle cost in the optimisation (`veh` in `results.json`). The portfolios are the same as without it. The other tables and Figures 4 and 5 still use the fuel-supply cost.

- Imported hydrogen is calculated from electricity, electrolyser and storage at the export site of the liquid fuels (MENA), plus 3.5 EUR/kg for shipping with reconversion (`h2_trans`, Monte Carlo range 2-5; Agora Industry, Hydrogen import options for Germany, 2023) and 1.2 EUR/kg for delivery by tube trailer. This gives 8.07 EUR/kg instead of the former fixed input of 8 EUR/kg. The price also applies to case R-N. `h2_imp=8.` restores the fixed price (used in `regression_test.py`). The category "Purchased hydrogen" is no longer needed in Figure 3.

Changes in v9.7 (28 December 2026)
- New definition of the refinery-access premium: least cost without the refinery route minus least cost with it as an additional option (`premium` in `rfnbo_model.py`). It cannot be negative. Before, it was the cost difference to case R. With all imports it is 1.0 instead of 0.6 million EUR per year; without imports it stays 10.3.
- The integration cost of the refinery (1 million EUR per year for the full requirement) is proportional to the hydrogen used in the refinery. If it were a fixed cost, the premium with all imports would be about 0.6.
- The Monte Carlo simulation is now in `monte_carlo.py` and uses all processor cores.
- Figures and tables renumbered as in draft 4_12. All costs of the cases, variants and stress tests are unchanged.

Changes in v9.6 (28 December 2026)
- `run_all.py` collects all outputs in the folder `export`; new `export_tables.py`. No result changed.

Changes in v9.5 (28 December 2026)
- The most likely values of the Monte Carlo distributions now follow the central inputs, so an input is changed in one place only. A central value outside its range stops the run.
- New `run_all.py`. No result changed.

Changes in v9.4 (28 December 2026)
- Pooled ReFuelEU volumes (variant SV-A3) now also lower the cost of case R.
- D-MeOH and I-MeOH: the cost of the full requirement is calculated without the blending limit instead of scaled up from 145 TJ. This includes the costlier CO2 from biomass CHP.
- New runs: SV-C1 and SV-S1 with the vehicle premium in the objective, 7, 3 and 0 days of hydrogen storage in case R, no stranded capture cost, Monte Carlo premium LC - R-N without a multiplier, and the methanol room in petrol.
- Main figures renumbered as in draft 4_7 (former Figures 5-9 are now 4-8). Figure S5 shows the full range of the DAC cost.
- Draft 4_10: sensitivity results moved to Section 3.6. Former Figure 7 is split into Figures 5 (single routes compared with R) and 6 (least-cost cases, R, R-N and premium); former Figures 8, 5 and 6 are now 7, 8 and 9; Figure 4 shows case R-N as well. No model result changed.
- SV-D1: the multiplier adjustment of the scenario with existing measures is now derived from Table 84 of the NECP (60 ktoe of electricity in transport, 40.8% renewable electricity, 114 ktoe of biofuels counted twice). It is 6,979 TJ instead of the former fixed value of 1,826 TJ and reproduces the 13% renewable share in transport stated in the NECP.
- LC, LC-NI, R, R-N, the stress tests and all variants except SV-A3 and SV-D1 are unchanged.
