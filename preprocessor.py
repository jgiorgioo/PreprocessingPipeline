import random
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class BasePDDLPreprocessor(ABC):
    def __init__(self, project_dir: str | Path = "."):
        self.project_dir = Path(project_dir)

    @property
    @abstractmethod
    def domain_name(self) -> str:
        pass

    @abstractmethod
    def get_rules(self) -> dict[str, Any]:
        pass

    def _strip_comments(self, text: str) -> str:
        return "\n".join(line.split(";", 1)[0] for line in text.splitlines())

    def _extract_ids(self, text: str, pattern: str) -> list[int]:
        return sorted({int(m) for m in re.findall(pattern, text, flags=re.IGNORECASE)})

    def _pool_map(self, prefix: str, ids: list[int], pool_max: int) -> dict[str, str]:
        if not ids:
            return {}
        n = len(ids)
        upper = pool_max if pool_max >= 2 * n else 2 * n
        sampled = random.sample(range(0, upper + 1), n)
        return {f"{prefix.lower()}{old}": f"{prefix.lower()}{new}" for old, new in zip(ids, sampled)}

    def build_instance_transform(self, contents: list[str]) -> dict[str, Any]:
        """Costruisce un dizionario di trasformazione dedicato a una singola tupla (problema, piano, dominio)."""
        code = "\n".join(self._strip_comments(c) for c in contents if c)
        rules = self.get_rules()

        offsets: dict[str, int] = dict(rules.get("offsets", {}))
        symbol_map: dict[str, str] = {}

        for prefix, (pat, offset) in rules.get("cell_offset", {}).items():
            p_low = prefix.lower()
            for i in self._extract_ids(code, pat):
                symbol_map[f"{p_low}{i}"] = f"{p_low}{i + offset}"

        for prefix, (pat, pool_max) in rules.get("pool_sample", {}).items():
            symbol_map.update(self._pool_map(prefix, self._extract_ids(code, pat), pool_max))

        pair_rules = list(rules.get("pair_offset", []))

        return {
            "domain": self.domain_name,
            "offsets": offsets,
            "symbol_map": symbol_map,
            "pair_rules": pair_rules,
        }

    def _apply_to_line(self, line: str, transform_spec: dict[str, Any]) -> str:
        for pat, dr, dc, fmt in transform_spec.get("pair_rules", []):
            line = re.sub(
                pat,
                lambda m, _dr=dr, _dc=dc, _fmt=fmt: _fmt(int(m.group(1)) + _dr, int(m.group(2)) + _dc),
                line,
                flags=re.IGNORECASE,
            )

        symbol_map: dict[str, str] = transform_spec.get("symbol_map", {})
        if symbol_map:
            keys = "|".join(re.escape(k) for k in sorted(symbol_map, key=len, reverse=True))
            sym_re = re.compile(rf"(?<![A-Za-z0-9_-])({keys})(?![A-Za-z0-9_-])", flags=re.IGNORECASE)
            line = sym_re.sub(lambda m: symbol_map[m.group(1).lower()], line)

        return line

    def apply_to_text(self, content: str, transform_spec: dict[str, Any]) -> str:
        out = []
        for line in content.splitlines():
            if ";" in line:
                code_p, comm_p = line.split(";", 1)
                out.append(f"{self._apply_to_line(code_p, transform_spec)};{comm_p}")
            else:
                out.append(self._apply_to_line(line, transform_spec))
        return "\n".join(out) + ("\n" if content.endswith("\n") else "")

    def _save_processed(
        self,
        file_path: str | Path | None,
        transform_spec: dict[str, Any],
        output_dir: str | Path | None = None,
    ) -> str | None:
        if not file_path:
            return None
        src = Path(file_path)
        if not src.exists():
            return None

        target_dir = Path(output_dir) if output_dir else src.parent
        target_dir.mkdir(parents=True, exist_ok=True)
        dst = target_dir / f"processed_{src.name}"
        dst.write_text(
            self.apply_to_text(src.read_text(encoding="utf-8"), transform_spec),
            encoding="utf-8",
        )
        return str(dst)

    def process_bundle(
        self,
        domain_name: str | None = None,
        problem_path: str | Path = "",
        domain_path: str | Path | None = None,
        plan_path: str | Path | None = None,
        output_dir: str | Path | None = None,
    ) -> dict[str, Any]:
        texts: list[str] = []
        if problem_path and Path(problem_path).exists():
            texts.append(Path(problem_path).read_text(encoding="utf-8"))
        if domain_path and Path(domain_path).exists():
            texts.append(Path(domain_path).read_text(encoding="utf-8"))
        if plan_path and Path(plan_path).exists():
            texts.append(Path(plan_path).read_text(encoding="utf-8"))

        # Dizionario generato appositamente per questa tupla di file
        transform_spec = self.build_instance_transform(texts)

        return {
            "domain": domain_name or self.domain_name,
            "transform": transform_spec,
            "mapping": transform_spec["symbol_map"],
            "problem_out": self._save_processed(problem_path, transform_spec, output_dir=output_dir),
            "domain_out": self._save_processed(domain_path, transform_spec, output_dir=output_dir),
            "plan_out": self._save_processed(plan_path, transform_spec, output_dir=output_dir),
        }


