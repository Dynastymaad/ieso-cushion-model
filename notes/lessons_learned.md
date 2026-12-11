
# Lessons learned (desk notes, kept by Claude with the trader)

## 2026-12-10 (Thu): morning ramp spike + late-evening squeeze (East)

### Morning ramp (HE7-9): missed long
- East RT-DA: HE7 +$19.4, HE8 +$125.7 (5-min peak $408 at 07:25-07:35 EST), HE9 +$9.1. Province-wide (West $395), not congestion.
- Why: load beat IESO (HE8 18,247 vs 17,702 at the bid, +545; HE9 +479); wind short (HE7 539 vs 853); Portlands G1+G2 derated ~200 MW from HE7.
  Hydro carried the ramp (+1,100 MW HE5-7); ran out of fast ramp in the steepest 30 minutes.
- At the bid: Meteologica load +401 over IESO, Meteologica wind 244 under IESO, gas use ~73-77% on a rising gas ramp.
  Model: HE7 C (conflict: Tesla had load ~450 under IESO in HE6-7, wrong that day), HE8 N + range screen (paper long, P90 +$42), HE9 A long.
- Evidence so far (tested Dec 10): the exact combo (vendor load 200+ over IESO + Meteologica wind 200+ under + gas use 75%+) had only 4-10 hits
  in HE7-9 since Mar 2026, none spiked before Dec 10. Longer history with the weather-model low: spikes 14% ($50+) / 11% ($100+) vs 5% / 2%,
  but 3 hours in 4 still settled under DA. RULE FOR NOW: when it fires, DO NOT SHORT HE7-9; a small long is a judgement call, not tested as an edge.
  Re-test once ~30 hits exist.

### Late evening HE20-24: shorts hurt
- East RT-DA: HE20 -$2.8, HE21 +$23.4, HE22 +$44.1 (peak $234), HE23 +$8.8, HE24 +$19.8.
- Model at the bid: HE16-20 A shorts (HE18 sized to 85 MW; those won: HE18 -$10.3, HE19 -$20.7, HE20 -$2.8);
  HE21-23 range screen (paper LONG), HE24 B long. Shorting HE21-24 went against the model.
- Why: wind collapsed after the peak and stayed short (HE17-24 actual 250-520 MW, 135-320 under IESO and 90-190 under Meteologica);
  Bruce A G2 derated ~170 MW from HE19; batteries ran out (storage output 587 HE21 -> 239 -> 53 -> 0; Napanee BESS unavailable from HE20);
  hydro stepped down after the peak (5,730 HE20 -> 4,217 HE24); HE21 load +212 over IESO.
- Evidence (tested Dec 11, Sep 2025-Dec 9): after a tight evening at the bid (HE17-20 gas use 75%+ or wind <=800 MW), HE22-24 settle above DA
  44% of hours (vs ~31% normally), $50+ spikes double (10% vs 5%). B longs in HE22-24 on those days: 143 h, +$13.5 avg, +$1.9 typical,
  56% RT>DA, +$3.6 without the best 5 days, 12 of 14 months up (candidate rule, NOT yet tested at size). HE21 still leans short (typical -$12.8).
  RULE FOR NOW: after a tight evening, do not short HE22-24 against a range-screen / long-lean read.
