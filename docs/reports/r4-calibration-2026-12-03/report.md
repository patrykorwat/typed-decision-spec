# R4 Calibration Report — run_r3-2026-12-03

Run date: 2026-12-03 (CLI-pinned; no clock in metric code paths)
Headline floor: 30 decided units PER PRINTED GROUP (contract x split, calibration and test separately) — a below-floor group loses its risk row and reliability table loudly, D-R4-11

## Procedural note (frozen before held-out)

- Procedural note (D-R4-2 / design section 0): the thresholds in the config were selected on the calibration split ONLY — the selection API structurally refuses non-calibration records — and the config artifact was frozen and hash-pinned before this held-out evaluation pass. The engine confidences were captured with no threshold involved (the engine never sees tau; the capture pipeline records the raw normalized response verbatim), so applying a later-chosen tau to the committed test-split records is a held-out EVALUATION pass, not a re-capture: post-hoc gating cannot influence the gated numbers.
- Exchangeability is the load-bearing assumption of every certified row: the fixed-sequence guarantee holds under unit-level exchangeability of calibration units. Dataset cases cluster by source (at most 3 cases per cluster), so exchangeability is claimed at case level at best; each certified config row carries the guarantee note inline (P3-2).
- Sample-size caveat (R2 discipline, D-R3-11 headline N=1): all numbers describe this run of this engine revision; calibration splits hold 60-80 units per contract and test splits 100-200; no cross-revision claim is made. CP intervals cover proportions only; ECE/NLL/regret are printed with their denominators, without fabricated intervals.
- Selective-risk framing: the risk-coverage trade-off follows the selective-classification literature (Chow 1970; El-Yaniv & Wiener 2010; Geifman & El-Yaniv 2017) — abstention alone is not success; the trade-off is the result (#46 scope).

## Pins (config artifact + provenance)

- config: `conformance/eval_r4/calibration_config.json` version 'r4-config-v1', sha256=e9ca2553786b8ddbe5fab1301a966ad5c541094f44f86b58f0ffa055bf3ca6b6 (the report embeds the hash, not a copy, D-R4-11)
- selection rules: fixed-sequence-smallest-certified, empirical-plug-in, carried-pinned; r*=1/20, delta=1/10, grid 0..100 step 1, order: descending tau
- engine: provider='typesafe' model='jev-latest' requested revision='jev-1.14.0'
- calibration_version: 'c156286b19a7efdcbe550e52d060a26712a3813ac1f79177412b14c393069964' (the engine's own pin; orthogonal to the tau selection, design section 0)
- dataset_sha256: a53b0ba939489000434f0e4868f7649326566282960837ca0374600a08b799fe (cross-checked against the frozen manifest at report build — drift refuses)
- records joined: 600 (completeness asserted against the run manifest — a partial run refuses)

## Selected operating points (from the frozen config)

- noul: tau=0 loopIdx=0 rule_id='empirical-plug-in' certified=False carried_pinned=False calibration n_decided=80 k_errors=0
- act: tau=0 loopIdx=0 rule_id='empirical-plug-in' certified=False carried_pinned=False calibration n_decided=60 k_errors=0
- tool: tau=0 loopIdx=0 rule_id='fixed-sequence-smallest-certified' certified=True carried_pinned=False calibration n_decided=60 k_errors=0
      guarantee: holds under unit-level exchangeability of calibration units (P3-2, inline on every certified row)
- score: NOT SELECTABLE — no calibration units in source run (D-R4-7; no tau anywhere in this report)

## Per-contract held-out evaluation

### noul
- noul: tau=0 loopIdx=0 rule_id='empirical-plug-in' certified=False carried_pinned=False calibration n_decided=80 k_errors=0
  - held-out (test) — held-out headline (D-R4-6):
  - counts: n=200 decided=200 abstained=0 invalid=0 loop_gated_abstained=0 (D-R4-9 loop mirror: a wrong-loop unit abstains at ANY tau)
  - coverage (decided/total): 200/200 = 1.0000
  - selective risk (errors/decided): 0/200 = 0.0000  CP95% [0.000000000000000, 0.018275340355137] (two-sided Clopper-Pearson, exact-rational bisection to the pinned 1e-15, rendered at 15 decimals (D-R4-6a: endpoints are irrational — the tail comparisons are exact, the rendering is pinned))
  - reliability metrics over DECIDED units only at the chosen tau (conditioning: conf >= tau AND loop agreement, D-R4-6c):
      - ECE (scheme=noul5, exact integer arithmetic): 19247/200 = 96.2350 over N=200
        bins [lo,hi) with the FINAL edge inclusive — n / correct / mean_conf:
          [50,60):  n=1  correct=1  mean_conf=59/1 = 59.0000
          [70,80):  n=2  correct=2  mean_conf=149/2 = 74.5000
          [80,90):  n=2  correct=2  mean_conf=177/2 = 88.5000
          [90,100):  n=195  correct=195  mean_conf=19062/195 = 97.7538
      - NLL (only over p(gold) > 0, zero-policy WITHOUT clamps, D-R3-4): mean 0.0291 over n=200; zero-probability-on-gold hard failures: 0 (counted separately)
      - Brier (exact, D-R3-5): 9550/2000000 = 0.0048 (sum_k (p_k - 100*y_k)^2 / (10000*N))
  - calibration — tuning inputs, not evidence (D-R3-10/D-R4-2):
  - counts: n=80 decided=80 abstained=0 invalid=0 loop_gated_abstained=0 (D-R4-9 loop mirror: a wrong-loop unit abstains at ANY tau)
  - coverage (decided/total): 80/80 = 1.0000
  - selective risk (errors/decided): 0/80 = 0.0000  CP95% [0.000000000000000, 0.045064035067692] (two-sided Clopper-Pearson, exact-rational bisection to the pinned 1e-15, rendered at 15 decimals (D-R4-6a: endpoints are irrational — the tail comparisons are exact, the rendering is pinned))
  - reliability metrics over DECIDED units only at the chosen tau (conditioning: conf >= tau AND loop agreement, D-R4-6c):
      - ECE (scheme=noul5, exact integer arithmetic): 7727/80 = 96.5875 over N=80
        bins [lo,hi) with the FINAL edge inclusive — n / correct / mean_conf:
          [70,80):  n=1  correct=1  mean_conf=70/1 = 70.0000
          [90,100):  n=79  correct=79  mean_conf=7737/79 = 97.9367
      - NLL (only over p(gold) > 0, zero-policy WITHOUT clamps, D-R3-4): mean 0.0251 over n=80; zero-probability-on-gold hard failures: 0 (counted separately)
      - Brier (exact, D-R3-5): 2722/800000 = 0.0034 (sum_k (p_k - 100*y_k)^2 / (10000*N))
  - wrong-loop incidence (D-R4-9; fraction of units whose response loop index != config loopIdx — gated down purely by loop binding at ANY tau):
      - test: 0/200 = 0.0000 over readable=200 (mismatched=0, unobservable=0)
      - calibration: 0/80 = 0.0000 over readable=80 (mismatched=0, unobservable=0)
  - risk-coverage curve over the full grid on the TEST split (post-hoc description of the test-split frontier — NOT a selection input (selecting on it would be test-set tuning; the pre-registered rule is D-R4-4 on calibration only)); chosen point tau=0 marked with '*':
        tau  n_decided/n_total  coverage  risk
    *  0   200/200     1.0000    0.0000
       1   200/200     1.0000    0.0000
       2   200/200     1.0000    0.0000
       3   200/200     1.0000    0.0000
       4   200/200     1.0000    0.0000
       5   200/200     1.0000    0.0000
       6   200/200     1.0000    0.0000
       7   200/200     1.0000    0.0000
       8   200/200     1.0000    0.0000
       9   200/200     1.0000    0.0000
      10   200/200     1.0000    0.0000
      11   200/200     1.0000    0.0000
      12   200/200     1.0000    0.0000
      13   200/200     1.0000    0.0000
      14   200/200     1.0000    0.0000
      15   200/200     1.0000    0.0000
      16   200/200     1.0000    0.0000
      17   200/200     1.0000    0.0000
      18   200/200     1.0000    0.0000
      19   200/200     1.0000    0.0000
      20   200/200     1.0000    0.0000
      21   200/200     1.0000    0.0000
      22   200/200     1.0000    0.0000
      23   200/200     1.0000    0.0000
      24   200/200     1.0000    0.0000
      25   200/200     1.0000    0.0000
      26   200/200     1.0000    0.0000
      27   200/200     1.0000    0.0000
      28   200/200     1.0000    0.0000
      29   200/200     1.0000    0.0000
      30   200/200     1.0000    0.0000
      31   200/200     1.0000    0.0000
      32   200/200     1.0000    0.0000
      33   200/200     1.0000    0.0000
      34   200/200     1.0000    0.0000
      35   200/200     1.0000    0.0000
      36   200/200     1.0000    0.0000
      37   200/200     1.0000    0.0000
      38   200/200     1.0000    0.0000
      39   200/200     1.0000    0.0000
      40   200/200     1.0000    0.0000
      41   200/200     1.0000    0.0000
      42   200/200     1.0000    0.0000
      43   200/200     1.0000    0.0000
      44   200/200     1.0000    0.0000
      45   200/200     1.0000    0.0000
      46   200/200     1.0000    0.0000
      47   200/200     1.0000    0.0000
      48   200/200     1.0000    0.0000
      49   200/200     1.0000    0.0000
      50   200/200     1.0000    0.0000
      51   200/200     1.0000    0.0000
      52   200/200     1.0000    0.0000
      53   200/200     1.0000    0.0000
      54   200/200     1.0000    0.0000
      55   200/200     1.0000    0.0000
      56   200/200     1.0000    0.0000
      57   200/200     1.0000    0.0000
      58   200/200     1.0000    0.0000
      59   200/200     1.0000    0.0000
      60   199/200     0.9950    0.0000
      61   199/200     0.9950    0.0000
      62   199/200     0.9950    0.0000
      63   199/200     0.9950    0.0000
      64   199/200     0.9950    0.0000
      65   199/200     0.9950    0.0000
      66   199/200     0.9950    0.0000
      67   199/200     0.9950    0.0000
      68   199/200     0.9950    0.0000
      69   199/200     0.9950    0.0000
      70   199/200     0.9950    0.0000
      71   199/200     0.9950    0.0000
      72   199/200     0.9950    0.0000
      73   198/200     0.9900    0.0000
      74   198/200     0.9900    0.0000
      75   198/200     0.9900    0.0000
      76   198/200     0.9900    0.0000
      77   198/200     0.9900    0.0000
      78   197/200     0.9850    0.0000
      79   197/200     0.9850    0.0000
      80   197/200     0.9850    0.0000
      81   197/200     0.9850    0.0000
      82   197/200     0.9850    0.0000
      83   197/200     0.9850    0.0000
      84   197/200     0.9850    0.0000
      85   197/200     0.9850    0.0000
      86   197/200     0.9850    0.0000
      87   197/200     0.9850    0.0000
      88   197/200     0.9850    0.0000
      89   196/200     0.9800    0.0000
      90   195/200     0.9750    0.0000
      91   194/200     0.9700    0.0000
      92   193/200     0.9650    0.0000
      93   191/200     0.9550    0.0000
      94   189/200     0.9450    0.0000
      95   185/200     0.9250    0.0000
      96   174/200     0.8700    0.0000
      97   165/200     0.8250    0.0000
      98   138/200     0.6900    0.0000
      99    83/200     0.4150    0.0000
     100     0/200     0.0000       n/a

### act
- act: tau=0 loopIdx=0 rule_id='empirical-plug-in' certified=False carried_pinned=False calibration n_decided=60 k_errors=0
  - held-out (test) — held-out headline (D-R4-6):
  - counts: n=100 decided=100 abstained=0 invalid=0 loop_gated_abstained=0 (D-R4-9 loop mirror: a wrong-loop unit abstains at ANY tau)
  - coverage (decided/total): 100/100 = 1.0000
  - selective risk (errors/decided): 0/100 = 0.0000  CP95% [0.000000000000000, 0.036216692645177] (two-sided Clopper-Pearson, exact-rational bisection to the pinned 1e-15, rendered at 15 decimals (D-R4-6a: endpoints are irrational — the tail comparisons are exact, the rendering is pinned))
  - reliability metrics over DECIDED units only at the chosen tau (conditioning: conf >= tau AND loop agreement, D-R4-6c):
      - selection_accuracy 100/100 = 1.0000
      - cost_regret (exactCostNum basis, D-R3-6): sum_exact_num=0 hundredths over n=100 decided; mean 0/100 = 0.0000 (= 0.0000 on the /100 display scale)
  - calibration — tuning inputs, not evidence (D-R3-10/D-R4-2):
  - counts: n=60 decided=60 abstained=0 invalid=0 loop_gated_abstained=0 (D-R4-9 loop mirror: a wrong-loop unit abstains at ANY tau)
  - coverage (decided/total): 60/60 = 1.0000
  - selective risk (errors/decided): 0/60 = 0.0000  CP95% [0.000000000000000, 0.059629492286167] (two-sided Clopper-Pearson, exact-rational bisection to the pinned 1e-15, rendered at 15 decimals (D-R4-6a: endpoints are irrational — the tail comparisons are exact, the rendering is pinned))
  - reliability metrics over DECIDED units only at the chosen tau (conditioning: conf >= tau AND loop agreement, D-R4-6c):
      - selection_accuracy 60/60 = 1.0000
      - cost_regret (exactCostNum basis, D-R3-6): sum_exact_num=0 hundredths over n=60 decided; mean 0/60 = 0.0000 (= 0.0000 on the /100 display scale)
  - wrong-loop incidence (D-R4-9; fraction of units whose response loop index != config loopIdx — gated down purely by loop binding at ANY tau):
      - test: 0/100 = 0.0000 over readable=100 (mismatched=0, unobservable=0)
      - calibration: 0/60 = 0.0000 over readable=60 (mismatched=0, unobservable=0)
  - risk-coverage curve over the full grid on the TEST split (post-hoc description of the test-split frontier — NOT a selection input (selecting on it would be test-set tuning; the pre-registered rule is D-R4-4 on calibration only)); chosen point tau=0 marked with '*':
        tau  n_decided/n_total  coverage  risk
    *  0   100/100     1.0000    0.0000
       1   100/100     1.0000    0.0000
       2   100/100     1.0000    0.0000
       3   100/100     1.0000    0.0000
       4   100/100     1.0000    0.0000
       5   100/100     1.0000    0.0000
       6   100/100     1.0000    0.0000
       7   100/100     1.0000    0.0000
       8   100/100     1.0000    0.0000
       9   100/100     1.0000    0.0000
      10   100/100     1.0000    0.0000
      11   100/100     1.0000    0.0000
      12   100/100     1.0000    0.0000
      13   100/100     1.0000    0.0000
      14   100/100     1.0000    0.0000
      15   100/100     1.0000    0.0000
      16   100/100     1.0000    0.0000
      17   100/100     1.0000    0.0000
      18   100/100     1.0000    0.0000
      19   100/100     1.0000    0.0000
      20   100/100     1.0000    0.0000
      21   100/100     1.0000    0.0000
      22   100/100     1.0000    0.0000
      23   100/100     1.0000    0.0000
      24   100/100     1.0000    0.0000
      25   100/100     1.0000    0.0000
      26   100/100     1.0000    0.0000
      27   100/100     1.0000    0.0000
      28   100/100     1.0000    0.0000
      29   100/100     1.0000    0.0000
      30   100/100     1.0000    0.0000
      31   100/100     1.0000    0.0000
      32   100/100     1.0000    0.0000
      33   100/100     1.0000    0.0000
      34   100/100     1.0000    0.0000
      35   100/100     1.0000    0.0000
      36   100/100     1.0000    0.0000
      37   100/100     1.0000    0.0000
      38   100/100     1.0000    0.0000
      39   100/100     1.0000    0.0000
      40   100/100     1.0000    0.0000
      41   100/100     1.0000    0.0000
      42   100/100     1.0000    0.0000
      43   100/100     1.0000    0.0000
      44   100/100     1.0000    0.0000
      45   100/100     1.0000    0.0000
      46   100/100     1.0000    0.0000
      47   100/100     1.0000    0.0000
      48   100/100     1.0000    0.0000
      49   100/100     1.0000    0.0000
      50   100/100     1.0000    0.0000
      51   100/100     1.0000    0.0000
      52    99/100     0.9900    0.0000
      53    98/100     0.9800    0.0000
      54    97/100     0.9700    0.0000
      55    96/100     0.9600    0.0000
      56    96/100     0.9600    0.0000
      57    96/100     0.9600    0.0000
      58    96/100     0.9600    0.0000
      59    95/100     0.9500    0.0000
      60    95/100     0.9500    0.0000
      61    95/100     0.9500    0.0000
      62    95/100     0.9500    0.0000
      63    93/100     0.9300    0.0000
      64    93/100     0.9300    0.0000
      65    93/100     0.9300    0.0000
      66    93/100     0.9300    0.0000
      67    93/100     0.9300    0.0000
      68    93/100     0.9300    0.0000
      69    93/100     0.9300    0.0000
      70    91/100     0.9100    0.0000
      71    91/100     0.9100    0.0000
      72    90/100     0.9000    0.0000
      73    90/100     0.9000    0.0000
      74    90/100     0.9000    0.0000
      75    87/100     0.8700    0.0000
      76    87/100     0.8700    0.0000
      77    87/100     0.8700    0.0000
      78    87/100     0.8700    0.0000
      79    87/100     0.8700    0.0000
      80    86/100     0.8600    0.0000
      81    84/100     0.8400    0.0000
      82    83/100     0.8300    0.0000
      83    83/100     0.8300    0.0000
      84    82/100     0.8200    0.0000
      85    81/100     0.8100    0.0000
      86    79/100     0.7900    0.0000
      87    74/100     0.7400    0.0000
      88    72/100     0.7200    0.0000
      89    72/100     0.7200    0.0000
      90    70/100     0.7000    0.0000
      91    67/100     0.6700    0.0000
      92    65/100     0.6500    0.0000
      93    61/100     0.6100    0.0000
      94    58/100     0.5800    0.0000
      95    53/100     0.5300    0.0000
      96    47/100     0.4700    0.0000
      97    42/100     0.4200    0.0000
      98    35/100     0.3500    0.0000
      99    21/100     0.2100    0.0000
     100    10/100     0.1000    0.0000

### tool
- tool: tau=0 loopIdx=0 rule_id='fixed-sequence-smallest-certified' certified=True carried_pinned=False calibration n_decided=60 k_errors=0
      guarantee: holds under unit-level exchangeability of calibration units (P3-2, inline on every certified row)
  - held-out (test) — held-out headline (D-R4-6):
  - counts: n=100 decided=100 abstained=0 invalid=0 loop_gated_abstained=0 (D-R4-9 loop mirror: a wrong-loop unit abstains at ANY tau)
  - coverage (decided/total): 100/100 = 1.0000
  - selective risk (errors/decided): 0/100 = 0.0000  CP95% [0.000000000000000, 0.036216692645177] (two-sided Clopper-Pearson, exact-rational bisection to the pinned 1e-15, rendered at 15 decimals (D-R4-6a: endpoints are irrational — the tail comparisons are exact, the rendering is pinned))
  - reliability metrics over DECIDED units only at the chosen tau (conditioning: conf >= tau AND loop agreement, D-R4-6c):
      - next_step_error (D-R3-7): correct=100 wrong_step=0 unlisted=0 over n=100; error_rate 0/100 = 0.0000
  - calibration — tuning inputs, not evidence (D-R3-10/D-R4-2):
  - counts: n=60 decided=60 abstained=0 invalid=0 loop_gated_abstained=0 (D-R4-9 loop mirror: a wrong-loop unit abstains at ANY tau)
  - coverage (decided/total): 60/60 = 1.0000
  - selective risk (errors/decided): 0/60 = 0.0000  CP95% [0.000000000000000, 0.059629492286167] (two-sided Clopper-Pearson, exact-rational bisection to the pinned 1e-15, rendered at 15 decimals (D-R4-6a: endpoints are irrational — the tail comparisons are exact, the rendering is pinned))
  - reliability metrics over DECIDED units only at the chosen tau (conditioning: conf >= tau AND loop agreement, D-R4-6c):
      - next_step_error (D-R3-7): correct=60 wrong_step=0 unlisted=0 over n=60; error_rate 0/60 = 0.0000
  - wrong-loop incidence (D-R4-9; fraction of units whose response loop index != config loopIdx — gated down purely by loop binding at ANY tau):
      - test: 0/100 = 0.0000 over readable=100 (mismatched=0, unobservable=0)
      - calibration: 0/60 = 0.0000 over readable=60 (mismatched=0, unobservable=0)
  - risk-coverage curve over the full grid on the TEST split (post-hoc description of the test-split frontier — NOT a selection input (selecting on it would be test-set tuning; the pre-registered rule is D-R4-4 on calibration only)); chosen point tau=0 marked with '*':
        tau  n_decided/n_total  coverage  risk
    *  0   100/100     1.0000    0.0000
       1   100/100     1.0000    0.0000
       2   100/100     1.0000    0.0000
       3   100/100     1.0000    0.0000
       4   100/100     1.0000    0.0000
       5   100/100     1.0000    0.0000
       6   100/100     1.0000    0.0000
       7   100/100     1.0000    0.0000
       8   100/100     1.0000    0.0000
       9   100/100     1.0000    0.0000
      10   100/100     1.0000    0.0000
      11   100/100     1.0000    0.0000
      12   100/100     1.0000    0.0000
      13   100/100     1.0000    0.0000
      14   100/100     1.0000    0.0000
      15   100/100     1.0000    0.0000
      16   100/100     1.0000    0.0000
      17   100/100     1.0000    0.0000
      18   100/100     1.0000    0.0000
      19   100/100     1.0000    0.0000
      20   100/100     1.0000    0.0000
      21   100/100     1.0000    0.0000
      22   100/100     1.0000    0.0000
      23   100/100     1.0000    0.0000
      24   100/100     1.0000    0.0000
      25   100/100     1.0000    0.0000
      26   100/100     1.0000    0.0000
      27   100/100     1.0000    0.0000
      28   100/100     1.0000    0.0000
      29   100/100     1.0000    0.0000
      30   100/100     1.0000    0.0000
      31   100/100     1.0000    0.0000
      32   100/100     1.0000    0.0000
      33   100/100     1.0000    0.0000
      34   100/100     1.0000    0.0000
      35   100/100     1.0000    0.0000
      36   100/100     1.0000    0.0000
      37   100/100     1.0000    0.0000
      38   100/100     1.0000    0.0000
      39   100/100     1.0000    0.0000
      40   100/100     1.0000    0.0000
      41   100/100     1.0000    0.0000
      42   100/100     1.0000    0.0000
      43   100/100     1.0000    0.0000
      44   100/100     1.0000    0.0000
      45   100/100     1.0000    0.0000
      46   100/100     1.0000    0.0000
      47   100/100     1.0000    0.0000
      48   100/100     1.0000    0.0000
      49   100/100     1.0000    0.0000
      50   100/100     1.0000    0.0000
      51   100/100     1.0000    0.0000
      52   100/100     1.0000    0.0000
      53   100/100     1.0000    0.0000
      54   100/100     1.0000    0.0000
      55   100/100     1.0000    0.0000
      56   100/100     1.0000    0.0000
      57   100/100     1.0000    0.0000
      58   100/100     1.0000    0.0000
      59   100/100     1.0000    0.0000
      60   100/100     1.0000    0.0000
      61   100/100     1.0000    0.0000
      62   100/100     1.0000    0.0000
      63   100/100     1.0000    0.0000
      64   100/100     1.0000    0.0000
      65   100/100     1.0000    0.0000
      66   100/100     1.0000    0.0000
      67   100/100     1.0000    0.0000
      68   100/100     1.0000    0.0000
      69   100/100     1.0000    0.0000
      70   100/100     1.0000    0.0000
      71   100/100     1.0000    0.0000
      72   100/100     1.0000    0.0000
      73   100/100     1.0000    0.0000
      74   100/100     1.0000    0.0000
      75   100/100     1.0000    0.0000
      76   100/100     1.0000    0.0000
      77   100/100     1.0000    0.0000
      78   100/100     1.0000    0.0000
      79   100/100     1.0000    0.0000
      80   100/100     1.0000    0.0000
      81   100/100     1.0000    0.0000
      82   100/100     1.0000    0.0000
      83   100/100     1.0000    0.0000
      84   100/100     1.0000    0.0000
      85   100/100     1.0000    0.0000
      86   100/100     1.0000    0.0000
      87   100/100     1.0000    0.0000
      88   100/100     1.0000    0.0000
      89   100/100     1.0000    0.0000
      90   100/100     1.0000    0.0000
      91   100/100     1.0000    0.0000
      92   100/100     1.0000    0.0000
      93   100/100     1.0000    0.0000
      94   100/100     1.0000    0.0000
      95   100/100     1.0000    0.0000
      96   100/100     1.0000    0.0000
      97   100/100     1.0000    0.0000
      98   100/100     1.0000    0.0000
      99   100/100     1.0000    0.0000
     100   100/100     1.0000    0.0000

### score
- score: NOT SELECTABLE — no calibration units in source run (D-R4-7; no tau anywhere in this report)
  - test: n=0 units (accounting only; not selectable, D-R4-7)
  - calibration: n=0 units (accounting only; not selectable, D-R4-7)
  - wrong-loop incidence: n/a (not_selectable contract carries no config loopIdx, D-R4-9)

## Traceability

- Every number above is derivable from the committed config artifact, committed records and committed cases by the committed modules (metrics.py joins the golds; certify.py carries the exact binomial arithmetic). summary.json keeps the raw counts beside every derived quantity; `build_calibration_report.py --check` regenerates both files byte-for-byte and re-verifies the config sha256 pin.
