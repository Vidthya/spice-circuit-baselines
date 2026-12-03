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

## Results so far (150 evaluations, 10 seeds)
| Searcher | Nominal score, median (range) | Nominal feasible | Held-out feasible, median | Simulator failures |
|---|---|---|---|---|
| Random search | 8.69 (8.43 to 8.89) | 9/10 | 5/8 | 0 |
| Differential evolution | 8.80 (8.53 to 9.01) | 10/10 | 4/8 | 0 |

- Both searchers find similar nominal designs, but the designs often fail held-out conditions.
- Threshold shifts (+/-60 mV) and hot temperature break most designs: the optimiser pushes the
  bias toward the edge of the spec, so a small shift changes current or saturation.
- With 10 seeds, the difference between the two searchers is within seed-to-seed spread. I am not
  claiming one is better.

## Limitations
- Toy circuit and simple model; real foundry models would behave differently.
- The score mixes performance with penalties, so the held-out "gap" is dominated by penalty size
  and should be read together with the feasibility counts.
- Held-out conditions are my own choice, so they are a first test, not a complete one.

## Next
Add the LLM agent loop and compare it with these baselines on the same budget, held-out conditions
and seeds, then check whether its improvements per iteration compound or flatten.
