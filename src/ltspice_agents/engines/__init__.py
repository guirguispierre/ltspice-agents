from .base import Engine, EngineInfo, RunResult
from .ngspice import NgSpiceEngine
from .ltspice import LTspiceEngine

ENGINES = [NgSpiceEngine, LTspiceEngine]


def discover_engines() -> list[EngineInfo]:
    out = []
    for cls in ENGINES:
        eng = cls()
        out.append(eng.info())
    return out


def get_engine(name: str | None) -> Engine | None:
    engines = {e.info().id: e for e in (cls() for cls in ENGINES)}
    if name:
        eng = engines.get(name)
        return eng if eng and eng.info().available else None
    for eng in engines.values():
        if eng.info().available:
            return eng
    return None
