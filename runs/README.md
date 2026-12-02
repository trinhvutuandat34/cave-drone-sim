# Run archive

Portable evidence from the 2026-11-05 development session, plus the 2026-12-01 PID runs and ten-seed tests, and the 2026-12-02/03 final twenty-run validation. See the [autonomous test report](../AUTONOMOUS_TEST_RESULTS.md) for the verified final results and interpretation.

This archive contains **159 data files (22.33 MiB)**, plus this index. Mission times are simulated seconds.

## Start with the final autonomous tests

Twenty completed tests of the final agent (hash `0adabf69…`) on the unmodified simulator, one per seed and hint.

Standard hint:

- Seed 0: [result](team1_rescue_easy_seed0_20261203_035630.json) and [progress](team1_rescue_easy_seed0_20261203_035630_progress.jsonl).
- Seed 1: [result](team1_rescue_easy_seed1_20261203_043615.json) and [progress](team1_rescue_easy_seed1_20261203_043615_progress.jsonl).
- Seed 2: [result](team1_rescue_easy_seed2_20261203_045653.json) and [progress](team1_rescue_easy_seed2_20261203_045653_progress.jsonl).
- Seed 3: [result](team1_rescue_easy_seed3_20261203_041632.json) and [progress](team1_rescue_easy_seed3_20261203_041632_progress.jsonl).
- Seed 4: [result](team1_rescue_easy_seed4_20261203_053404.json) and [progress](team1_rescue_easy_seed4_20261203_053404_progress.jsonl).
- Seed 5: [result](team1_rescue_easy_seed5_20261203_055422.json) and [progress](team1_rescue_easy_seed5_20261203_055422_progress.jsonl).
- Seed 6: [result](team1_rescue_easy_seed6_20261203_061758.json) and [progress](team1_rescue_easy_seed6_20261203_061758_progress.jsonl).
- Seed 7: [result](team1_rescue_easy_seed7_20261203_064741.json) and [progress](team1_rescue_easy_seed7_20261203_064741_progress.jsonl).
- Seed 8: [result](team1_rescue_easy_seed8_20261203_033521.json) and [progress](team1_rescue_easy_seed8_20261203_033521_progress.jsonl).
- Seed 9: [result](team1_rescue_easy_seed9_20261203_071733.json) and [progress](team1_rescue_easy_seed9_20261203_071733_progress.jsonl).

20 m hint error (`--target-error 20`):

- Seed 0: [result](team1_rescue_easy_err20_seed0_20261203_064418.json) and [progress](team1_rescue_easy_err20_seed0_20261203_064418_progress.jsonl).
- Seed 1: [result](team1_rescue_easy_err20_seed1_20261203_070809.json) and [progress](team1_rescue_easy_err20_seed1_20261203_070809_progress.jsonl).
- Seed 2: [result](team1_rescue_easy_err20_seed2_20261203_075425.json) and [progress](team1_rescue_easy_err20_seed2_20261203_075425_progress.jsonl).
- Seed 3: [result](team1_rescue_easy_err20_seed3_20261203_075425.json) and [progress](team1_rescue_easy_err20_seed3_20261203_075425_progress.jsonl).
- Seed 4: [result](team1_rescue_easy_err20_seed4_20261203_033521.json) and [progress](team1_rescue_easy_err20_seed4_20261203_033521_progress.jsonl).
- Seed 5: [result](team1_rescue_easy_err20_seed5_20261203_041006.json) and [progress](team1_rescue_easy_err20_seed5_20261203_041006_progress.jsonl).
- Seed 6: [result](team1_rescue_easy_err20_seed6_20261203_043945.json) and [progress](team1_rescue_easy_err20_seed6_20261203_043945_progress.jsonl).
- Seed 7: [result](team1_rescue_easy_err20_seed7_20261203_051117.json) and [progress](team1_rescue_easy_err20_seed7_20261203_051117_progress.jsonl).
- Seed 8: [result](team1_rescue_easy_err20_seed8_20261203_054352.json) and [progress](team1_rescue_easy_err20_seed8_20261203_054352_progress.jsonl).
- Seed 9: [result](team1_rescue_easy_err20_seed9_20261203_060808.json) and [progress](team1_rescue_easy_err20_seed9_20261203_060808_progress.jsonl).

