# Load forecasts at the DA bid deadline (D-1 08:00 MT)

Sample 2025-05-03 → 2026-12-04. Actual = IESO Ontario Demand. `lf_adq2` = the demand forecast in IESO Adequacy2 issued D-1 before 09:00 EST — the number the DA clears on.

## All available hours per source

        source  hours   MAE  bias(fc-act)
       lf_adq2  13921 409.0         214.0
    lf_dynasty  10514 365.0         -16.0
 lf_dynasty ml     85 541.0         501.0
       lf_ieso  13691 448.0         185.0
lf_meteologica   2136 227.0          79.0
      lf_tesla  13920 350.0         -20.0

## Common sample (hours where IESO, Adequacy2 and Tesla all exist)

  source  hours   MAE  bias
 lf_adq2  13690 411.0 217.0
 lf_ieso  13690 448.0 185.0
lf_tesla  13690 350.0 -19.0

## Monthly MAE, common sample

         lf_adq2  lf_ieso  lf_tesla
month                              
2025-05    284.0    671.0     217.0
2025-06    497.0    551.0     404.0
2025-07    680.0    771.0     442.0
2025-08    565.0    721.0     337.0
2025-09    367.0    422.0     266.0
2025-10    298.0    303.0     256.0
2025-11    278.0    292.0     474.0
2025-12    386.0    363.0     313.0
2026-01    412.0    417.0     354.0
2026-02    314.0    309.0     328.0
2026-03    403.0    402.0     438.0
2026-04    411.0    364.0     410.0
2026-05    360.0    371.0     321.0
2026-06    372.0    376.0     295.0
2026-07    790.0    762.0     495.0
2026-08    471.0    523.0     357.0
2026-09    347.0    334.0     371.0
2026-10    274.0    268.0     267.0
2026-11    281.0    281.0     295.0
2026-12    226.0    226.0     271.0

## The edge: does a vendor disagreeing with IESO predict IESO's miss?

        source  hours  corr(src-IESO, act-IESO)  sign hit when |gap|>300  n |gap|>300  slope
    lf_dynasty  10514                     0.512                    0.789         4728  0.641
 lf_dynasty ml     85                     0.409                    0.596           52  0.238
       lf_ieso  13691                     0.101                    0.600         2803  0.141
lf_meteologica   2136                     0.669                    0.886          616  0.807
      lf_tesla  13920                     0.588                    0.809         7449  0.653

## Bias-corrected / blended (trailing 28-day bias per HE, lagged 2 days)

       source  hours   MAE  bias
  lf_tesla_bc  13656 353.0  -1.0
lf_dynasty_bc   9947 352.0  -5.0
   lf_ieso_bc  13427 422.0 -26.0
   lf_tes_dyn  10514 335.0 -19.0