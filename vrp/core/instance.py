from dataclasses import dataclass, field
from typing import Any, Literal
from functools import cached_property
import math, random

#_________________________ VARIAÇÕES ___________________________________
@dataclass(frozen=True)
class TimeWindows:
    ready: list[float]        # por nó (depósito incluso)
    due: list[float]
    service_time: list[float]
    travel_time: list[list] # travel_time pode vir de dist / velocidade, ou ser info própria
    tw_type: Literal["soft", "hard"] = "hard" #se for soft tinha q ter as penalidades (poderia dazer tbm hard: bool = True)

    def t(self, i: int, j: int) -> float:
            return self.travel_time[i][j] + self.service_time[i] #t_ij = deslocamento de i a j + serviço em i

def travel_from_dist(dist, speed=1.0):
    return [[d / speed for d in row] for row in dist]

@dataclass(frozen=True)
class MultiDepot:
    depots: list[tuple[int, int]]
    vehicle_depot: list[int]  # acessado com indices do veículos, conteúdo é índice do depósito

@dataclass(frozen=True)
class HeteroFleet:
    capacities: list[float]            # por veículo
    fixed_costs: list[float] | None = None   # None = sem custo fixo

#__________________________ BASE _______________________________
@dataclass
class Instance():
    name: str

    coords: list[tuple[int, int]]
    demand: list[int]
    capacity: float
    k_vehicles: int
    n_clients: int

    slack: float | None
    seed: Any
    rounded: bool = True               # True = convenção TSPLIB/CVRPLIB (EUC_2D)
    known_best: float | None = None         #otimos encontrados, para instâncias de benchmark

    depots: list[int] = field(default_factory=lambda: [0])  #indice dos depots em coords e demand
    #depot_position: Literal["center", "corner", "random"] = "center" # alguns artigos usam para comparar resultados, verificar necessidade dps

    #extensões
    tw: TimeWindows | None = None
    multidepot: MultiDepot | None = None
    fleet: HeteroFleet | None = None


    def __post_init__(self):

        assert len(self.coords) == len(self.demand) == self.n_clients + 1

        if self.fleet and len(self.fleet.capacities) != self.k_vehicles:
            raise ValueError("capacities deve ter k_vehicles entradas")

        if self.tw and len(self.tw.ready) != len(self.coords):
            raise ValueError("janelas devem cobrir todos os nós")

    @property
    def features(self) -> set[str]:
        '''Variações do vrp aplicadas'''
        return {n for n in ("tw", "multidepot", "fleet") if getattr(self, n) is not None}

    @cached_property
    def dist(self):
        '''Matriz (n+1) por (n+1) de distâncias Euclideanas entre vértices.'''
        def d(a, b):
            h = math.hypot(a[0] - b[0], a[1] - b[1])
            return int(h + 0.5) if self.rounded else h
        return [[d(a, b) for b in self.coords] for a in self.coords]

    def cap_of(self, k: int) -> float:
        return self.fleet.capacities[k] if self.fleet else self.capacity



#_______________________ GERAR INSTANCIAS _________________________

def random_instance(n: int, K:int, seed:Any=0, grid:int=100, max_demand:int=50, slack:float=1.5):
    '''Gera instancia para N clientes, K veículos, CVRP básico'''

    rng = random.Random(seed)

    coords = [(0,0)] + [(rng.randint(-grid, grid), rng.randint(-grid, grid))
                        for _ in range(n)]
    demand = [0] + [rng.randint(1, max_demand) for _ in range(n)]

    assert(len(coords) == len(demand) == n + 1)
    assert(demand[0] == 0) #depósito não tem demanda
    assert(coords[0] == (0,0)) #depósito sempre está na posição 0,0    não precisa ser obrigatório, posso fazer opções de instancias com depósito no centro, borda ou aleatório, e usar o assert só quando for no centro ou borda
    assert(max(demand) <= max_demand)

    capacity = max(math.ceil(slack * sum(demand) / K), max(demand)) #definir capacidade, maximo entre a maior demeanda e a demanda total / frota * slack

    assert sum(demand) <= capacity*K #garantir que a instancia seja factível

    return Instance(f"rand_n{n}_K{K}_s{seed}", coords, demand, capacity, K, n, slack, seed)

def make(n, K, seed):
    return random_instance(n, K, seed=seed)