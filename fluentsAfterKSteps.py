import copy
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VALIDATION_DIR = ROOT / "validation"

for p in (str(ROOT), str(VALIDATION_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from metric import advance_state, create_starting_structures
from metricAdapter import build_metric_input, normalize_domain_name


def get_fluents_at_step_k(
    domain: str,
    processed_problem_path: str | Path,
    processed_plan_path: str | Path,
    k: int,
) -> tuple[bool, list[str], list[str]]:
    """
    Simula i primi `k` passi del piano trasformato usando `metric.py`
    e restituisce `(True, fluenti_veri_al_passo_k, azioni_residue)` oppure `(False, [], [])`.
    """
    domain_key = normalize_domain_name(domain)
    if k <= 0:
        return False, [], []

    payload = build_metric_input(processed_problem_path, processed_plan_path)
    init_state, _, parsed_actions = create_starting_structures(payload, domain_key)

    if k > len(parsed_actions):
        return False, [], []

    ok, next_state = advance_state(copy.deepcopy(init_state), parsed_actions[:k], domain_key)
    if not ok or not isinstance(next_state, dict):
        return False, [], []

    true_fluents = [
        pred_key.replace("_", " ").strip()
        for pred_key, is_true in next_state.items()
        if bool(is_true) and pred_key.strip()
    ]
    remaining_actions = [act.replace("_", " ").strip() for act in parsed_actions[k:]]
    return True, list(dict.fromkeys(true_fluents)), remaining_actions


def sample_k_and_get_fluents(
    domain: str,
    processed_problem_path: str | Path,
    processed_plan_path: str | Path,
    rng: random.Random | None = None,
) -> tuple[bool, int, list[str], list[str]]:
    """
    Estrae `k` in `[1, n // 3]` dove `n` è la lunghezza del piano,
    simula i primi `k` passi e restituisce:
      `(ok, k, fluenti_veri_al_passo_k, azioni_residue)`
    Se `n // 3 < 1` o la simulazione fallisce, restituisce `(False, 0, [], [])`.
    """
    domain_key = normalize_domain_name(domain)
    payload = build_metric_input(processed_problem_path, processed_plan_path)
    _, _, parsed_actions = create_starting_structures(payload, domain_key)

    n = len(parsed_actions)
    max_k = n // 3
    if max_k < 1:
        return False, 0, [], []

    generator = rng if rng is not None else random.Random()
    k = generator.randint(1, max_k)

    ok, fluents_k, remaining_actions = get_fluents_at_step_k(
        domain=domain_key,
        processed_problem_path=processed_problem_path,
        processed_plan_path=processed_plan_path,
        k=k,
    )
    if not ok:
        return False, 0, [], []

    return True, k, fluents_k, remaining_actions


if __name__ == "__main__":
    base = ROOT / "preprocessing" / "outputs" / "sokoban"
    prob = base / "processed_sokoban.pddl"
    plan = base / "processed_sokoban.plan"

    ok, k, fluents_k, rem_actions = sample_k_and_get_fluents(
        "sokoban", prob, plan, rng=random.Random(42)
    )
    print("OK:", ok, "| k estratto:", k)
    print("Numero fluenti veri al passo k:", len(fluents_k))
    print("Esempi fluenti:", fluents_k[:8])
    print("Azioni residue:", len(rem_actions))
