#!/usr/bin/env python3
"""Génère et vérifie les plans du mod (Defs, traductions, icônes, aperçu).

Repère : x vers la droite, z vers le haut, (0,0) = coin bas gauche.
Une position de meuble est toujours le coin bas gauche de la surface qu'il occupe.
Grille : # mur, % mur + câble, D porte, + porte + câble, . intérieur, _ dehors.
Usage : python3 tools/build_plans.py   (nécessite Pillow)
"""
import os, sys
from collections import deque
from xml.sax.saxutils import escape
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N, E, S, W = 0, 1, 2, 3
ROT = ["North", "East", "South", "West"]
VEC = [(0, 1), (1, 0), (0, -1), (-1, 0)]

# taille au nord, électrique, case d'interaction devant, couleur, remplaçants si recherche manquante
D = dict(
    Bed=((1, 2), 0, 0, "#c9785d", ["SleepingSpot"]),
    DoubleBed=((2, 2), 0, 0, "#c9785d", ["DoubleSleepingSpot"]),
    HospitalBed=((1, 2), 0, 0, "#e8eef2", ["Bed", "SleepingSpot"]),
    EndTable=((1, 1), 0, 0, "#8a5a33", []),
    Dresser=((2, 1), 0, 0, "#8a5a33", []),
    VitalsMonitor=((1, 1), 1, 0, "#4fc3c9", []),
    Table2x2c=((2, 2), 0, 0, "#b98246", []),
    Table2x4c=((2, 4), 0, 0, "#b98246", []),
    Table3x3c=((3, 3), 0, 0, "#b98246", []),
    DiningChair=((1, 1), 0, 0, "#dcb27a", ["Stool"]),
    Armchair=((1, 1), 0, 0, "#7f9c5a", ["DiningChair", "Stool"]),
    Stool=((1, 1), 0, 0, "#dcb27a", []),
    StandingLamp=((1, 1), 1, 0, "#ffe27a", ["TorchLamp"]),
    Heater=((1, 1), 1, 0, "#e2553d", []),
    Cooler=((1, 1), 1, 0, "#5aa9e6", []),
    PlantPot=((1, 1), 0, 0, "#5f9e4a", []),
    ElectricStove=((3, 1), 1, 1, "#9aa3ab", ["FueledStove"]),
    TableButcher=((3, 1), 0, 1, "#a8493f", []),
    ElectricTailoringBench=((3, 1), 1, 1, "#9b7fc4", ["HandTailoringBench"]),
    ElectricSmithy=((3, 1), 1, 1, "#74808a", ["FueledSmithy"]),
    TableMachining=((3, 1), 1, 1, "#5e6c77", []),
    TableStonecutter=((3, 1), 0, 1, "#a39c8c", []),
    TableSculpting=((3, 1), 0, 1, "#c2a36b", []),
    ToolCabinet=((2, 1), 0, 0, "#b5452f", []),
    SimpleResearchBench=((3, 2), 0, 1, "#6fa8a0", []),
    HiTechResearchBench=((5, 2), 1, 1, "#4d8fd1", []),
    MultiAnalyzer=((2, 2), 1, 0, "#7bd0e8", []),
    Shelf=((2, 1), 0, 0, "#a98f6a", []),
    ShelfSmall=((1, 1), 0, 0, "#a98f6a", []),
    Bookcase=((2, 1), 0, 0, "#6d4a8c", []),
    ChessTable=((1, 1), 0, 0, "#f2f2f2", []),
    GameOfUrBoard=((1, 1), 0, 0, "#d9c27e", []),
    TubeTelevision=((1, 1), 1, 0, "#30343a", []),
)
SEATS = {"DiningChair", "Armchair", "Stool"}


