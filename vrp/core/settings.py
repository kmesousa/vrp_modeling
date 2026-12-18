from typing import Literal

SOLVERS = Literal["pulp-cbc","pulp-gurobi", "gurobipy", "ortools-routing"]
MODELS = Literal["dfj_3i", "mtz_3i", "routing"]

GRB_STATUS = { #para nao precisar importar o gurobi e continuar rodando em maquinas sem ele instalado (não entendi isso??)
    2: "Optimal",      # GRB.OPTIMAL
    3: "Infeasible",   # GRB.INFEASIBLE
    4: "Infeasible or Unbounded",  # GRB.INF_OR_UNBD
    5: "Unbounded",    # GRB.UNBOUNDED
    9: "Time limit",   # GRB.TIME_LIMIT
}

ORTOOLS_STATUS_DICT = {
    0: "NOT_SOLVED",
    1: "SUCCESS",
    2: "PARTIAL_SUCCESS_LOCAL_OPTIMUM_NOT_REACHED",
    3: "FAIL",
    4: "FAIL_TIMEOUT",
    5: "INVALID",
    6: "INFEASIBLE"
}

#----- heurisitcas (primeira solução) e meta heurisisticas para o ortools -------

FIRST_SOLUTION = Literal["CHRISTOFIDES", "SAVINGS", "SWEEP"] #sweep precisa de infos adicionais
METAHEURISTIC = Literal["GREEDY_DESCENT", "GUIDED_LOCAL_SEARCH", "SIMULATED_ANNEALING", "TABU_SEARCH", "GENERIC_TABU_SEARCH"]
FIRST_SOLUTION_STANDARD = "SAVINGS" #checar como usar quando tipo é Literal
METAHEURISTIC_STANDARD = "GUIDED_LOCAL_SEARCH"