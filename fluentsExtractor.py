from pathlib import Path


def _strip_comments(text: str) -> str:
    return "\n".join(line.split(";", 1)[0] for line in text.splitlines())


def _tokenize_sexpr(text: str) -> list[str]:
    spaced = text.replace("(", " ( ").replace(")", " ) ")
    return spaced.split()


def _extract_section_tokens(tokens: list[str], section_name: str) -> list[str]:
    target = section_name.lower()
    i = 0
    n = len(tokens)
    while i < n:
        if tokens[i] == "(" and i + 1 < n and tokens[i + 1].lower() == target:
            depth = 1
            j = i + 2
            start = j
            while j < n and depth > 0:
                if tokens[j] == "(":
                    depth += 1
                elif tokens[j] == ")":
                    depth -= 1
                j += 1
            return tokens[start : j - 1]
        i += 1
    return []


def _tokens_to_atoms(section_tokens: list[str], lowercase: bool = True) -> list[str]:
    atoms: list[str] = []
    stack: list[list[str]] = []
    logical_ops = {"and", "or", "not", "imply", "exists", "forall"}

    for tok in section_tokens:
        val = tok.lower() if lowercase else tok
        if val == "(":
            stack.append([])
        elif val == ")":
            if stack:
                group = stack.pop()
                if not group:
                    continue
                if group[0].lower() in logical_ops:
                    continue
                atoms.append(" ".join(group))
        else:
            if stack:
                stack[-1].append(val)

    return atoms


def extract_fluents_from_text(
    pddl_text: str,
    section: str = ":init",
    lowercase: bool = True,
    deduplicate: bool = True,
) -> list[str]:
    """Estrae i fluenti da una sezione PDDL (es. ':init' o ':goal') come lista di stringhe."""
    cleaned = _strip_comments(pddl_text)
    tokens = _tokenize_sexpr(cleaned)
    sec_tokens = _extract_section_tokens(tokens, section)
    atoms = _tokens_to_atoms(sec_tokens, lowercase=lowercase)
    if deduplicate:
        return list(dict.fromkeys(atoms))
    return atoms


def extract_fluents_from_file(
    pddl_path: str | Path,
    section: str = ":init",
    lowercase: bool = True,
    deduplicate: bool = True,
) -> list[str]:
    """Legge un file PDDL da disco ed estrae i fluenti della sezione richiesta."""
    text = Path(pddl_path).read_text(encoding="utf-8")
    return extract_fluents_from_text(
        text,
        section=section,
        lowercase=lowercase,
        deduplicate=deduplicate,
    )


def extract_init_and_goal_fluents(
    pddl_text: str,
    lowercase: bool = True,
    deduplicate: bool = True,
) -> dict[str, list[str]]:
    """Restituisce in un solo passaggio i fluenti di ':init' e ':goal'."""
    return {
        "init": extract_fluents_from_text(
            pddl_text, section=":init", lowercase=lowercase, deduplicate=deduplicate
        ),
        "goal": extract_fluents_from_text(
            pddl_text, section=":goal", lowercase=lowercase, deduplicate=deduplicate
        ),
    }