class Plan:
    def __init__(s, name, en, fr, den, dfr, w, h, floor="WoodPlankFloor", mask=None):
        s.name, s.en, s.fr, s.den, s.dfr, s.w, s.h, s.floor = name, en, fr, den, dfr, w, h, floor
        s.t, s.wires = [], set()
        mask = mask or (lambda x, z: True)
        m = lambda x, z: 0 <= x < w and 0 <= z < h and mask(x, z)
        s.g = {}
        for x in range(w):
            for z in range(h):
                if not m(x, z): s.g[x, z] = "_"
                elif all(m(x + a, z + b) for a in (-1, 0, 1) for b in (-1, 0, 1)): s.g[x, z] = "."
                else: s.g[x, z] = "#"

    def wall(s, x0, z0, x1, z1):
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1): s.g[x, z] = "#"
        return s

    def door(s, *cells):
        for c in cells: s.g[c] = "D"
        return s

    def wire(s, x0, z0, x1, z1):
        s.wires |= {(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)}
        return s

    def add(s, d, rot, *cells):
        s.t += [(d, x, z, rot) for x, z in cells]
        return s

    def rows(s):
        def ch(c):
            v = s.g[c]
            return {"#": "%", "D": "+", ".": "~"}[v] if c in s.wires else v
        return ["".join(ch((x, z)) for x in range(s.w)) for z in reversed(range(s.h))]


def rect(d, x, z, r):
    w, h = D[d][0]
    if r in (E, W): w, h = h, w
    return [(x + i, z + j) for i in range(w) for j in range(h)], w, h


def front(d, x, z, r):
    """Case du travailleur : milieu du côté opposé à la rotation (décalage (0,0,-1) au nord)."""
    _, w, h = rect(d, x, z, r)
    if r == N: return x + w // 2, z - 1
    if r == S: return x + w // 2, z + h
    if r == E: return x - 1, z + h // 2
    return x + w, z + h // 2


def workbench(p, d, r, x, z, seat=True):
    p.add(d, r, (x, z))
    if seat: p.add("Stool", r, front(d, x, z, r))


# ------------------------------------------------------------------ plans
def shell():
    return Plan("Shell13", "empty room 13x13", "pièce vide 13x13",
                "An empty 13x13 room with one door. Its roof needs no columns.",
                "Une pièce vide de 13x13 avec une porte. Son toit tient sans colonne.",
                13, 13).door((6, 0))

def bedroom5():
    p = Plan("Bedroom5", "single bedroom 5x5", "chambre simple 5x5", "A small, cheap bedroom for one colonist.",
             "Une petite chambre bon marché pour un colon.", 5, 5).door((2, 0)).wire(0, 4, 4, 4)
    return p.add("Bed", S, (1, 2)).add("EndTable", S, (2, 3)).add("Dresser", W, (3, 2)).add("StandingLamp", N, (1, 1)).add("Heater", N, (3, 1))

def bedroom7():
    p = Plan("Bedroom7", "double bedroom 7x7", "chambre double 7x7", "A comfortable bedroom for a couple.",
             "Une chambre confortable pour un couple.", 7, 7).door((3, 0)).wire(0, 6, 6, 6)
    return (p.add("DoubleBed", S, (2, 4)).add("EndTable", S, (1, 5), (4, 5)).add("Dresser", W, (5, 2))
            .add("StandingLamp", N, (5, 5)).add("Heater", N, (1, 1)).add("PlantPot", N, (5, 1)))

def quad():
    p = Plan("Bedrooms13", "four bedrooms 13x13", "quatre chambres 13x13", "Four double bedrooms along a central corridor.",
             "Quatre chambres doubles autour d'un couloir central.", 13, 13)
    p.wall(1, 5, 11, 5).wall(1, 7, 11, 7).wall(6, 1, 6, 4).wall(6, 8, 6, 11)
    p.door((0, 6), (12, 6), (3, 5), (9, 5), (3, 7), (9, 7)).wire(0, 7, 12, 7)
    for o in (0, 6):
        p.add("DoubleBed", S, (2 + o, 10)).add("EndTable", S, (1 + o, 11), (4 + o, 11)).add("StandingLamp", N, (5 + o, 11))
        p.add("Dresser", N, (4 + o, 8)).add("Heater", N, (1 + o, 8))
        p.add("DoubleBed", N, (2 + o, 1)).add("EndTable", N, (1 + o, 1), (4 + o, 1)).add("StandingLamp", N, (5 + o, 1))
        p.add("Dresser", S, (4 + o, 4)).add("Heater", N, (1 + o, 4))
    return p

