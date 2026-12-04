# Evaluating AI-driven circuit design in SPICE (baseline stage)

**Question.** When an LLM agent sizes a small analog circuit by running simulations, does each
iteration genuinely improve the design, or does it overfit to the conditions it was tested on?

**Status: baselines only. No LLM agent has been run yet.** This repo is the yardstick the agent
will be measured against.

## Setup
- Circuit: single NMOS common-source amplifier, simulated with ngspice (batch mode, level-1 MOSFET).
  A deliberately small model: it is for building the evaluation method, not for realistic design.
- Design variables: W, L, RD, gate bias VG.
- Spec: low-frequency gain >= 20 dB, power <= 0.5 mW, transistor in saturation.
  Score = log10(gain-bandwidth) minus penalties for violating the spec.
- Searchers (non-LLM baselines): random search and differential evolution, 150 simulator calls each,
  optimised on the **nominal** condition only (27 C, 1.8 V, nominal threshold).
- **Held-out conditions** (never used during search): cold, hot, low supply, slow and fast threshold
  (+/-60 mV), load resistor +/-10%, and one combined worst case.
- 10 seeds per searcher. Spread is reported, not the best seed.

## Run
    sudo apt-get install ngspice      # or your package manager
    pip install -r requirements.txt
    pytest                            # checks the simulator against hand calculations
    python baseline.py 150 10         # writes results.json and curves.png

## Results so far (150 simulator calls each, 10 seeds)
| Searcher | Nominal score, median (range) | Nominal feasible | Held-out conditions passed, median | Search-time simulator failures |
|---|---|---|---|---|
| Random search | 8.69 (8.43 to 8.89) | 9/10 | 5/8 | 0 |
| Differential evolution | 8.66 (8.50 to 8.94) | 10/10 | 5/8 | 0 |

- Both searchers reach similar nominal scores within about 100 evaluations (see `curves.png`).
  Random search gets there faster early on (median 8.46 after 30 evaluations, against 7.72 for
  differential evolution), and the two are level by 100.
- The nominal score is not the problem. The designs often fail the held-out conditions:
  threshold shifts (+/-60 mV) and hot temperature break most of them, because the optimiser pushes
  the bias toward the edge of the spec, so a small shift changes current or saturation.
- With 10 seeds the two searchers are not distinguishable. I am not claiming one is better.

### Reading the "gap" column
- The gap is the nominal score minus the mean held-out score. Failed designs carry large penalties,
  so one bad seed dominates it. Random seed 5 has a gap of 24.5 because its gate bias (0.55 V) sits
  just above the threshold voltage (0.50 V): under a +60 mV shift the transistor switches off, no
  usable response exists, and the evaluator returns "no result" (scored -50). Read the gap together
  with the pass counts, not on its own.
- A "no result" on a held-out condition means the design is dead there, not that the simulator
  crashed. The current code treats both as one outcome. Separating "solver failed" from "design
  does not work" is a planned change, because an agent loop must not confuse the two.

### Fix log
- An earlier version let differential evolution run 192 simulator calls against 150 for random
  search. Both now stop at exactly 150 (the check is `evals` in `results.json`).

## Limitations
- Toy circuit and simple model; real foundry models would behave differently.
- Held-out conditions are my own choice, so they are a first test, not a complete one.

## Next
Add the LLM agent loop and compare it with these baselines on the same budget, held-out conditions
and seeds, then check whether its improvements per iteration compound or flatten.
