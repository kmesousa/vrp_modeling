from collections.abc import Callable
from itertools import combinations

from pulp import LpProblem, LpMinimize, LpBinary, lpSum

from instance import Instance
from runConfig import ModelOptions

# Vértices do modelo (depósito duplicado, D = 1):
#   0         saída do depósito
#   1..n      clientes
#   n + 1     chegada no depósito (cópia do 0; a Instance não conhece)
#
# variação nova: add_xxx(prob, inst, options, x) e chame em build().
# build() decide quais blocos entram, olhando inst.tw / options.


def _orig(v: int, n: int) -> int:
    '''índice do vértice na Instance (a cópia n+1 do depósito volta a ser 0)'''
    return 0 if v == n + 1 else v


def _origens(n: int) -> list[int]:
    '''vértices de onde pode sair um arco'''
    return [0, *range(1, n + 1)]


def _destinos(n: int) -> list[int]:
    '''vértices onde pode chegar um arco'''
    return [*range(1, n + 1), n + 1]


def add_core(prob: LpProblem, inst: Instance, options: ModelOptions) -> dict:
    '''núcleo comum a todas as variações: (3.1) a (3.6) e (3.9). Devolve x[i, j, k]'''
    n, K, Q = inst.n_clients, inst.k_vehicles, inst.capacity
    c, q = inst.dist, inst.demand
    N, KS = range(1, n + 1), range(K)
    ORIG, DEST = _origens(n), _destinos(n)

    # # (3.9) não existe arco que entra em 0, nem que sai de n+1
    # x = prob.add_variable_dicts(
    #     "x", [(i, j, k) for k in KS for i in ORIG for j in DEST if i != j], cat=LpBinary)

    x = prob.add_variable_dicts(
    "x", [(i, j, k) for k in KS for i in ORIG for j in DEST
          if i != j and not (i == 0 and j == n + 1)],      # sem arco de rota vazia (0 -> n+1)
    cat=LpBinary)

    prob += lpSum(c[i][_orig(j, n)] * x[i, j, k] for (i, j, k) in x)       # (3.1)

    for i in N:             # (3.2) cada cliente é atendido exatamente uma vez
        prob += lpSum(x[i, j, k] for k in KS for j in DEST if j != i) == 1

    for k in KS:
        saida = lpSum(x[0, j, k] for j in N)
        prob += (saida == 1) if options.exact_k else (saida <= 1)           # (3.4)
        prob += lpSum(x[i, n + 1, k] for i in N) == saida                   # (3.6)

        for h in N:         # (3.5) quem entra no cliente h também sai dele
            prob += (lpSum(x[i, h, k] for i in ORIG if i != h)
                     == lpSum(x[h, j, k] for j in DEST if j != h))

        if options.capacitated:     # (3.3)
            prob += lpSum(q[i] * x[i, j, k] for i in N for j in DEST if j != i) <= Q

    return x


# ---- eliminação de subciclos (mutuamente exclusivas) ----------------------------------

def add_mtz(prob: LpProblem, inst: Instance, options: ModelOptions, x: dict) -> None:
    '''MTZ: n variáveis de ordem + n(n-1) restrições'''
    n, KS = inst.n_clients, range(inst.k_vehicles)
    N = range(1, n + 1)
    u = prob.add_variable_dicts("u", list(N), lowBound=1, upBound=n)    # posição do cliente na rota
    for i in N:
        for j in N:
            if i != j:
                # se algum veículo vai de i para j, então u[j] >= u[i] + 1
                prob += u[i] - u[j] + n * lpSum(x[i, j, k] for k in KS) <= n - 1


def add_dfj(prob: LpProblem, inst: Instance, options: ModelOptions, x: dict) -> None:
    '''DFJ explícito: 2^n - n - 1 restrições'''
    n, KS = inst.n_clients, range(inst.k_vehicles)
    N = range(1, n + 1)
    for r in range(2, n + 1):
        for S in combinations(N, r):
            prob += lpSum(x[i, j, k] for k in KS for i in S for j in S
                          if i != j) <= len(S) - 1


SUBTOUR: dict[str, Callable] = {"mtz": add_mtz, "dfj": add_dfj}


# ---- time windows ---------------------------------------------------------------------

def add_timewindows(prob: LpProblem, inst: Instance, options: ModelOptions, x: dict) -> None:
    '''janelas de tempo: (3.7) linearizada com big-M e (3.8).
    Também elimina subciclos, desde que t_ij > 0 entre clientes.'''
    tw = inst.tw
    n, KS = inst.n_clients, range(inst.k_vehicles)
    N, V = range(1, n + 1), range(n + 2)

    if(tw):
        a = [*tw.ready, tw.ready[0]]        # a_i; o vértice n+1 copia a janela do depósito
        b = [*tw.due, tw.due[0]]            # b_i

        def t(i: int, j: int) -> float:     # t_ij = deslocamento + serviço em i
            return tw.t(_orig(i, n), _orig(j, n))

        if any(t(i, j) <= 0 for i in N for j in N if i != j):
            raise ValueError("t_ij <= 0 entre clientes: as janelas não eliminam subciclos "
                            "(use serviço > 0 ou adicione MTZ/DFJ)")

        s = {(i, k): prob.add_variable(f"s_{i}_{k}", lowBound=a[i], upBound=b[i])      # (3.8)
                        for i in V for k in KS}

        for (i, j, k) in x:
            tij = t(i, j)
            if a[i] + tij > b[j]:           # saindo o mais cedo possível, ainda perde a janela de j
                x[i, j, k].upBound = 0
                continue
            M = b[i] + tij - a[j]           # maior valor que s_i + t_ij - s_j pode ter
            if M > 0:                       # se M <= 0, (3.7) já vale pelos limites de (3.8)
                prob += s[i, k] + tij - s[j, k] <= M * (1 - x[i, j, k])         # (3.7)


# ---- montagem -------------------------------------------------------------------------

def _label(inst: Instance, options: ModelOptions) -> str:
    if inst.tw is not None:
        return "tw_3i"
    return f"{options.subtour_method}_3i" if options.subtour else "core_3i"


def build(inst: Instance, options: ModelOptions) -> tuple[LpProblem, Callable[[], set[tuple]]]:
    n = inst.n_clients
    prob = LpProblem(_label(inst, options), LpMinimize)

    x = add_core(prob, inst, options)

    if inst.tw is not None:             # janelas de tempo substituem MTZ/DFJ
        add_timewindows(prob, inst, options, x)
    elif options.subtour:
        SUBTOUR[options.subtour_method](prob, inst, options, x)

    def extract() -> set[tuple]:
        '''arcos usados; a chegada n+1 volta a ser o depósito 0'''
        return {(i, _orig(j, n)) for (i, j, k), v in x.items() if v.value() > 0.5}

    return prob, extract