def barracks():
    p = Plan("Barracks13", "barracks 13x13", "dortoir 13x13", "Ten beds and a shared table under one roof.",
             "Dix lits et une table commune sous un même toit.", 13, 13).door((6, 0)).wire(0, 0, 12, 0)
    p.add("Bed", S, *[(x, 10) for x in (1, 3, 5, 7, 9, 11)]).add("EndTable", S, (2, 11), (6, 11), (10, 11))
    p.add("Bed", N, *[(x, 1) for x in (1, 3, 9, 11)]).add("EndTable", N, (2, 1), (10, 1))
    p.add("Table2x4c", E, (4, 5)).add("DiningChair", S, *[(x, 7) for x in range(4, 8)]).add("DiningChair", N, *[(x, 4) for x in range(4, 8)])
    return (p.add("Dresser", E, (1, 7)).add("Dresser", W, (11, 7)).add("StandingLamp", N, (1, 6), (11, 6)).add("Heater", N, (1, 4), (11, 4)))

def dining(lamps=((6, 6), (1, 6), (11, 6))):
    p = Plan("Dining13", "dining and recreation 13x13", "salle à manger et loisirs 13x13",
             "Sixteen seats, a chess table and a television corner.", "Seize places, une table d'échecs et un coin télévision.",
             13, 13).door((6, 0)).wire(0, 0, 12, 0)
    for o in (2, 7):
        p.add("Table2x4c", E, (o, 8)).add("DiningChair", S, *[(o + i, 10) for i in range(4)]).add("DiningChair", N, *[(o + i, 7) for i in range(4)])
    p.add("ChessTable", N, (2, 3)).add("DiningChair", E, (1, 3)).add("DiningChair", W, (3, 3))
    p.add("TubeTelevision", N, (9, 1)).add("Armchair", S, (8, 4), (9, 4), (10, 4))
    return p.add("PlantPot", N, (1, 1), (11, 1), (1, 11), (11, 11)).add("StandingLamp", N, *lamps).add("Heater", N, (5, 1), (7, 1))

def kitchen():
    p = Plan("Kitchen13", "kitchen and freezer 13x13", "cuisine et chambre froide 13x13",
             "A clean kitchen, a separate butcher room and a freezer with two coolers. Set the coolers to a negative temperature.",
             "Une cuisine propre, une boucherie séparée et une chambre froide avec deux climatiseurs. Règle les climatiseurs sur une température négative.",
             13, 13, "SterileTile")
    p.wall(1, 6, 11, 6).wall(4, 1, 4, 5).door((6, 0), (6, 6), (2, 6)).wire(0, 6, 12, 6)
    p.add("Cooler", N, (4, 12), (8, 12)).add("Shelf", N, (2, 11), (6, 11), (9, 11))
    p.add("Shelf", N, *[(x, z) for z in (7, 9) for x in (3, 8, 10)], (1, 9)).add("StandingLamp", N, (11, 11))
    workbench(p, "TableButcher", S, 1, 1); p.add("StandingLamp", N, (1, 5))
    workbench(p, "ElectricStove", N, 8, 5); workbench(p, "ElectricStove", E, 11, 1)
    return p.add("Shelf", N, (8, 1)).add("StandingLamp", N, (5, 1))

def infirmary():
    p = Plan("Infirmary13", "infirmary 13x13", "infirmerie 13x13",
             "Eight medical beds with vitals monitors. Mark the beds as medical if normal beds were used instead.",
             "Huit lits médicalisés avec moniteurs. Si des lits normaux sont posés à la place, marque-les comme médicaux.",
             13, 13, "SterileTile").door((6, 0)).wire(0, 0, 12, 0).wire(0, 0, 0, 12).wire(0, 12, 12, 12)
    for o in (2, 8):
        p.add("HospitalBed", S, (o, 10), (o + 2, 10)).add("VitalsMonitor", S, (o + 1, 11))
        p.add("HospitalBed", N, (o, 1), (o + 2, 1)).add("VitalsMonitor", N, (o + 1, 1))
    return (p.add("ShelfSmall", N, (6, 11), (5, 11), (7, 11)).add("StandingLamp", N, (6, 6), (1, 6), (11, 6))
            .add("Heater", N, (1, 5), (11, 5)).add("PlantPot", N, (1, 7), (11, 7)))

