import re
from typing import Any


def _clean_text(text: str) -> str:
    """Rimuove parentesi, normalizza gli spazi e porta in minuscolo."""
    cleaned = re.sub(r"[()]", " ", text).strip()
    return re.sub(r"\s+", " ", cleaned).lower()


def sort_and_join_fluents(fluents: list[str], sep: str = " ") -> str:
    """Ordina i fluenti in ordine alfabetico (senza duplicati) e li unisce con `sep`."""
    cleaned = sorted({_clean_text(f) for f in fluents if f and _clean_text(f)})
    return sep.join(cleaned)


def format_actions(actions: list[str] | str) -> str:
    """
    Normalizza la sequenza di azioni (da lista di stringhe o testo di un .plan)
    in un'unica stringa separata da spazi, senza commenti `;` né parentesi.
    """
    lines = actions.splitlines() if isinstance(actions, str) else actions
    steps: list[str] = []

    for line in lines:
        no_comment = line.split(";", 1)[0]
        norm = _clean_text(no_comment)
        if norm:
            steps.append(norm)

    return " ".join(steps)


def build_prompt(state_fluents: list[str], goal_fluents: list[str]) -> str:
    """Costruisce il prompt `<|startofplan|> <stato> <|goals|> <goals> <|actions|>`."""
    init_str = sort_and_join_fluents(state_fluents)
    goals_str = sort_and_join_fluents(goal_fluents)
    return f"<|startofplan|> {init_str} <|goals|> {goals_str} <|actions|>"


def build_train_text(
    state_fluents: list[str],
    goal_fluents: list[str],
    actions: list[str] | str,
) -> str:
    """Costruisce la sequenza completa per il training con `<|endofplan|>`."""
    prompt_str = build_prompt(state_fluents, goal_fluents)
    actions_str = format_actions(actions)
    return f"{prompt_str} {actions_str} <|endofplan|>".strip()


def make_hf_record(
    *,
    name: str,
    domain: str,
    state_fluents: list[str],
    goal_fluents: list[str],
    actions: list[str] | str,
    is_intermediate_start: bool = False,
    intermediate_step: int = 0,
) -> dict[str, Any]:
    """
    Crea il record pronto per il dataset Hugging Face e compatibile con `trainer.py`.
    """
    init_sorted = sort_and_join_fluents(state_fluents)
    goals_sorted = sort_and_join_fluents(goal_fluents)
    actions_formatted = format_actions(actions)
    prompt_str = f"<|startofplan|> {init_sorted} <|goals|> {goals_sorted} <|actions|>"
    train_text_str = f"{prompt_str} {actions_formatted} <|endofplan|>".strip()

    return {
        "name": name,
        "domain": domain.strip().lower(),
        "initial_state": init_sorted,
        "goals": goals_sorted,
        "actions": actions_formatted,
        "prompt": prompt_str,
        "train_text": train_text_str,
        "is_intermediate_start": bool(is_intermediate_start),
        "intermediate_step": int(intermediate_step),
    }
