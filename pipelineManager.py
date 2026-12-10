import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from preprocessor import get_preprocessor
from metricAdapter import run_step2_metric
from fluentsExtractor import extract_init_and_goal_fluents


def run_baby_orchestrator(
    cases: list[tuple[str, Path, Path]],
    outputs_root: Path = ROOT / "preprocessing" / "outputs",
) -> list[dict[str, Any]]:
    outputs_root.mkdir(parents=True, exist_ok=True)
    reports: list[dict[str, Any]] = []

    for domain, problem_path, plan_path in cases:
        domain_clean = domain.strip().lower()
        if "constrained" in domain_clean:
            print(f"[SKIP] Dominio constrained ignorato: {domain}")
            continue

        case_out = outputs_root / domain_clean
        case_out.mkdir(parents=True, exist_ok=True)

        print(f"\n--- [{domain_clean.upper()}] {problem_path.name} + {plan_path.name} ---")

        if not problem_path.exists():
            print(f"[ERRORE] File problema non trovato: {problem_path}")
            continue
        if not plan_path.exists():
            print(f"[ERRORE] File piano non trovato: {plan_path}")
            continue

        # STEP 1: Preprocessing
        preprocessor = get_preprocessor(domain_clean, project_dir=ROOT)
        bundle = preprocessor.process_bundle(
            domain_name=domain_clean,
            problem_path=problem_path,
            plan_path=plan_path,
            output_dir=case_out,
        )
        processed_problem = bundle.get("problem_out")
        processed_plan = bundle.get("plan_out")

        if not processed_problem or not processed_plan:
            print(f"[ERRORE] Output Step 1 incompleto per {domain_clean}: {bundle}")
            continue

        # STEP 2: Validazione
        metrics = run_step2_metric(
            domain=domain_clean,
            processed_problem_path=processed_problem,
            processed_plan_path=processed_plan,
        )

        # STEP 3: Estrazione fluenti dal PDDL trasformato
        proc_pddl_text = Path(processed_problem).read_text(encoding="utf-8")
        fluents_data = extract_init_and_goal_fluents(proc_pddl_text)
        init_fluents = fluents_data["init"]
        goal_fluents = fluents_data["goal"]

        record = {
            "domain": domain_clean,
            "problem_in": str(problem_path),
            "plan_in": str(plan_path),
            "problem_out": processed_problem,
            "plan_out": processed_plan,
            "mapping": bundle.get("mapping", {}),
            "valid": metrics["valid"],
            "reached_goal": metrics["reached_goal"],
            "reward": metrics["reward"],
            "violated_preconditions": metrics["violated_preconditions"],
            "has_cycle": metrics["has_cycle"],
            "cannot_end": metrics["cannot_end"],
            "init_fluents": init_fluents,
            "goal_fluents": goal_fluents,
        }
        reports.append(record)

        print(f"  Processed problem : {processed_problem}")
        print(f"  Processed plan    : {processed_plan}")
        print(f"  Valid             : {record['valid']}")
        print(f"  Reached goal      : {record['reached_goal']}")
        print(f"  Reward            : {record['reward']}")
        print(f"  Violated precond. : {record['violated_preconditions']}")
        print(f"  Has cycle         : {record['has_cycle']} | Cannot end: {record['cannot_end']}")
        print(f"  Init fluents ({len(init_fluents)}) : {init_fluents[:5]}")
        print(f"  Goal fluents ({len(goal_fluents)}) : {goal_fluents}")

        if record["violated_preconditions"] or not record["valid"]:
            print("  [DEBUG] payload :", metrics.get("payload"))
            print("  [DEBUG] parsed  :", metrics.get("parsed"))

    return reports


if __name__ == "__main__":
    inputs_dir = ROOT / "preprocessing" / "inputs"

    test_cases = [
        ("sokoban", inputs_dir / "sokoban.pddl", inputs_dir / "sokoban.plan"),
        ("gridworld", inputs_dir / "gridworld.pddl", inputs_dir / "gridworld.plan"),
        ("goldminer", inputs_dir / "goldminer.pddl", inputs_dir / "goldminer.plan"),
    ]

    run_baby_orchestrator(test_cases)
