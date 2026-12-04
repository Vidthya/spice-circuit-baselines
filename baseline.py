"""Baselines for the SPICE design-loop study.

Two non-LLM searchers (random search, differential evolution) optimise the amplifier on the
NOMINAL condition only. Each final design is then tested on HELD-OUT conditions that the search
never saw. Repeated over seeds; reports spread, not the best seed.
"""
import json, sys, time
import numpy as np
from scipy.optimize import differential_evolution
import circuit as C

LOG = {"W", "RD"}
KEYS = list(C.BOUNDS)


def decode(u):
    x = {}
    for k, ui in zip(KEYS, u):
        lo, hi = C.BOUNDS[k]
        x[k] = float(np.exp(np.log(lo) + ui * (np.log(hi) - np.log(lo)))) if k in LOG else float(lo + ui * (hi - lo))
    return x


class Tracker:
    """Wraps the objective: counts simulator calls/failures and records best-so-far."""
    def __init__(self, budget):
        self.budget, self.n, self.fail, self.best, self.bestx, self.curve = budget, 0, 0, -1e9, None, []

    def __call__(self, u):
        if self.n >= self.budget:       # budget spent: stop simulating so every searcher gets equal calls
            return -self.best
        x = decode(u)
        m = C.evaluate(x, C.NOMINAL)
        self.n += 1
        self.fail += m is None
        s = C.score(m)
        if s > self.best:
            self.best, self.bestx = s, x
        self.curve.append(self.best)
        return -s


def random_search(budget, seed):
    rng, t = np.random.default_rng(seed), Tracker(budget)
    for _ in range(budget):
        t(rng.random(len(KEYS)))
    return t


def diff_evolution(budget, seed):
    t = Tracker(budget)
    pop = 6 * len(KEYS)
    iters = max(1, budget // pop - 1)
    differential_evolution(t, [(0, 1)] * len(KEYS), seed=seed, popsize=6, maxiter=iters,
                           tol=0, polish=False, init="sobol", updating="immediate")
    return t


def held_out_report(x):
    ms = [(h.name, C.evaluate(x, h)) for h in C.HELD_OUT]
    scores = [C.score(m) for _, m in ms]
    return dict(n_feasible=sum(C.feasible(m) for _, m in ms), n_total=len(ms),
                mean_score=float(np.mean(scores)), failures=sum(m is None for _, m in ms))


def run(budget=150, seeds=10, out="results.json"):
    res = {"random": [], "de": []}
    for name, fn in [("random", random_search), ("de", diff_evolution)]:
        for s in range(seeds):
            t0 = time.time()
            t = fn(budget, s)
            nom = C.evaluate(t.bestx, C.NOMINAL)
            ho = held_out_report(t.bestx)
            res[name].append(dict(seed=s, evals=t.n, sim_failures=t.fail, best_score=t.best,
                                  nominal_feasible=C.feasible(nom), design=t.bestx, held_out=ho,
                                  gap=t.best - ho["mean_score"], curve=t.curve))
            print(f"{name} seed {s}: nominal {t.best:.2f}, held-out feasible "
                  f"{ho['n_feasible']}/{ho['n_total']}, gap {t.best - ho['mean_score']:.2f}, "
                  f"{time.time() - t0:.0f}s", flush=True)
    json.dump(res, open(out, "w"), indent=1)
    return res


def summarise(res):
    for name, rows in res.items():
        b = np.array([r["best_score"] for r in rows]); g = np.array([r["gap"] for r in rows])
        f = np.array([r["held_out"]["n_feasible"] for r in rows]); nf = sum(r["nominal_feasible"] for r in rows)
        fail = sum(r["sim_failures"] for r in rows)
        print(f"{name:7s} nominal score median {np.median(b):.2f} (range {b.min():.2f} to {b.max():.2f}); "
              f"nominal feasible {nf}/{len(rows)}; held-out feasible median {np.median(f):.0f}/{rows[0]['held_out']['n_total']}; "
              f"gap median {np.median(g):.2f}; simulator failures {fail}")


def plot(res, path="curves.png"):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 4))
    for name, col in [("random", "tab:blue"), ("de", "tab:orange")]:
        cs = np.array([r["curve"] for r in res[name]])
        ax.plot(np.median(cs, 0), color=col, label=f"{name} (median)")
        ax.fill_between(range(cs.shape[1]), cs.min(0), cs.max(0), color=col, alpha=0.2)
    ax.set_xlabel("simulator evaluations"); ax.set_ylabel("best nominal score so far"); ax.legend()
    fig.tight_layout(); fig.savefig(path, dpi=150)


if __name__ == "__main__":
    budget = int(sys.argv[1]) if len(sys.argv) > 1 else 150
    seeds = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    res = run(budget, seeds); summarise(res); plot(res)