Only those twenty belong to the final tested source version. The previous validated version's ten (hash `1f35cf49…`, commit `f91c059`, the fallback) are labelled "Fallback pass" in the index below. Earlier results, the previous agent's comparison runs, PID experiments and manual flights are kept as separate evidence.

## Result-file index

- **Final autonomous pass:** finished successfully with the final recorded agent/controller hashes.
- **Fallback pass:** the previous validated version (commit `f91c059`).
- **Previous-agent pass:** the 2026-11-05 agent, flown on 2026-12-01 on the unmodified simulator for comparison.
- **Earlier-version pass / completed failure:** a completed test of an earlier version.
- **Interrupted:** `finished: false`; neither a completed pass nor a completed failure.
- **Legacy:** no explicit `finished` field. Any terminal condition shown is taken directly from score flags; otherwise completion is unknown.
- **Manual pass:** flown with keyboard control; excluded from the autonomous pass count.

| Result file | Seed | Status | Rescue (s) | End (s) | Lap (s) | Progress |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| [manual_20261105_221651_mission.json](manual_20261105_221651_mission.json) | 0 | Manual pass | 195.4 | 369.5 | 369.5 | — |
| [team1_pid_rescue_easy_seed0.json](team1_pid_rescue_easy_seed0.json) | 0 | Legacy: battery exhausted | 479.7 | 1144.1 | — | [log](team1_pid_rescue_easy_seed0_progress.jsonl) |
| [team1_pid_rescue_easy_seed0_20261105_191942.json](team1_pid_rescue_easy_seed0_20261105_191942.json) | 0 | Legacy: completion not recorded | — | 85.7 | — | [log](team1_pid_rescue_easy_seed0_20261105_191942_progress.jsonl) |
| [team1_pid_rescue_easy_seed0_20261201_004751.json](team1_pid_rescue_easy_seed0_20261201_004751.json) | 0 | **PID pass**, same route, return fix; flown after the failure above (the PC clock moved back, so the name sorts first) | 255.5 | 528.1 | 528.1 | [log](team1_pid_rescue_easy_seed0_20261201_004751_progress.jsonl) |
| [team1_pid_rescue_easy_seed0_20261201_094155.json](team1_pid_rescue_easy_seed0_20261201_094155.json) | 0 | Completed failure: battery exhausted (route from `manual_20261105_221651`) | 255.5 | 1168.6 | — | [log](team1_pid_rescue_easy_seed0_20261201_094155_progress.jsonl) |
| [team1_pid_seed0.json](team1_pid_seed0.json) | 0 | Legacy: completion not recorded | — | 674.6 | — | — |
| [team1_pid_seed0_retry.json](team1_pid_seed0_retry.json) | 0 | Legacy: completion not recorded | — | 904.1 | — | — |
| [team1_rescue_easy_err20_seed0_20261203_064418.json](team1_rescue_easy_err20_seed0_20261203_064418.json) | 0 | **Final autonomous pass**, 20 m hint error | 187.0 | 349.4 | 349.4 | [log](team1_rescue_easy_err20_seed0_20261203_064418_progress.jsonl) |
| [team1_rescue_easy_err20_seed1_20261203_070809.json](team1_rescue_easy_err20_seed1_20261203_070809.json) | 1 | **Final autonomous pass**, 20 m hint error | 196.5 | 329.6 | 329.6 | [log](team1_rescue_easy_err20_seed1_20261203_070809_progress.jsonl) |
| [team1_rescue_easy_err20_seed2_20261203_075425.json](team1_rescue_easy_err20_seed2_20261203_075425.json) | 2 | **Final autonomous pass**, 20 m hint error | 189.1 | 325.3 | 325.3 | [log](team1_rescue_easy_err20_seed2_20261203_075425_progress.jsonl) |
| [team1_rescue_easy_err20_seed3_20261203_075425.json](team1_rescue_easy_err20_seed3_20261203_075425.json) | 3 | **Final autonomous pass**, 20 m hint error | 257.1 | 398.0 | 398.0 | [log](team1_rescue_easy_err20_seed3_20261203_075425_progress.jsonl) |
| [team1_rescue_easy_err20_seed4_20261203_033521.json](team1_rescue_easy_err20_seed4_20261203_033521.json) | 4 | **Final autonomous pass**, 20 m hint error | 261.4 | 393.4 | 393.4 | [log](team1_rescue_easy_err20_seed4_20261203_033521_progress.jsonl) |
| [team1_rescue_easy_err20_seed5_20261203_041006.json](team1_rescue_easy_err20_seed5_20261203_041006.json) | 5 | **Final autonomous pass**, 20 m hint error | 213.8 | 345.2 | 345.2 | [log](team1_rescue_easy_err20_seed5_20261203_041006_progress.jsonl) |
| [team1_rescue_easy_err20_seed6_20261203_043945.json](team1_rescue_easy_err20_seed6_20261203_043945.json) | 6 | **Final autonomous pass**, 20 m hint error | 215.5 | 348.2 | 348.2 | [log](team1_rescue_easy_err20_seed6_20261203_043945_progress.jsonl) |
| [team1_rescue_easy_err20_seed7_20261203_051117.json](team1_rescue_easy_err20_seed7_20261203_051117.json) | 7 | **Final autonomous pass**, 20 m hint error | 252.4 | 385.1 | 385.1 | [log](team1_rescue_easy_err20_seed7_20261203_051117_progress.jsonl) |
| [team1_rescue_easy_err20_seed8_20261203_054352.json](team1_rescue_easy_err20_seed8_20261203_054352.json) | 8 | **Final autonomous pass**, 20 m hint error | 197.9 | 332.9 | 332.9 | [log](team1_rescue_easy_err20_seed8_20261203_054352_progress.jsonl) |
| [team1_rescue_easy_err20_seed9_20261203_060808.json](team1_rescue_easy_err20_seed9_20261203_060808.json) | 9 | **Final autonomous pass**, 20 m hint error | 253.4 | 388.2 | 388.2 | [log](team1_rescue_easy_err20_seed9_20261203_060808_progress.jsonl) |
| [team1_rescue_easy_seed0.json](team1_rescue_easy_seed0.json) | 0 | Legacy: crash | — | 197.7 | — | [log](team1_rescue_easy_seed0_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_191518.json](team1_rescue_easy_seed0_20261105_191518.json) | 0 | Legacy: course departure | — | 490.0 | — | [log](team1_rescue_easy_seed0_20261105_191518_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_192300.json](team1_rescue_easy_seed0_20261105_192300.json) | 0 | Legacy: completion not recorded | — | 352.8 | — | [log](team1_rescue_easy_seed0_20261105_192300_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_192546.json](team1_rescue_easy_seed0_20261105_192546.json) | 0 | Legacy: completion not recorded | — | 378.4 | — | [log](team1_rescue_easy_seed0_20261105_192546_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_193046.json](team1_rescue_easy_seed0_20261105_193046.json) | 0 | Legacy: completion not recorded | — | 339.9 | — | [log](team1_rescue_easy_seed0_20261105_193046_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_194218.json](team1_rescue_easy_seed0_20261105_194218.json) | 0 | Interrupted; not a completed test | — | 235.7 | — | [log](team1_rescue_easy_seed0_20261105_194218_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_194505.json](team1_rescue_easy_seed0_20261105_194505.json) | 0 | Completed failure: crash | — | 128.7 | — | [log](team1_rescue_easy_seed0_20261105_194505_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_194847.json](team1_rescue_easy_seed0_20261105_194847.json) | 0 | Interrupted; not a completed test | — | 408.6 | — | [log](team1_rescue_easy_seed0_20261105_194847_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_195232.json](team1_rescue_easy_seed0_20261105_195232.json) | 0 | Interrupted; not a completed test | — | 443.1 | — | [log](team1_rescue_easy_seed0_20261105_195232_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_195637.json](team1_rescue_easy_seed0_20261105_195637.json) | 0 | Interrupted; not a completed test | — | 337.0 | — | [log](team1_rescue_easy_seed0_20261105_195637_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_200537.json](team1_rescue_easy_seed0_20261105_200537.json) | 0 | Interrupted; not a completed test | — | 664.4 | — | [log](team1_rescue_easy_seed0_20261105_200537_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_202132.json](team1_rescue_easy_seed0_20261105_202132.json) | 0 | Completed failure: course departure | — | 436.9 | — | [log](team1_rescue_easy_seed0_20261105_202132_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_203939.json](team1_rescue_easy_seed0_20261105_203939.json) | 0 | Interrupted; not a completed test | — | 327.0 | — | [log](team1_rescue_easy_seed0_20261105_203939_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_204350.json](team1_rescue_easy_seed0_20261105_204350.json) | 0 | Interrupted; not a completed test | — | 501.3 | — | [log](team1_rescue_easy_seed0_20261105_204350_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_205203.json](team1_rescue_easy_seed0_20261105_205203.json) | 0 | Interrupted; not a completed test | 463.5 | 793.8 | — | [log](team1_rescue_easy_seed0_20261105_205203_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_211109.json](team1_rescue_easy_seed0_20261105_211109.json) | 0 | Earlier-version pass | 363.5 | 639.6 | 639.6 | [log](team1_rescue_easy_seed0_20261105_211109_progress.jsonl) |
| [team1_rescue_easy_seed0_20261105_223227.json](team1_rescue_easy_seed0_20261105_223227.json) | 0 | Earlier-version pass (Mac-adjusted simulator) | 363.3 | 640.6 | 640.6 | [log](team1_rescue_easy_seed0_20261105_223227_progress.jsonl) |
| [team1_rescue_easy_seed0_20261201_005754.json](team1_rescue_easy_seed0_20261201_005754.json) | 0 | Previous-agent pass | 471.6 | 770.8 | 770.8 | [log](team1_rescue_easy_seed0_20261201_005754_progress.jsonl) |
| [team1_rescue_easy_seed0_20261201_041518.json](team1_rescue_easy_seed0_20261201_041518.json) | 0 | Fallback pass (`1f35cf49…`, commit `f91c059`) | 423.8 | 645.1 | 645.1 | [log](team1_rescue_easy_seed0_20261201_041518_progress.jsonl) |
| [team1_rescue_easy_seed0_20261202_192924.json](team1_rescue_easy_seed0_20261202_192924.json) | 0 | Earlier-version pass (first frozen third-pass version `480ceb4d…`) | 212.7 | 381.7 | 381.7 | [log](team1_rescue_easy_seed0_20261202_192924_progress.jsonl) |
| [team1_rescue_easy_seed0_20261203_035630.json](team1_rescue_easy_seed0_20261203_035630.json) | 0 | **Final autonomous pass** | 177.9 | 315.9 | 315.9 | [log](team1_rescue_easy_seed0_20261203_035630_progress.jsonl) |
| [team1_rescue_easy_seed1.json](team1_rescue_easy_seed1.json) | 1 | Legacy: crash | — | 56.2 | — | [log](team1_rescue_easy_seed1_progress.jsonl) |
| [team1_rescue_easy_seed1_20261105_192710.json](team1_rescue_easy_seed1_20261105_192710.json) | 1 | Legacy: completion not recorded | — | 790.2 | — | [log](team1_rescue_easy_seed1_20261105_192710_progress.jsonl) |
| [team1_rescue_easy_seed1_20261105_194506.json](team1_rescue_easy_seed1_20261105_194506.json) | 1 | Interrupted; not a completed test | — | 246.8 | — | [log](team1_rescue_easy_seed1_20261105_194506_progress.jsonl) |
| [team1_rescue_easy_seed1_20261105_200000.json](team1_rescue_easy_seed1_20261105_200000.json) | 1 | Interrupted; not a completed test | — | 294.5 | — | [log](team1_rescue_easy_seed1_20261105_200000_progress.jsonl) |
| [team1_rescue_easy_seed1_20261105_205203.json](team1_rescue_easy_seed1_20261105_205203.json) | 1 | Interrupted; not a completed test | — | 370.7 | — | [log](team1_rescue_easy_seed1_20261105_205203_progress.jsonl) |
| [team1_rescue_easy_seed1_20261105_210713.json](team1_rescue_easy_seed1_20261105_210713.json) | 1 | Interrupted; not a completed test | — | 229.8 | — | [log](team1_rescue_easy_seed1_20261105_210713_progress.jsonl) |
| [team1_rescue_easy_seed1_20261105_211109.json](team1_rescue_easy_seed1_20261105_211109.json) | 1 | Completed failure: returned without rescue | — | 844.7 | — | [log](team1_rescue_easy_seed1_20261105_211109_progress.jsonl) |
| [team1_rescue_easy_seed1_20261105_215030.json](team1_rescue_easy_seed1_20261105_215030.json) | 1 | Interrupted; not a completed test | 482.6 | 564.4 | — | [log](team1_rescue_easy_seed1_20261105_215030_progress.jsonl) |
| [team1_rescue_easy_seed1_20261105_220956.json](team1_rescue_easy_seed1_20261105_220956.json) | 1 | Earlier-version pass (Mac-adjusted simulator) | 451.2 | 720.6 | 720.6 | [log](team1_rescue_easy_seed1_20261105_220956_progress.jsonl) |
| [team1_rescue_easy_seed1_20261201_010055.json](team1_rescue_easy_seed1_20261201_010055.json) | 1 | Previous-agent pass | 456.3 | 780.0 | 780.0 | [log](team1_rescue_easy_seed1_20261201_010055_progress.jsonl) |
| [team1_rescue_easy_seed1_20261201_041518.json](team1_rescue_easy_seed1_20261201_041518.json) | 1 | Fallback pass (`1f35cf49…`, commit `f91c059`) | 424.7 | 637.9 | 637.9 | [log](team1_rescue_easy_seed1_20261201_041518_progress.jsonl) |
| [team1_rescue_easy_seed1_20261202_195650.json](team1_rescue_easy_seed1_20261202_195650.json) | 1 | Completed failure: crashed at 156.2 s, steep climb into the LiDAR's blind cone (`480ceb4d…`; fixed) | — | 156.2 | — | [log](team1_rescue_easy_seed1_20261202_195650_progress.jsonl) |
| [team1_rescue_easy_seed1_20261203_043615.json](team1_rescue_easy_seed1_20261203_043615.json) | 1 | **Final autonomous pass** | 183.3 | 320.8 | 320.8 | [log](team1_rescue_easy_seed1_20261203_043615_progress.jsonl) |
| [team1_rescue_easy_seed2_20261105_193347.json](team1_rescue_easy_seed2_20261105_193347.json) | 2 | Legacy: completion not recorded | — | 435.4 | — | [log](team1_rescue_easy_seed2_20261105_193347_progress.jsonl) |
| [team1_rescue_easy_seed2_20261105_210054.json](team1_rescue_easy_seed2_20261105_210054.json) | 2 | Interrupted; not a completed test | — | 458.0 | — | [log](team1_rescue_easy_seed2_20261105_210054_progress.jsonl) |
| [team1_rescue_easy_seed2_20261105_211109.json](team1_rescue_easy_seed2_20261105_211109.json) | 2 | Interrupted; not a completed test | — | 419.1 | — | [log](team1_rescue_easy_seed2_20261105_211109_progress.jsonl) |
| [team1_rescue_easy_seed2_20261105_212448.json](team1_rescue_easy_seed2_20261105_212448.json) | 2 | Interrupted; not a completed test | — | 283.2 | — | [log](team1_rescue_easy_seed2_20261105_212448_progress.jsonl) |
| [team1_rescue_easy_seed2_20261201_010055.json](team1_rescue_easy_seed2_20261201_010055.json) | 2 | Previous-agent pass | 416.3 | 765.4 | 765.4 | [log](team1_rescue_easy_seed2_20261201_010055_progress.jsonl) |
| [team1_rescue_easy_seed2_20261201_044350.json](team1_rescue_easy_seed2_20261201_044350.json) | 2 | Fallback pass (`1f35cf49…`, commit `f91c059`) | 307.1 | 528.0 | 528.0 | [log](team1_rescue_easy_seed2_20261201_044350_progress.jsonl) |
| [team1_rescue_easy_seed2_20261203_045653.json](team1_rescue_easy_seed2_20261203_045653.json) | 2 | **Final autonomous pass** | 220.1 | 391.7 | 391.7 | [log](team1_rescue_easy_seed2_20261203_045653_progress.jsonl) |
| [team1_rescue_easy_seed3_20261201_015918.json](team1_rescue_easy_seed3_20261201_015918.json) | 3 | Previous-agent pass | 445.4 | 729.5 | 729.5 | [log](team1_rescue_easy_seed3_20261201_015918_progress.jsonl) |
| [team1_rescue_easy_seed3_20261201_053740.json](team1_rescue_easy_seed3_20261201_053740.json) | 3 | Fallback pass (`1f35cf49…`, commit `f91c059`) | 410.3 | 678.2 | 678.2 | [log](team1_rescue_easy_seed3_20261201_053740_progress.jsonl) |
| [team1_rescue_easy_seed3_20261203_041632.json](team1_rescue_easy_seed3_20261203_041632.json) | 3 | **Final autonomous pass** | 177.9 | 311.1 | 311.1 | [log](team1_rescue_easy_seed3_20261203_041632_progress.jsonl) |
| [team1_rescue_easy_seed4_20261201_014346.json](team1_rescue_easy_seed4_20261201_014346.json) | 4 | Previous-agent pass | 374.7 | 649.6 | 649.6 | [log](team1_rescue_easy_seed4_20261201_014346_progress.jsonl) |
| [team1_rescue_easy_seed4_20261201_053805.json](team1_rescue_easy_seed4_20261201_053805.json) | 4 | Fallback pass (`1f35cf49…`, commit `f91c059`) | 317.2 | 565.2 | 565.2 | [log](team1_rescue_easy_seed4_20261201_053805_progress.jsonl) |
| [team1_rescue_easy_seed4_20261203_053404.json](team1_rescue_easy_seed4_20261203_053404.json) | 4 | **Final autonomous pass** | 178.0 | 312.0 | 312.0 | [log](team1_rescue_easy_seed4_20261203_053404_progress.jsonl) |
| [team1_rescue_easy_seed5_20261201_054535.json](team1_rescue_easy_seed5_20261201_054535.json) | 5 | Fallback pass (`1f35cf49…`, commit `f91c059`) | 330.4 | 563.8 | 563.8 | [log](team1_rescue_easy_seed5_20261201_054535_progress.jsonl) |
| [team1_rescue_easy_seed5_20261203_055422.json](team1_rescue_easy_seed5_20261203_055422.json) | 5 | **Final autonomous pass** | 185.5 | 321.9 | 321.9 | [log](team1_rescue_easy_seed5_20261203_055422_progress.jsonl) |
| [team1_rescue_easy_seed6_20261201_024418.json](team1_rescue_easy_seed6_20261201_024418.json) | 6 | Previous-agent pass | 405.0 | 917.8 | 917.8 | [log](team1_rescue_easy_seed6_20261201_024418_progress.jsonl) |
| [team1_rescue_easy_seed6_20261201_065029.json](team1_rescue_easy_seed6_20261201_065029.json) | 6 | Fallback pass (`1f35cf49…`, commit `f91c059`) | 371.0 | 615.5 | 615.5 | [log](team1_rescue_easy_seed6_20261201_065029_progress.jsonl) |
| [team1_rescue_easy_seed6_20261203_061758.json](team1_rescue_easy_seed6_20261203_061758.json) | 6 | **Final autonomous pass** | 214.8 | 346.5 | 346.5 | [log](team1_rescue_easy_seed6_20261203_061758_progress.jsonl) |
| [team1_rescue_easy_seed7_20261201_063038.json](team1_rescue_easy_seed7_20261201_063038.json) | 7 | Fallback pass (`1f35cf49…`, commit `f91c059`) | 399.1 | 681.7 | 681.7 | [log](team1_rescue_easy_seed7_20261201_063038_progress.jsonl) |
| [team1_rescue_easy_seed7_20261203_064741.json](team1_rescue_easy_seed7_20261203_064741.json) | 7 | **Final autonomous pass** | 182.4 | 320.5 | 320.5 | [log](team1_rescue_easy_seed7_20261203_064741_progress.jsonl) |
| [team1_rescue_easy_seed8_20261201_064218.json](team1_rescue_easy_seed8_20261201_064218.json) | 8 | Fallback pass (`1f35cf49…`, commit `f91c059`) | 378.4 | 588.0 | 588.0 | [log](team1_rescue_easy_seed8_20261201_064218_progress.jsonl) |
| [team1_rescue_easy_seed8_20261203_033521.json](team1_rescue_easy_seed8_20261203_033521.json) | 8 | **Final autonomous pass** | 188.7 | 325.6 | 325.6 | [log](team1_rescue_easy_seed8_20261203_033521_progress.jsonl) |
| [team1_rescue_easy_seed9_20261201_072935.json](team1_rescue_easy_seed9_20261201_072935.json) | 9 | Fallback pass (`1f35cf49…`, commit `f91c059`) | 362.8 | 578.7 | 578.7 | [log](team1_rescue_easy_seed9_20261201_072935_progress.jsonl) |
| [team1_rescue_easy_seed9_20261203_071733.json](team1_rescue_easy_seed9_20261203_071733.json) | 9 | **Final autonomous pass** | 185.1 | 320.4 | 320.4 | [log](team1_rescue_easy_seed9_20261203_071733_progress.jsonl) |
| [team1_rescue_seed0.json](team1_rescue_seed0.json) | 0 | Legacy: completion not recorded | 323.3 | 493.8 | — | — |

