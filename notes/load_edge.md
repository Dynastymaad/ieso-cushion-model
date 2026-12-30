# Load forecasts at the DA bid deadline (D-1 08:00 MT)

Sample 2025-05-03 → 2026-12-30. Actual = IESO Ontario Demand. `lf_adq2` = the demand forecast in IESO Adequacy2 issued D-1 before 09:00 EST — the number the DA clears on.

## All available hours per source

        source  hours   MAE  bias(fc-act)
       lf_adq2  14545 408.0         212.0
    lf_dynasty  10970 362.0         -15.0
 lf_dynasty ml    137 729.0         699.0
       lf_ieso  14315 446.0         184.0
lf_meteologica   2760 236.0         104.0
      lf_tesla  14544 349.0         -16.0

## Common sample (hours where IESO, Adequacy2 and Tesla all exist)

  source  hours   MAE  bias
 lf_adq2  14314 410.0 215.0
 lf_ieso  14314 445.0 184.0
lf_tesla  14314 349.0 -15.0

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
2026-12    369.0    367.0     320.0

## The edge: does a vendor disagreeing with IESO predict IESO's miss?

        source  hours  corr(src-IESO, act-IESO)  sign hit when |gap|>300  n |gap|>300  slope
    lf_dynasty  10970                     0.517                    0.787         4890  0.646
 lf_dynasty ml    137                     0.142                    0.423           97  0.102
       lf_ieso  14315                     0.099                    0.600         2803  0.142
lf_meteologica   2760                     0.727                    0.879          829  0.893
      lf_tesla  14544                     0.583                    0.809         7700  0.648

## Bias-corrected / blended (trailing 28-day bias per HE, lagged 2 days)

       source  hours   MAE  bias
  lf_tesla_bc  14280 353.0   3.0
lf_dynasty_bc  10403 349.0  -3.0
   lf_ieso_bc  14051 420.0 -16.0
   lf_tes_dyn  10970 332.0 -19.0