def workshop():
    p = Plan("Workshop13", "workshop 13x13", "atelier 13x13", "Five workbenches, tool cabinets and storage.",
             "Cinq établis, des caisses à outils et du rangement.", 13, 13, "Concrete").door((6, 0))
    p.wire(0, 0, 12, 0).wire(0, 0, 0, 12).wire(0, 12, 12, 12)
    workbench(p, "ElectricTailoringBench", N, 1, 11); workbench(p, "ElectricSmithy", N, 5, 11); workbench(p, "TableMachining", N, 9, 11)
    workbench(p, "TableStonecutter", W, 1, 5); workbench(p, "TableSculpting", E, 11, 5)
    p.add("ToolCabinet", N, (5, 6), (7, 6)).add("Shelf", N, (1, 1), (3, 1), (8, 1), (10, 1))
    return p.add("StandingLamp", N, (4, 11), (8, 11), (5, 1), (7, 1)).add("Heater", N, (1, 3), (11, 3))

def lab1():
    p = Plan("Lab9x7", "simple laboratory 9x7", "laboratoire simple 9x7", "Two simple research benches.",
             "Deux postes de recherche basiques.", 9, 7).door((4, 0)).wire(0, 6, 8, 6)
    workbench(p, "SimpleResearchBench", N, 1, 4); workbench(p, "SimpleResearchBench", N, 5, 4)
    return p.add("StandingLamp", N, (4, 5)).add("Heater", N, (1, 1)).add("Bookcase", N, (6, 1))

def lab2():
    p = Plan("HiTechLab14x9", "hi-tech laboratory 14x9", "laboratoire hi-tech 14x9", "Two hi-tech research benches sharing a multi-analyzer.",
             "Deux postes de recherche hi-tech reliés à un multi-analyseur.", 14, 9, "SterileTile").door((6, 0)).wire(0, 8, 13, 8)
    workbench(p, "HiTechResearchBench", N, 1, 6); workbench(p, "HiTechResearchBench", N, 8, 6)
    return (p.add("MultiAnalyzer", N, (6, 6)).add("StandingLamp", N, (1, 4), (12, 4)).add("Heater", N, (1, 3), (12, 3))
            .add("Bookcase", N, (3, 1), (9, 1)).add("PlantPot", N, (1, 1), (12, 1)))

def warehouse(lamps=((1, 6), (11, 6))):
    p = Plan("Warehouse13", "warehouse 13x13", "entrepôt 13x13", "Twenty-four shelves with aisles and two doors.",
             "Vingt-quatre étagères avec allées et deux portes.", 13, 13, "Concrete").door((6, 0), (6, 12)).wire(0, 0, 12, 0)
    return p.add("Shelf", N, *[(x, z) for z in range(1, 12, 2) for x in (1, 3, 8, 10)]).add("StandingLamp", N, *lamps)

def rotunda():
    p = Plan("Rotunda13", "round hall 13x13", "salle ronde 13x13", "An octagonal dining hall around a large table.",
             "Une salle à manger octogonale autour d'une grande table.", 13, 13, "WoodPlankFloor",
             lambda x, z: abs(x - 6) + abs(z - 6) <= 9).door((6, 0), (6, 12)).wire(4, 0, 8, 0)
    p.add("Table3x3c", N, (5, 5)).add("DiningChair", S, *[(x, 8) for x in (5, 6, 7)]).add("DiningChair", N, *[(x, 4) for x in (5, 6, 7)])
    p.add("DiningChair", E, *[(4, z) for z in (5, 6, 7)]).add("DiningChair", W, *[(8, z) for z in (5, 6, 7)])
    return p.add("StandingLamp", N, (1, 6), (11, 6)).add("Heater", N, (4, 1), (8, 1)).add("PlantPot", N, (1, 4), (11, 4), (1, 8), (11, 8), (4, 11), (8, 11))