## Other archived files

| File | Contents | Size (KiB) |
| --- | --- | ---: |
| [manual_20261105_181820.jsonl](manual_20261105_181820.jsonl) | Manual observations and keyboard inputs | 0.0 |
| [manual_20261105_181850.jsonl](manual_20261105_181850.jsonl) | Manual observations and keyboard inputs | 6.9 |
| [manual_20261105_183239.jsonl](manual_20261105_183239.jsonl) | Manual observations and keyboard inputs | 839.6 |
| [manual_20261105_221651.jsonl](manual_20261105_221651.jsonl) | Manual observations and keyboard inputs | 422.8 |
| [map_diagnostic.npz](map_diagnostic.npz) | Occupancy-map diagnostic | 29.6 |
| [route.json](route.json) | Waypoint route | 24.6 |
| [team1_3d_before_search.py](team1_3d_before_search.py) | Historical agent source | 47.4 |
| [team1_before_frontier.py](team1_before_frontier.py) | Historical agent source | 46.8 |
| [team1_first_success.py](team1_first_success.py) | Historical agent source | 47.4 |
| [team1_pid_log.csv](team1_pid_log.csv) | PID telemetry | 46.4 |
| [team1_pid_rescue_easy_seed0_20261105_191942_progress.jsonl](team1_pid_rescue_easy_seed0_20261105_191942_progress.jsonl) | Progress snapshots | 8.6 |
| [team1_pid_rescue_easy_seed0_progress.jsonl](team1_pid_rescue_easy_seed0_progress.jsonl) | Progress snapshots | 125.6 |
| [team1_rescue_easy_seed0_20261105_191518_progress.jsonl](team1_rescue_easy_seed0_20261105_191518_progress.jsonl) | Progress snapshots | 36.9 |
| [team1_rescue_easy_seed0_20261105_192300_progress.jsonl](team1_rescue_easy_seed0_20261105_192300_progress.jsonl) | Progress snapshots | 27.5 |
| [team1_rescue_easy_seed0_20261105_192546_progress.jsonl](team1_rescue_easy_seed0_20261105_192546_progress.jsonl) | Progress snapshots | 28.3 |
| [team1_rescue_easy_seed0_20261105_193046_progress.jsonl](team1_rescue_easy_seed0_20261105_193046_progress.jsonl) | Progress snapshots | 33.8 |
| [team1_rescue_easy_seed0_20261105_194218_progress.jsonl](team1_rescue_easy_seed0_20261105_194218_progress.jsonl) | Progress snapshots | 25.6 |
| [team1_rescue_easy_seed0_20261105_194505_progress.jsonl](team1_rescue_easy_seed0_20261105_194505_progress.jsonl) | Progress snapshots | 14.1 |
| [team1_rescue_easy_seed0_20261105_194847_progress.jsonl](team1_rescue_easy_seed0_20261105_194847_progress.jsonl) | Progress snapshots | 35.2 |
| [team1_rescue_easy_seed0_20261105_195232_progress.jsonl](team1_rescue_easy_seed0_20261105_195232_progress.jsonl) | Progress snapshots | 40.7 |
| [team1_rescue_easy_seed0_20261105_195637_progress.jsonl](team1_rescue_easy_seed0_20261105_195637_progress.jsonl) | Progress snapshots | 42.2 |
| [team1_rescue_easy_seed0_20261105_200537_progress.jsonl](team1_rescue_easy_seed0_20261105_200537_progress.jsonl) | Progress snapshots | 151.5 |
| [team1_rescue_easy_seed0_20261105_202132_progress.jsonl](team1_rescue_easy_seed0_20261105_202132_progress.jsonl) | Progress snapshots | 52.8 |
| [team1_rescue_easy_seed0_20261105_203939_progress.jsonl](team1_rescue_easy_seed0_20261105_203939_progress.jsonl) | Progress snapshots | 28.7 |
| [team1_rescue_easy_seed0_20261105_204350_progress.jsonl](team1_rescue_easy_seed0_20261105_204350_progress.jsonl) | Progress snapshots | 48.7 |
| [team1_rescue_easy_seed0_20261105_205203_progress.jsonl](team1_rescue_easy_seed0_20261105_205203_progress.jsonl) | Progress snapshots | 437.3 |
| [team1_rescue_easy_seed0_20261105_211109_progress.jsonl](team1_rescue_easy_seed0_20261105_211109_progress.jsonl) | Progress snapshots | 278.4 |
| [team1_rescue_easy_seed0_20261105_223227_progress.jsonl](team1_rescue_easy_seed0_20261105_223227_progress.jsonl) | Progress snapshots | 280.2 |
| [team1_rescue_easy_seed0_progress.jsonl](team1_rescue_easy_seed0_progress.jsonl) | Progress snapshots | 14.1 |
| [team1_rescue_easy_seed1_20261105_192710_progress.jsonl](team1_rescue_easy_seed1_20261105_192710_progress.jsonl) | Progress snapshots | 244.3 |
| [team1_rescue_easy_seed1_20261105_194506_progress.jsonl](team1_rescue_easy_seed1_20261105_194506_progress.jsonl) | Progress snapshots | 28.4 |
| [team1_rescue_easy_seed1_20261105_200000_progress.jsonl](team1_rescue_easy_seed1_20261105_200000_progress.jsonl) | Progress snapshots | 35.6 |
| [team1_rescue_easy_seed1_20261105_205203_progress.jsonl](team1_rescue_easy_seed1_20261105_205203_progress.jsonl) | Progress snapshots | 43.1 |
| [team1_rescue_easy_seed1_20261105_210713_progress.jsonl](team1_rescue_easy_seed1_20261105_210713_progress.jsonl) | Progress snapshots | 26.1 |
| [team1_rescue_easy_seed1_20261105_211109_progress.jsonl](team1_rescue_easy_seed1_20261105_211109_progress.jsonl) | Progress snapshots | 269.0 |
| [team1_rescue_easy_seed1_20261105_215030_progress.jsonl](team1_rescue_easy_seed1_20261105_215030_progress.jsonl) | Progress snapshots | 164.6 |
| [team1_rescue_easy_seed1_20261105_220956_progress.jsonl](team1_rescue_easy_seed1_20261105_220956_progress.jsonl) | Progress snapshots | 267.7 |
| [team1_rescue_easy_seed1_progress.jsonl](team1_rescue_easy_seed1_progress.jsonl) | Progress snapshots | 3.8 |
| [team1_rescue_easy_seed2_20261105_193347_progress.jsonl](team1_rescue_easy_seed2_20261105_193347_progress.jsonl) | Progress snapshots | 45.2 |
| [team1_rescue_easy_seed2_20261105_210054_progress.jsonl](team1_rescue_easy_seed2_20261105_210054_progress.jsonl) | Progress snapshots | 53.7 |
| [team1_rescue_easy_seed2_20261105_211109_progress.jsonl](team1_rescue_easy_seed2_20261105_211109_progress.jsonl) | Progress snapshots | 49.1 |
| [team1_rescue_easy_seed2_20261105_212448_progress.jsonl](team1_rescue_easy_seed2_20261105_212448_progress.jsonl) | Progress snapshots | 32.9 |
| [team1_route.json](team1_route.json) | Waypoint route | 52.5 |

## Formats and replay

- Result JSON stores the score and true/odometry trajectories. Newer results also store completion status, seed, map, target error and flight-source hashes.
- Progress JSONL stores state/command snapshots. Some original logs use Python `Infinity` for an unmeasured `roof_gap`; the viewer supports this legacy metadata and new exports use JSON `null`.
- Manual JSONL stores observations, keys, outdoor GPS and whether the survivor was visible.
- `manual_20261105_221651_mission.json` additionally stores the original viewer history, including the available attitude and LiDAR snapshots.
- Archived agent files are historical references. The active agent is [`agents/team1.py`](../agents/team1.py).

Follow the [replay instructions](../AUTONOMOUS_TEST_RESULTS.md#reproduce-and-inspect) to inspect an autonomous trajectory in the browser.

## Kept local

`env/`, `tooling/`, `.pkl` and `.pkl.gz` debugging snapshots are excluded from Git. They are not required to read the scores or replay the autonomous trajectories. No local files have been deleted.
