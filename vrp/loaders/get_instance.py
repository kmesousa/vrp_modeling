from vrp.core.instance import Instance, travel_from_dist, TimeWindows
from pathlib import Path
import re
from dataclasses import replace


TIPOS_ACEITOS = {"CVRP", "VRPTW"}

#__________________ INSTANCIAS DO CVRPLIB __________________________

def read_vrplib(path) -> dict:
    '''Lê um arquivo .vrp e devolve
    {"header": {chave: valor}, "sections": {"NOME_SECTION": [[tokens da linha], ...]}}'''
    header: dict[str, str] = {}
    sections: dict[str, list[list[str]]] = {}
    section = None

    for raw in Path(path).read_text().splitlines():
        line = raw.strip()
        if not line or line == "EOF":
            continue

        if line.endswith("_SECTION"):
            section = line
            sections[section] = []
        elif ":" in line:                    # "CHAVE : valor", em qualquer ponto do arquivo
            key, _, val = line.partition(":")
            header[key.strip()] = val.strip()
        elif section is not None:            # linha de dados da seção atual
            sections[section].append(line.split())

    return {"header": header, "sections": sections}

# _________________ utilis __________________________

def _to_index(node_id) -> int:
    '''id do arquivo (começa em 1) -> índice na Instance (depósito = 0)'''
    return int(node_id) - 1

def _num_vehicles(name: str, h: dict) -> int:
    if "VEHICLES" in h:                                          # VRPTW
        return int(h["VEHICLES"])
    if m := re.search(r"trucks:\s*(\d+)", h.get("COMMENT", "")): # CVRPLIB (X)
        return int(m.group(1))
    if m := re.search(r"-k(\d+)\b", name):                       # convenção do nome
        return int(m.group(1))
    raise ValueError(f"{name}: número de veículos não encontrado")

def parse_known_best(header):
    '''Extrai o valor ótimo/melhor conhecido do COMMENT, ou None se não houver.'''
    comment = header.get("COMMENT")
    if not comment:                                   # sem chave ou vazio
        return None

    try:                                              # COMMENT : 16212.74
        return float(comment)
    except ValueError:
        pass

    m = re.search(r"optimal value:\s*(\d+(?:\.\d+)?)", comment, re.IGNORECASE)
    return float(m.group(1)) if m else None           # (... Optimal value: 784)


def _base_fields(raw: dict, rounded: bool) -> dict:
    '''Interpreta o cru e devolve os campos do CVRP puro (argumentos da Instance).'''
    h, sections = raw["header"], raw["sections"]

    assert h.get("TYPE") in TIPOS_ACEITOS, f"TYPE inesperado: {h.get('TYPE')}"
    assert h.get("EDGE_WEIGHT_TYPE") == "EUC_2D", "só EUC_2D é suportado"
    if "DEPOT_SECTION" in sections:                   # nem todo arquivo VRPTW traz
        depots = [int(l[0]) for l in sections["DEPOT_SECTION"] if int(l[0]) != -1]
        assert depots == [1], "esperado um único depósito no nó 1"

    coord = {int(i): (float(x), float(y)) for i, x, y, *_ in sections["NODE_COORD_SECTION"]}
    dem = {int(i): int(d) for i, d, *_ in sections["DEMAND_SECTION"]}

    n_nodes = int(h["DIMENSION"])
    ids = range(1, n_nodes + 1)                       # ids do arquivo começam em 1
    coords = [coord[i] for i in ids]                  # índice 0 = depósito
    demand = [dem[i] for i in ids]
    assert demand[0] == 0

    name = h["NAME"]
    capacity = int(h["CAPACITY"])
    k = _num_vehicles(name, h)

    # inverso de: capacity = max(ceil(slack * sum(demand) / K), max(demand))
    slack = capacity * k / sum(demand)

    return dict(
        name=name,
        coords=coords,
        demand=demand,
        capacity=capacity,
        k_vehicles=k,
        n_clients=n_nodes - 1,
        slack=slack,
        seed=None,
        rounded=rounded,
        known_best=parse_known_best(h),
    )

#_________________________ variações __________________________

def read_tw(inst: Instance, h: dict, sections: dict) -> TimeWindows:
    n = inst.n_clients
    ready, due = [] * (n + 1), [] * (n + 1)
    for idx, a, b, *_ in sections["TIME_WINDOW_SECTION"]:        # linhas: id ready due
        i = _to_index(idx)
        ready[i], due[i] = float(a), float(b)
    if None in ready:
        raise ValueError(f"{inst.name}: TIME_WINDOW_SECTION não cobre todos os nós")

    # serviço homogêneo por enquanto (ausente = 0); depois: lista vinda do arquivo
    service = [0.0] + [float(h.get("SERVICE_TIME", 0))] * n
    return TimeWindows(ready, due, service, travel_from_dist(inst.dist))



READERS = {"tw": (read_tw, "TIME_WINDOW_SECTION")}    # variação -> (leitor, seção que a identifica)

# _____________________________ read vrp __________________________

def from_vrplib(path, rounded=True, features: set[str] | None = None) -> Instance:
    '''Cria uma Instance a partir de um arquivo .vrp.
    features=None   -> inclui toda variação cuja seção existe no arquivo
    features={"tw"} -> exige essas variações (erro se faltar a seção)
    features=set()  -> CVRP puro, ignorando o resto do arquivo'''
    raw = read_vrplib(path)
    h, sections = raw["header"], raw["sections"]

    inst = Instance(**_base_fields(raw, rounded))

    if features is None:
        features = {f for f, (_, sec) in READERS.items() if sec in sections}
    desconhecidas = features - READERS.keys()
    if desconhecidas:
        raise ValueError(f"variação desconhecida: {sorted(desconhecidas)}")

    ext = {}
    for f in features:
        reader, sec = READERS[f]
        if sec not in sections:
            raise ValueError(f"{inst.name}: pediu '{f}', mas falta {sec}")
        ext[f] = reader(inst, h, sections)

    return replace(inst, **ext) if ext else inst        # replace refaz o __post_init__


#____________________________ validação __________________________

assert(parse_known_best({"COMMENT": "(Augerat et al, No of trucks: 5, Optimal value: 784)"})==784)
assert(parse_known_best({"COMMENT": "16212.74"})==16212.74)
assert(parse_known_best({"as": 100})==None)