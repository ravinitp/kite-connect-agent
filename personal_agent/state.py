from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class AgentState:
    # symbol -> {"buy_gtt_id": int|None, "sell_gtt_id": int|None, "updated_at": iso}
    symbols: dict[str, dict[str, Any]] = field(default_factory=dict)

    @classmethod
    def load(cls, state_dir: str) -> "AgentState":
        Path(state_dir).mkdir(parents=True, exist_ok=True)
        path = Path(state_dir) / "state.json"
        if not path.exists():
            return cls()
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return cls(symbols=data.get("symbols", {}))

    def save(self, state_dir: str) -> None:
        Path(state_dir).mkdir(parents=True, exist_ok=True)
        path = Path(state_dir) / "state.json"
        tmp = Path(state_dir) / f".state.{os.getpid()}.tmp"
        data = {"symbols": self.symbols, "saved_at": _utc_now_iso()}
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, sort_keys=True)
        tmp.replace(path)

    def ensure_symbol(self, symbol: str) -> dict[str, Any]:
        entry = self.symbols.get(symbol)
        if entry is None:
            entry = {"buy_gtt_id": None, "sell_gtt_id": None, "updated_at": None}
            self.symbols[symbol] = entry
        return entry

    def mark_updated(self, symbol: str) -> None:
        self.ensure_symbol(symbol)["updated_at"] = _utc_now_iso()

