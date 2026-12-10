import re
import sys
from pathlib import Path
from typing import Any

VALIDATION_DIR = str(Path(__file__).resolve().parent)
if VALIDATION_DIR not in sys.path:
    sys.path.insert(0, VALIDATION_DIR)

from metric import calculate_reward, check_conditions, parse_problem


def _strip_comments(text: str) -> str:
    """Rimuove i commenti che iniziano con ';'."""
    return "\n".join(line.split(";", 1)[0] for line in text.splitlines())


def _extract_balanced_section(pddl_text: str, section_name: str) -> str:
    """Estrae il contenuto interno di una sezione come (:init ...) o (:goal ...)."""
    match = re.search(rf"\(\s*:{re.escape(section_name)}\b", pddl_text, flags=re.IGNORECASE)
    if not match:
        return ""

    depth = 0
    started = False
    chars: list[str] = []

    for ch in pddl_text[match.start() :]:
        if ch == "(":
            depth += 1
            started = True
        elif ch == ")":
            depth -= 1

        if started:
            chars.append(ch)

        if started and depth == 0:
            break

    block = "".join(chars)
    inner = re.sub(rf"^\(\s*:{re.escape(section_name)}\b", "", block.strip(), flags=re.IGNORECASE)
    return inner[:-1].strip() if inner.endswith(")") else inner


def _atoms_to_flat_text(section_body: str) -> str:
    """Trasforma '(at-robot loc-1-1) (clear loc-1-2)' in 'at-robot loc-1-1 clear loc-1-2'."""
    atoms = re.findall(r"\([^()]+\)", section_body)
    cleaned = [re.sub(r"\s+", " ", atom.strip("() ").strip()) for atom in atoms]
    return " ".join(item for item in cleaned if item)


def _plan_file_to_flat_text(plan_path: str | Path) -> str:
    """Converte un file .plan in una stringa unica di azioni separate da spazi."""
    raw = _strip_comments(Path(plan_path).read_text(encoding="utf-8"))
    steps: list[str] = []

    for line in raw.splitlines():
        normalized = re.sub(r"\s+", " ", re.sub(r"[()]", " ", line).strip())
        if normalized:
            steps.append(normalized)

    return " ".join(steps)


def normalize_domain_name(domain: str) -> str:
    """Restituisce il nome intero del dominio atteso da metric.py."""
    key = domain.strip().lower()
    allowed = {"sokoban", "gridworld", "goldminer"}
    if key not in allowed:
        raise ValueError(f"Dominio non supportato: '{domain}'. Domini ammessi: {sorted(allowed)}")
    return key


def build_metric_input(
    processed_problem_path: str | Path,
    processed_plan_path: str | Path,
) -> dict[str, str]:
    """Costruisce il payload {'input': ..., 'actions': ...} atteso da metric.py."""
    clean_problem = _strip_comments(Path(processed_problem_path).read_text(encoding="utf-8"))

    init_text = _atoms_to_flat_text(_extract_balanced_section(clean_problem, "init"))
    goal_text = _atoms_to_flat_text(_extract_balanced_section(clean_problem, "goal"))
    actions_text = _plan_file_to_flat_text(processed_plan_path)

    return {
        "input": f"<|startofplan|> {init_text} <|goals|> {goal_text} <|actions|>",
        "actions": actions_text,
    }


def run_step2_metric(
    domain: str,
    processed_problem_path: str | Path,
    processed_plan_path: str | Path,
) -> dict[str, Any]:
    """Esegue parse_problem, calculate_reward e check_conditions su un'istanza preprocessata."""
    domain_key = normalize_domain_name(domain)
    payload = build_metric_input(processed_problem_path, processed_plan_path)

    parsed = parse_problem(payload, domain_key)
    reward = calculate_reward(payload, domain_key)
    violated_preconditions, has_cycle, cannot_end, reached_goal = check_conditions(payload, domain_key)

    return {
        "domain": domain_key,
        "valid": bool(parsed[0]) and bool(reached_goal),
        "reached_goal": bool(reached_goal),
        "reward": reward,
        "violated_preconditions": violated_preconditions,
        "has_cycle": has_cycle,
        "cannot_end": cannot_end,
        "payload": payload,
        "parsed": parsed,
    }
