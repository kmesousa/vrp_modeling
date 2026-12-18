from dataclasses import replace

from pulp import LpSolveStatus, value
import pulp

from instance import Instance, TimeWindows, travel_from_dist
from runConfig import ModelOptions
from exact_methods.pulp_model import build
from solution import check_tw, arcs_to_routes


def make(coords, demand, capacity, k, tw=None, service=1.0):
    '''Instance pequena. tw = (ready, due) por nó (depósito incluso) ou None para CVRP puro.'''
    n = len(coords) - 1
    inst = Instance(name="mini", coords=coords, demand=[0, *demand], capacity=capacity,
                    k_vehicles=k, n_clients=n, slack=None, seed=None, rounded=True)
    if tw is None:
        return inst
    ready, due = tw
    janelas = TimeWindows(ready, due, [0.0] + [service] * n, travel_from_dist(inst.dist))
    return replace(inst, tw=janelas)       # replace refaz o __post_init__ com tw


def resolver(inst, **opt):
    '''Monta, resolve e devolve (objetivo, rotas), ou (None, None) se não for ótimo.'''
    options = ModelOptions(exact_k=False, capacitated=True, subtour=True, **opt)
    prob, extract = build(inst, options)
    stats = prob.solve((pulp.GUROBI(msg=False, timeLimit=60)))                   # solver padrão; troque pelo que você usa (COIN_CMD, HiGHS...)
    if stats.status != LpSolveStatus.Optimal:
        return None, None
    return value(prob.objective), arcs_to_routes(extract())


def igual(a, b):
    return a is not None and b is not None and abs(a - b) < 1e-6


# ---------------------------------------------------------------------------------
# Caso 1: grade com 5 clientes, 2 veículos. Janelas largas não podem mudar nada:
# MTZ, DFJ e TW devem dar o mesmo custo, e as rotas devem passar no check_tw.
# ---------------------------------------------------------------------------------
coords2 = [(0, 0), (10, 0), (20, 0), (0, 10), (0, 20), (10, 10)]
dem = [1, 1, 1, 1, 1]
janela_larga = ([0] * 6, [1000] * 6)

c_mtz, _ = resolver(make(coords2, dem, 3, 2), subtour_method="mtz")
c_dfj, _ = resolver(make(coords2, dem, 3, 2), subtour_method="dfj")
c_tw, r_tw = resolver(make(coords2, dem, 3, 2, tw=janela_larga), subtour_method="mtz")
print("\njanelas largas, mesmo resultado em mtz, dfj e com tw  \nmtz:", c_mtz, " dfj:", c_dfj, " tw largo:", c_tw, r_tw, "\n")
assert igual(c_mtz, c_dfj), "MTZ e DFJ divergem: problema no add_core ou nos subciclos"
assert igual(c_mtz, c_tw), "TW com janelas largas diverge do CVRP: problema no add_timewindows"
assert check_tw(r_tw, make(coords2, dem, 3, 2, tw=janela_larga))

# ---------------------------------------------------------------------------------
# Caso 2: linha com 3 clientes em x = 10, 20, 30, 1 veículo, serviço 1 em cada cliente.
#   sem janelas: custo 60 (ex.: ordem 1,2,3)
#   due[3] = 30 só permite o cliente 3 em primeiro (chega em 30);
#   due[1] = 51 só permite o cliente 1 em segundo (chega em 30+1+20 = 51)
#   => única ordem viável é 3,1,2 com custo 30 + 20 + 10 + 20 = 80
# ---------------------------------------------------------------------------------
coords2 = [(0, 0), (10, 0), (20, 0), (30, 0)]
dem2 = [1, 1, 1]
janela_apertada = ([0, 0, 0, 0], [1000, 51, 1000, 30])
janela_inviavel = ([0, 0, 0, 0], [1000, 51, 1000, 29])        # nem indo direto ao 3 dá tempo

c0, r0 = resolver(make(coords2, dem2, 3, 1))
c1, r1 = resolver(make(coords2, dem2, 3, 1, tw=janela_apertada))
c2, _ = resolver(make(coords2, dem2, 3, 1, tw=janela_inviavel))
print("linha  sem tw:", c0, r0, " tw apertado:", c1, r1, " tw inviável:", c2)
assert igual(c0, 60)
assert igual(c1, 80) and r1 == [[3, 1, 2]], "janelas apertadas deveriam forçar a ordem 3,1,2"
assert c0 <= c1 if c0 and c1 else True
assert check_tw(r1, make(coords2, dem2, 3, 1, tw=janela_apertada))
assert c2 is None, "com due[3] = 29 o modelo deveria ser inviável"

print("ok")

# ---------------------------------------------------------------------------------
# Caso 2: 