def lhouse():
    p = Plan("HouseL13", "L-shaped starter house 13x13", "maison de départ en L 13x13",
             "Three beds, a cooking corner, a table and a research bench. A good first building.",
             "Trois lits, un coin cuisine, une table et un poste de recherche. Un bon premier bâtiment.",
             13, 13, "WoodPlankFloor", lambda x, z: x <= 6 or z <= 6).door((12, 2)).wall(1, 6, 5, 6).door((3, 6)).wire(0, 6, 6, 6)
    p.add("Bed", S, (1, 10), (3, 10), (5, 10)).add("EndTable", S, (2, 11), (4, 11)).add("Dresser", N, (1, 7))
    p.add("StandingLamp", N, (5, 7), (5, 5), (11, 1)).add("Heater", N, (5, 8), (1, 5))
    workbench(p, "ElectricStove", S, 1, 1); workbench(p, "SimpleResearchBench", N, 9, 4)
    return (p.add("Table2x2c", N, (6, 2)).add("DiningChair", S, (6, 4), (7, 4)).add("DiningChair", N, (6, 1), (7, 1)).add("Shelf", N, (9, 1)))

def cross():
    p = Plan("CrossRec13", "cross-shaped recreation room 13x13", "salle de loisirs en croix 13x13",
             "Television, chess, the game of Ur and books, one per arm.", "Télévision, échecs, jeu d'Ur et livres, un par branche.",
             13, 13, "WoodPlankFloor", lambda x, z: 3 <= x <= 9 or 3 <= z <= 9).door((6, 0)).wire(3, 9, 3, 12)
    p.add("TubeTelevision", S, (6, 11)).add("Armchair", N, (5, 8), (6, 8), (7, 8))
    p.add("ChessTable", N, (2, 6)).add("DiningChair", E, (1, 6)).add("DiningChair", W, (3, 6))
    p.add("GameOfUrBoard", N, (10, 6)).add("DiningChair", E, (9, 6)).add("DiningChair", W, (11, 6))
    p.add("Bookcase", E, (4, 1)).add("Bookcase", W, (8, 1)).add("StandingLamp", N, (6, 6)).add("Heater", N, (4, 4), (8, 4))
    return p.add("PlantPot", N, (1, 4), (1, 8), (11, 4), (11, 8), (4, 11), (8, 11))

def base():
    p = Plan("FullBase37x25", "complete base 37x25", "base complète 37x25",
             "Four bedrooms, dining and recreation, kitchen with freezer and a warehouse, all connected.",
             "Quatre chambres, salle à manger et loisirs, cuisine avec chambre froide et entrepôt, le tout relié.", 37, 25)
    p.g = {c: "_" for c in p.g}
    for q, ox, oz in ((quad(), 0, 0), (dining(((6, 6), (1, 4), (11, 4))), 12, 0), (kitchen(), 12, 12), (warehouse(((6, 6), (11, 6))), 24, 0)):
        for (x, z), c in q.g.items():
            if p.g[x + ox, z + oz] != "D": p.g[x + ox, z + oz] = c
        p.t += [(d, x + ox, z + oz, r) for d, x, z, r in q.t]
        p.wires |= {(x + ox, z + oz) for x, z in q.wires}
    return p.door((24, 6)).wire(12, 0, 12, 18)

PLANS = [f() for f in (shell, bedroom5, bedroom7, quad, barracks, dining, kitchen, infirmary, workshop, lab1, lab2, warehouse, rotunda, cross, lhouse, base)]


