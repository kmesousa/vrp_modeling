from dataclasses import dataclass, field, fields, replace, MISSING
from typing import Literal
import settings

@dataclass(frozen=True)
class ModelOptions:
    """Opções que mudam como o modelo é construído."""
    objective: Literal["min-sum", "max-min"] = "min-sum"            #VERIFICAR
    capacitated: bool = True
    subtour_method: Literal["mtz", "dfj"] = "mtz"                   #VERIFICAR
    subtour: bool = True
    exact_k: bool = False


@dataclass(frozen=True)
class HeuristicOptions:
    '''Opções para solução com heurísitcas'''
    first_solution: settings.FIRST_SOLUTION = "SAVINGS"
    metaheuristic: settings.METAHEURISTIC = "GUIDED_LOCAL_SEARCH"

@dataclass(frozen=True)
class RunConfig:
    '''Configurações de como o modelo será solucionado'''
    model: Literal["dfj_3i", "mtz_3i", "tw", "routing"] = "mtz_3i"                           #VERIFICAR
    solver: Literal["pulp-cbc","pulp-gurobi", "gurobipy", "ortools-routing"] = "pulp-cbc"    #VERIFICAR
    time_limit: int | None = 60 # em segundos (obs. heurisitcas precisam de time limit)

    options: ModelOptions = field(default_factory=ModelOptions)
    heuristic: HeuristicOptions | None = None

    def with_options(self, **kw) -> "RunConfig":
        """Cópia com algumas opções do modelo trocadas."""
        return replace(self, options=replace(self.options, **kw))

    def with_heuristic(self, **kw) -> "RunConfig":
        """Cópia com opções da heurística trocadas (parte do padrão se ainda não havia)."""
        base = self.heuristic or HeuristicOptions()
        return replace(self, heuristic=replace(base, **kw))

    def changed(self) -> dict:
        '''Configurações diferentes do padrão'''
        def _default(f):
                return f.default_factory() if f.default_factory is not MISSING else f.default
        return {f.name: getattr(self, f.name)
                for f in fields(self)                                # type: ignore
                if getattr(self, f.name) != _default(f)}

    @property
    def name(self) -> str:
        """Nome legível: mostra o que foge do padrão em options, além das heurísisticas."""
        name = [f"{f.name}={getattr(self.options, f.name)}"
             for f in fields(self.options)
             if getattr(self.options, f.name) != f.default]
        if self.heuristic is not None:
            name += [f"{f.name}={getattr(self.heuristic, f.name)}"
                                for f in fields(self.heuristic)]

        return self.model + (" " + ", ".join(name) if name else "")

    def __post_init__(self): #validações (incompleto !)
        routing = (self.solver == "ortools-routing")

        if routing and self.heuristic is None:
            # dataclass frozen: precisa do object.__setattr__ dentro do __post_init__
            object.__setattr__(self, "heuristic", HeuristicOptions())

        if not routing and self.heuristic is not None:
            raise ValueError("heuristic só é válido com solver='ortools-routing'")

        if routing != (self.model == "routing"):
            raise ValueError("model='routing' e solver='ortools-routing' andam juntos")

        if self.heuristic is not None and self.time_limit is None:
            raise ValueError ("heuristica exige time limit")