class SokobanPreprocessor(BasePDDLPreprocessor):
    @property
    def domain_name(self) -> str:
        return "sokoban"

    def get_rules(self) -> dict[str, Any]:
        dr = random.randint(0, 10)
        dc = random.randint(0, 10)
        return {
            "offsets": {"dr": dr, "dc": dc},
            "cell_offset": {},
            "pool_sample": {
                "box": (r"\bbox(\d+)\b", 0),
            },
            "pair_offset": [
                (r"\bloc-(\d+)-(\d+)\b", dr, dc, lambda r, c: f"loc-{r}-{c}"),
            ],
        }


class GridworldPreprocessor(BasePDDLPreprocessor):
    @property
    def domain_name(self) -> str:
        return "gridworld"

    def get_rules(self) -> dict[str, Any]:
        p_offset = random.randint(0, 10)
        return {
            "offsets": {"p_offset": p_offset},
            "cell_offset": {
                "p": (r"\bp(\d+)\b", p_offset),
            },
            "pool_sample": {
                "key": (r"\bkey(\d+)\b", 0),
                "shape": (r"\bshape(\d+)\b", 0),
            },
            "pair_offset": [],
        }


class GoldminerPreprocessor(BasePDDLPreprocessor):
    @property
    def domain_name(self) -> str:
        return "goldminer"

    def get_rules(self) -> dict[str, Any]:
        dr = random.randint(0, 10)
        dc = random.randint(0, 10)
        return {
            "offsets": {"dr": dr, "dc": dc},
            "cell_offset": {},
            "pool_sample": {},
            "pair_offset": [
                (r"\bf(\d+)-(\d+)f\b", dr, dc, lambda r, c: f"f{r}-{c}f"),
            ],
        }


_DOMAIN_PREPROCESSORS: dict[str, type[BasePDDLPreprocessor]] = {
    "sokoban": SokobanPreprocessor,
    "gridworld": GridworldPreprocessor,
    "goldminer": GoldminerPreprocessor,
}


def get_preprocessor(domain_name: str, project_dir: str | Path = ".") -> BasePDDLPreprocessor:
    key = domain_name.strip().lower()
    cls = _DOMAIN_PREPROCESSORS.get(key)
    if cls is None:
        raise ValueError(
            f"Dominio non supportato: '{domain_name}'. Domini ammessi: {sorted(_DOMAIN_PREPROCESSORS)}"
        )
    return cls(project_dir=str(project_dir))


def run_on_tuples(
    tuples: list[dict[str, Any]],
    project_dir: str | Path = ".",
) -> list[dict[str, Any]]:
    """Esegue il preprocessing su una lista di tuple {'domain', 'problem', 'plan', 'domain_file'?, 'output_dir'?}."""
    results: list[dict[str, Any]] = []
    for item in tuples:
        proc = get_preprocessor(item["domain"], project_dir=project_dir)
        res = proc.process_bundle(
            domain_name=item["domain"],
            problem_path=item["problem"],
            domain_path=item.get("domain_file"),
            plan_path=item.get("plan"),
            output_dir=item.get("output_dir"),
        )
        results.append(res)
    return results