# ------------------------------------------------------------------ vérifications
def check(p):
    err = []
    occ = {}
    for t in p.t:
        d, x, z, r = t
        for c in rect(*t)[0]:
            if c in occ: err.append(f"{d}{c} chevauche {occ[c]}")
            occ[c] = d
            want = "#" if d == "Cooler" else "."
            if p.g.get(c) != want: err.append(f"{d}{c} sur '{p.g.get(c)}'")
    doors = [c for c, v in p.g.items() if v == "D"]
    # fermeture : l'extérieur ne doit pas toucher l'intérieur
    for (x, z), v in p.g.items():
        if v == ".":
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    if p.g.get((x + a, z + b), "_") == "_": err.append(f"trou près de {(x, z)}")
            if not any(p.g.get((x + a, z + b)) in ("#", "D") for a in range(-6, 7) for b in range(-6, 7) if a * a + b * b <= 6.9 ** 2):
                err.append(f"toit non soutenu en {(x, z)}")
    # une porte relie deux côtés opposés dégagés
    solid = {c for c, d in occ.items() if d not in SEATS}
    for x, z in doors:
        ok = any(p.g.get((x + a, z + b), "_") != "#" and p.g.get((x - a, z - b), "_") != "#" and
                 (x + a, z + b) not in solid and (x - a, z - b) not in solid for a, b in ((1, 0), (0, 1)))
        if not ok: err.append(f"porte bloquée {(x, z)}")
    # accès à pied depuis les portes extérieures
    start = [d for d in doors if any(p.g.get((d[0] + a, d[1] + b), "_") == "_" for a, b in VEC)]
    seen, q = set(start), deque(start)
    while q:
        x, z = q.popleft()
        for a, b in VEC:
            c = x + a, z + b
            if c not in seen and p.g.get(c) in (".", "D") and c not in solid: seen.add(c); q.append(c)
    for d in doors:
        if d not in seen: err.append(f"porte inaccessible {d}")
    for t in p.t:
        cells, _, _ = rect(*t)
        if t[0] == "Cooler":
            x, z = t[1:3]; a, b = VEC[t[3]]
            if p.g.get((x - a, z - b)) != "." or (x - a, z - b) in solid or p.g.get((x + a, z + b), "_") != "_": err.append(f"climatiseur mal placé {t}")
        elif not any((x + a, z + b) in seen for x, z in cells for a, b in VEC): err.append(f"{t} inaccessible")
        if D[t[0]][2]:
            f = front(*t)
            if f not in seen: err.append(f"poste de travail bloqué {t}")
        if D[t[0]][1] and not any(max(abs(x - a), abs(z - b)) <= 6 for x, z in cells for a, b in p.wires): err.append(f"{t} sans câble à portée")
    # chevets contre une tête de lit (tête du côté opposé à la rotation)
    heads = set()
    for d, x, z, r in p.t:
        if d.endswith("Bed"):
            cells, w, h = rect(d, x, z, r); a, b = VEC[r]
            heads |= {c for c in cells if (c[0] - a, c[1] - b) not in cells}
    for d, x, z, r in p.t:
        if d == "EndTable" and not any((x + a, z + b) in heads for a, b in VEC): err.append(f"chevet isolé {(x, z)}")
    if p.wires:
        s0 = next(iter(p.wires)); s, q = {s0}, deque([s0])
        while q:
            x, z = q.popleft()
            for a, b in VEC:
                if (x + a, z + b) in p.wires - s: s.add((x + a, z + b)); q.append((x + a, z + b))
        if s != p.wires: err.append("réseau électrique coupé")
        if any(p.g[c] not in "#D" for c in p.wires): err.append("câble apparent")
    return err


