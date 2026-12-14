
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

## 2026-12-11 (Fri): "gas ramp into falling wind" longs failed (East)
- East RT-DA: morning HE7 -1.1, HE8 -11.4, HE9 -11.8; range-screen hours HE8-16 avg about -$5.6 (paper longs lost);
  A longs HE17 -3.9, HE18 -17.8, HE22 -5.2, HE23 -18.6; B longs HE19-21 (skipped) -3.4 / 0.0 / -5.0. A short HE7 won small.
- The long story DID happen (load and wind moved the long way), but it was absorbed:
  * Morning: load came in far UNDER IESO (HE7 -1,050, HE8 -470). Both vendors had flagged it at the bid (Tesla -640, Meteologica -440 to -500 in HE6-7).
    Tested: when both vendors are 250+ under IESO in HE6-7, load comes in under 97% of the time. Do not go long against that.
  * Midday: load +400-670 over IESO and exports +500-700 over plan, yet RT $36-51 under DA. Gas ran ~6,000 MW of ~10,000 (about 60% use,
    ~4,000 MW spare): flat part of the curve. DA cleared $5-9 above our own DA forecast; the market was net long 300-550 MW of virtuals.
    RT settled near our DA forecast, not near DA.
  * Evening: wind 160-420 under IESO and load 300-590 over, but exports fell 700-870 MW under plan in HE22-24 (Michigan exports cut to ~60 MW),
    Bruce A G2 came back (+180 MW from HE18), batteries 300-390 MW HE18-21, hydro 5,800 at the peak. Gas peaked at 6,484 MW (~65% use).
- Contrast with Dec 10: there gas use at the bid was 73-77%+ on a rising ramp, batteries ran out after the peak, no intertie relief.
- Tested (A longs, Sep 2025-Dec 10): when DA clears $10+ over our DA forecast, A longs win only 39% (typical -$11.6) but still average +$6.7 via
  20% spikes; when DA clears under our forecast they win 55-57% (+$16 to +$24 avg). Price caps on A longs did NOT make more money
  (6-7 of 16 months better) -> no cap rule; just know a rich DA means the long lives on spikes.
- Checks before taking longs on a "tight" story: (1) gas spare at the peak (>3,000 MW = room), (2) export flexibility (Michigan / NY can drop),
  (3) batteries + hydro left for the hours you are long, (4) both vendors' load direction in the morning.

## 2026-12-12 (Sat): deep surplus, RT drifting to the $20s (East, through HE13)
- RT-DA: HE1 -11.4, HE8 -9.7, HE9 -7.5, HE10 -5.1, HE11 -8.4, HE12 -12.1, HE13 about -12.6 (RT $21-27 midday).
- Model at the bid: A longs HE8-9 were weak (read +2.6 / +0.6, carried by vendor-load card points); HE10-14 conflict; evening negative reads.
- Why soft: gas need at the bid only ~3,000-4,000 MW of ~9,700 available (35-45% use); actual gas ~3,800-4,000 MW midday.
  Hydro had ~1,600-3,000 MW of room, nuclear 7,520, wind ramping 1,500 -> 3,000 by HE12 (3,300-4,000 forecast for the evening).
  Even with wind 220-330 MW SHORT of IESO in HE8-11 it did not matter: at ~40% gas use a 300 MW miss is worth pennies.
  Vendors had load 450-800 MW over IESO midday; only a small part arrived (normally ~1/3 of a vendor gap arrives, all days of the week).
  Exports came in 500-650 MW under plan at HE11-12 -> more surplus left inside Ontario. DA cleared $5-6 above our DA forecast at HE12-13.
- Lesson: on deep-surplus days (gas use at the bid under ~45%, wind rising) a long needs a spike that the system cannot produce.
  Earlier test: valley A longs with gas use under 50% have been weak since Aug 2026 (33 h, about -$3). Weak A longs (read near the
  threshold, driven by vendor card points) on these days deserve the least size.