# ------------------------------------------------------------------ sorties
def draw(p, cell, pad=0):
    im = Image.new("RGBA", (p.w * cell + 2 * pad, p.h * cell + 2 * pad), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
    box = lambda x, z, w=1, h=1: (pad + x * cell, pad + (p.h - z - h) * cell, pad + (x + w) * cell - 1, pad + (p.h - z) * cell - 1)
    for (x, z), v in p.g.items():
        if v != "_": g.rectangle(box(x, z), fill={"#": "#d9dde0", "D": "#a9662f", ".": "#3d4a55"}[v])
    for t in p.t:
        _, w, h = rect(*t); b = box(t[1], t[2], w, h); i = max(1, cell // 9)
        b = (b[0] + i, b[1] + i, b[2] - i, b[3] - i)
        g.rectangle(b, fill=D[t[0]][3])
        if t[0].endswith("Bed"):
            a, c = VEC[t[3]]; k = cell // 3 or 1
            pil = {(0, -1): (b[0] + 1, b[1] + 1, b[2] - 1, b[1] + k), (0, 1): (b[0] + 1, b[3] - k, b[2] - 1, b[3] - 1),
                   (1, 0): (b[0] + 1, b[1] + 1, b[0] + k, b[3] - 1), (-1, 0): (b[2] - k, b[1] + 1, b[2] - 1, b[3] - 1)}[a, c]
            g.rectangle(pil, fill="#fff3df")
    return im


def write(path, text):
    path = os.path.join(ROOT, path); os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8", newline="\n").write(text)


def main():
    bad = 0
    for p in PLANS:
        for e in check(p): bad += 1; print(p.name, ":", e)
    if bad: sys.exit(f"{bad} erreur(s), rien n'est écrit")
    o = ['<?xml version="1.0" encoding="utf-8"?>', "<!-- Généré par tools/build_plans.py -->", "<Defs>"]
    fr = ['<?xml version="1.0" encoding="utf-8"?>', "<LanguageData>"]
    for i, p in enumerate(PLANS):
        o += ["  <PresetBaseBuilder.PresetPlanDef>", f"    <defName>PBB_{p.name}</defName>", f"    <label>{escape(p.en)}</label>",
              f"    <description>{escape(p.den)}</description>", f"    <iconPath>PresetBaseBuilder/{p.name}</iconPath>", f"    <order>{(i + 1) * 10}</order>",
              f"    <floor>{p.floor}</floor>", "    <rows>"] + [f"      <li>{r}</li>" for r in p.rows()] + ["    </rows>"]
        if p.t:
            o.append("    <things>")
            for d, x, z, r in p.t:
                fb = "".join(f"<li>{f}</li>" for f in D[d][4])
                o.append(f"      <li><def>{d}</def><at>({x},{z})</at><rot>{ROT[r]}</rot>" + (f"<fallbacks>{fb}</fallbacks>" if fb else "") + "</li>")
            o.append("    </things>")
        o.append("  </PresetBaseBuilder.PresetPlanDef>")
        fr += [f"  <PBB_{p.name}.label>{escape(p.fr)}</PBB_{p.name}.label>", f"  <PBB_{p.name}.description>{escape(p.dfr)}</PBB_{p.name}.description>"]
        c = max(2, 120 // max(p.w, p.h)); a = draw(p, c); im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        im.paste(a, ((128 - a.width) // 2, (128 - a.height) // 2)); d = os.path.join(ROOT, "Textures/PresetBaseBuilder"); os.makedirs(d, exist_ok=True)
        im.save(f"{d}/{p.name}.png")
    write("Defs/PresetPlans.xml", "\n".join(o + ["</Defs>", ""]))
    write("Languages/French/DefInjected/PresetBaseBuilder.PresetPlanDef/PresetPlans.xml", "\n".join(fr + ["</LanguageData>", ""]))
    # planche d'aperçu
    c, cw, ch, cols = 16, 270, 260, 5
    small = PLANS[:-1]; rows = (len(small) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cw + 20, rows * ch + 25 * c + 70), "#20272d"); g = ImageDraw.Draw(sheet)
    try: font = ImageFont.truetype("DejaVuSans.ttf", 14)
    except OSError: font = ImageFont.load_default(14)
    for i, p in enumerate(small):
        im = draw(p, c); x, y = 20 + i % cols * cw, 12 + i // cols * ch
        g.text((x, y), p.fr.replace(" 13x13", "") if len(p.fr) > 32 else p.fr, fill="white", font=font); sheet.paste(im, (x, y + 22), im)
    im = draw(PLANS[-1], c); y = 12 + rows * ch; g.text((20, y), PLANS[-1].fr, fill="white", font=font); sheet.paste(im, (20, y + 22), im)
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True); sheet.save(os.path.join(ROOT, "docs/plans.png"))
    os.makedirs(os.path.join(ROOT, "About"), exist_ok=True)
    pv = Image.new("RGB", (640, 360), "#20272d"); im = draw(PLANS[-1], 13); pv.paste(im, ((640 - im.width) // 2, (360 - im.height) // 2), im)
    pv.save(os.path.join(ROOT, "About/Preview.png"))
    print(len(PLANS), "plans vérifiés et générés")


if __name__ == "__main__": main()
