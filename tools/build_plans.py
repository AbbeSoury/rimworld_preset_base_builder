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

# taille au nord, électrique (1 = branché à 6 cases, 2 = doit toucher un câble), case d'interaction devant, couleur, remplaçants si recherche manquante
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
    BilliardsTable=((3, 2), 0, 0, "#2f8f5b", []),
    Table1x2c=((1, 2), 0, 0, "#b98246", []),
    DrugLab=((3, 1), 0, 1, "#b36a9c", []),
    FabricationBench=((5, 2), 1, 1, "#4a6fa5", []),
    SunLamp=((1, 1), 1, 0, "#fff6b0", []),
    HydroponicsBasin=((1, 4), 1, 0, "#4f9d58", []),
    Battery=((1, 2), 2, 0, "#e0a030", []),
    WoodFiredGenerator=((2, 2), 2, 0, "#7a6a58", []),
    FirefoamPopper=((1, 1), 0, 0, "#d43c3c", []),
    AnimalSleepingBox=((1, 1), 0, 0, "#c9a45c", ["AnimalSleepingSpot"]),
    Column=((1, 1), 0, 0, "#d9dde0", []),
)
# Bancs reliables à une caisse à outils (8 cases, de centre à centre).
TOOLED = {"ElectricTailoringBench", "ElectricSmithy", "TableMachining", "TableStonecutter", "TableSculpting", "DrugLab", "FabricationBench"}
SEATS = {"DiningChair", "Armchair", "Stool"}
WALKABLE = SEATS | {"HydroponicsBasin"}  # les colons enjambent les bassins


class Plan:
    def __init__(s, name, en, fr, den, dfr, w, h, floor="WoodPlankFloor", mask=None):
        s.name, s.en, s.fr, s.den, s.dfr, s.w, s.h, s.floor = name, en, fr, den, dfr, w, h, floor
        s.t, s.wires = [], set()
        s.c, s.shape, s.room = (w // 2, h // 2), None, None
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

    def add(s, d, rot, *cells):
        s.t += [(d, x, z, rot) for x, z in cells]
        return s

    def around(s, d, x, z, rot, turns=(0, 1, 2, 3)):
        """Pose un objet, repéré depuis le centre du plan, puis ses copies tournées de 90° (0 = nord, 1 = est...)."""
        for k in turns:
            cells = rect(d, x, z, rot)[0]
            for _ in range(k): cells = [(b, -a) for a, b in cells]
            s.add(d, (rot + k) % 4, (min(a for a, _ in cells) + s.c[0], min(b for _, b in cells) + s.c[1]))
        return s

    def bench(s, d, x, z, rot, turns=(0,)):
        fx, fz = front(d, x, z, rot)
        return s.around(d, x, z, rot, turns).around("Stool", fx, fz, rot, turns)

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
             "Une petite chambre bon marché pour un colon.", 5, 5).door((2, 0))
    return p.add("Bed", S, (1, 2)).add("EndTable", S, (2, 3)).add("Dresser", W, (3, 2)).add("StandingLamp", N, (1, 1)).add("Heater", N, (3, 1))

def bedroom7():
    p = Plan("Bedroom7", "double bedroom 7x7", "chambre double 7x7", "A comfortable bedroom for a couple.",
             "Une chambre confortable pour un couple.", 7, 7).door((3, 0))
    return (p.add("DoubleBed", S, (2, 4)).add("EndTable", S, (1, 5), (4, 5)).add("Dresser", W, (5, 2))
            .add("StandingLamp", N, (5, 5)).add("Heater", N, (1, 1)).add("PlantPot", N, (5, 1)))

def quad():
    p = Plan("Bedrooms13", "four bedrooms 13x13", "quatre chambres 13x13", "Four double bedrooms along a central corridor.",
             "Quatre chambres doubles autour d'un couloir central.", 13, 13)
    p.wall(1, 5, 11, 5).wall(1, 7, 11, 7).wall(6, 1, 6, 4).wall(6, 8, 6, 11)
    p.door((0, 6), (12, 6), (3, 5), (9, 5), (3, 7), (9, 7))
    for o in (0, 6):
        p.add("DoubleBed", S, (2 + o, 10)).add("EndTable", S, (1 + o, 11), (4 + o, 11)).add("StandingLamp", N, (5 + o, 11))
        p.add("Dresser", N, (4 + o, 8)).add("Heater", N, (1 + o, 8))
        p.add("DoubleBed", N, (2 + o, 1)).add("EndTable", N, (1 + o, 1), (4 + o, 1)).add("StandingLamp", N, (5 + o, 1))
        p.add("Dresser", S, (4 + o, 4)).add("Heater", N, (1 + o, 4))
    return p

def barracks():
    p = Plan("Barracks13", "barracks 13x13", "dortoir 13x13", "Ten beds and a shared table under one roof.",
             "Dix lits et une table commune sous un même toit.", 13, 13).door((6, 0))
    p.add("Bed", S, *[(x, 10) for x in (1, 3, 5, 7, 9, 11)]).add("EndTable", S, (2, 11), (6, 11), (10, 11))
    p.add("Bed", N, *[(x, 1) for x in (1, 3, 9, 11)]).add("EndTable", N, (2, 1), (10, 1))
    p.add("Table2x4c", E, (4, 5)).add("DiningChair", S, *[(x, 7) for x in range(4, 8)]).add("DiningChair", N, *[(x, 4) for x in range(4, 8)])
    return (p.add("Dresser", E, (1, 7)).add("Dresser", W, (11, 7)).add("StandingLamp", N, (1, 6), (11, 6)).add("Heater", N, (1, 4), (11, 4)))

def dining(lamps=((6, 6), (1, 6), (11, 6))):
    p = Plan("Dining13", "dining and recreation 13x13", "salle à manger et loisirs 13x13",
             "Sixteen seats, a chess table and a television corner.", "Seize places, une table d'échecs et un coin télévision.",
             13, 13).door((6, 0))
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
    p.wall(1, 6, 11, 6).wall(4, 1, 4, 5).door((6, 0), (6, 6), (2, 6))
    p.add("Cooler", N, (4, 12), (8, 12)).add("Shelf", N, (2, 11), (6, 11), (9, 11))
    p.add("Shelf", N, *[(x, z) for z in (7, 9) for x in (3, 8, 10)], (1, 9)).add("StandingLamp", N, (11, 11))
    workbench(p, "TableButcher", S, 1, 1); p.add("StandingLamp", N, (1, 5))
    workbench(p, "ElectricStove", N, 8, 5); workbench(p, "ElectricStove", E, 11, 1)
    return p.add("Shelf", N, (8, 1)).add("StandingLamp", N, (5, 1))

def infirmary():
    p = Plan("Infirmary13", "infirmary 13x13", "infirmerie 13x13",
             "Eight medical beds with vitals monitors. Mark the beds as medical if normal beds were used instead.",
             "Huit lits médicalisés avec moniteurs. Si des lits normaux sont posés à la place, marque-les comme médicaux.",
             13, 13, "SterileTile").door((6, 0))
    for o in (2, 8):
        p.add("HospitalBed", S, (o, 10), (o + 2, 10)).add("VitalsMonitor", S, (o + 1, 11))
        p.add("HospitalBed", N, (o, 1), (o + 2, 1)).add("VitalsMonitor", N, (o + 1, 1))
    return (p.add("ShelfSmall", N, (6, 11), (5, 11), (7, 11)).add("StandingLamp", N, (6, 6), (1, 6), (11, 6))
            .add("Heater", N, (1, 5), (11, 5)).add("PlantPot", N, (1, 7), (11, 7)))

def workshop():
    p = Plan("Workshop13", "workshop 13x13", "atelier 13x13", "Five workbenches, tool cabinets and storage.",
             "Cinq établis, des caisses à outils et du rangement.", 13, 13, "Concrete").door((6, 0))
    workbench(p, "ElectricTailoringBench", N, 1, 11); workbench(p, "ElectricSmithy", N, 5, 11); workbench(p, "TableMachining", N, 9, 11)
    workbench(p, "TableStonecutter", W, 1, 5); workbench(p, "TableSculpting", E, 11, 5)
    p.add("ToolCabinet", N, (5, 6), (7, 6)).add("Shelf", N, (1, 1), (3, 1), (8, 1), (10, 1))
    return p.add("StandingLamp", N, (4, 11), (8, 11), (5, 1), (7, 1)).add("Heater", N, (1, 3), (11, 3))

def lab1():
    p = Plan("Lab9x7", "simple laboratory 9x7", "laboratoire simple 9x7", "Two simple research benches.",
             "Deux postes de recherche basiques.", 9, 7).door((4, 0))
    workbench(p, "SimpleResearchBench", N, 1, 4); workbench(p, "SimpleResearchBench", N, 5, 4)
    return p.add("StandingLamp", N, (4, 5)).add("Heater", N, (1, 1)).add("Bookcase", N, (6, 1))

def lab2():
    p = Plan("HiTechLab14x9", "hi-tech laboratory 14x9", "laboratoire hi-tech 14x9", "Two hi-tech research benches sharing a multi-analyzer.",
             "Deux postes de recherche hi-tech reliés à un multi-analyseur.", 14, 9, "SterileTile").door((6, 0))
    workbench(p, "HiTechResearchBench", N, 1, 6); workbench(p, "HiTechResearchBench", N, 8, 6)
    return (p.add("MultiAnalyzer", N, (6, 6)).add("StandingLamp", N, (1, 4), (12, 4)).add("Heater", N, (1, 3), (12, 3))
            .add("Bookcase", N, (3, 1), (9, 1)).add("PlantPot", N, (1, 1), (12, 1)))

def warehouse(lamps=((1, 6), (11, 6))):
    p = Plan("Warehouse13", "warehouse 13x13", "entrepôt 13x13", "Twenty-four shelves with aisles and two doors.",
             "Vingt-quatre étagères avec allées et deux portes.", 13, 13, "Concrete").door((6, 0), (6, 12))
    return p.add("Shelf", N, *[(x, z) for z in range(1, 12, 2) for x in (1, 3, 8, 10)]).add("StandingLamp", N, *lamps)

def lhouse():
    p = Plan("HouseL13", "L-shaped starter house 13x13", "maison de départ en L 13x13",
             "Three beds, a cooking corner, a table and a research bench. A good first building.",
             "Trois lits, un coin cuisine, une table et un poste de recherche. Un bon premier bâtiment.",
             13, 13, "WoodPlankFloor", lambda x, z: x <= 6 or z <= 6).door((12, 2)).wall(1, 6, 5, 6).door((3, 6))
    p.add("Bed", S, (1, 10), (3, 10), (5, 10)).add("EndTable", S, (2, 11), (4, 11)).add("Dresser", N, (1, 7))
    p.add("StandingLamp", N, (5, 7), (5, 5), (11, 1)).add("Heater", N, (5, 8), (1, 5))
    workbench(p, "ElectricStove", S, 1, 1); workbench(p, "SimpleResearchBench", N, 9, 4)
    return (p.add("Table2x2c", N, (6, 2)).add("DiningChair", S, (6, 4), (7, 4)).add("DiningChair", N, (6, 1), (7, 1)).add("Shelf", N, (9, 1)))

def cross():
    p = Plan("CrossRec13", "cross-shaped recreation room 13x13", "salle de loisirs en croix 13x13",
             "Television, chess, the game of Ur and books, one per arm.", "Télévision, échecs, jeu d'Ur et livres, un par branche.",
             13, 13, "WoodPlankFloor", lambda x, z: 3 <= x <= 9 or 3 <= z <= 9).door((6, 0))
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
    return p.door((24, 6))

# ---- carrés
def shell7():
    return Plan("Shell7", "empty room 7x7", "pièce vide 7x7", "A small empty room with one door.", "Une petite pièce vide avec une porte.", 7, 7).door((3, 0))

def bedroom_row(n, name, en, fr, den, dfr):
    """n chambres 3x5 de chaque côté d'un couloir de 3 cases."""
    w = 4 * n + 1
    p = Plan(name, en, fr, den, dfr, w, 17).wall(1, 6, w - 2, 6).wall(1, 10, w - 2, 10).door((0, 8), (w - 1, 8))
    for i in range(n):
        x = 4 * i + 1
        if i: p.wall(x - 1, 1, x - 1, 5).wall(x - 1, 11, x - 1, 15)
        p.door((x + 1, 6), (x + 1, 10))
        p.add("DoubleBed", S, (x, 14)).add("EndTable", S, (x + 2, 15)).add("Dresser", E, (x, 12)).add("StandingLamp", N, (x, 11)).add("Heater", N, (x + 2, 11))
        p.add("DoubleBed", N, (x, 1)).add("EndTable", N, (x + 2, 1)).add("Dresser", E, (x, 3)).add("StandingLamp", N, (x, 5)).add("Heater", N, (x + 2, 5))
        if i: p.add("StandingLamp", N, (x - 1, 9))
    return p

def rec11():
    p = Plan("Recreation11", "recreation room 11x11", "salle de loisirs 11x11", "Billiards with room to play, chess, the game of Ur, television and books.",
             "Un billard avec la place de jouer, des échecs, un jeu d'Ur, une télévision et des livres.", 11, 11).door((5, 0))
    p.add("BilliardsTable", N, (6, 6)).add("ChessTable", N, (2, 2)).add("DiningChair", E, (1, 2)).add("DiningChair", W, (3, 2))
    p.add("GameOfUrBoard", N, (8, 2)).add("DiningChair", E, (7, 2)).add("DiningChair", W, (9, 2))
    p.add("TubeTelevision", S, (2, 9)).add("Armchair", N, (1, 6), (2, 6), (3, 6)).add("Bookcase", S, (4, 9))
    return p.add("StandingLamp", N, (1, 4), (9, 4)).add("Heater", N, (4, 1), (6, 1)).add("PlantPot", N, (1, 9), (3, 9))

def infirmary9():
    p = Plan("Infirmary9", "compact infirmary 9x9", "infirmerie compacte 9x9", "Seven medical beds around a single vitals monitor, with one side left open to reach it.",
             "Sept lits médicalisés autour d'un seul moniteur, avec un côté libre pour y accéder.", 9, 9, "SterileTile").door((4, 0))
    p.add("VitalsMonitor", N, (4, 4)).add("HospitalBed", N, (3, 5), (4, 5), (5, 5)).add("HospitalBed", S, (3, 2), (4, 2), (5, 2))
    p.add("HospitalBed", W, (2, 4))
    return p.add("ShelfSmall", N, (7, 5), (7, 3)).add("StandingLamp", N, (1, 1), (7, 7)).add("Heater", N, (7, 1), (1, 7))

def lab7():
    p = Plan("Lab7", "small laboratory 7x7", "petit laboratoire 7x7", "One simple research bench and books, for the first days.",
             "Un poste de recherche basique et des livres, pour les premiers jours.", 7, 7).door((3, 0))
    workbench(p, "SimpleResearchBench", N, 2, 4)
    return p.add("Bookcase", N, (1, 1)).add("StandingLamp", N, (5, 5)).add("Heater", N, (5, 1)).add("PlantPot", N, (1, 5))

def lab14():
    p = Plan("HiTechLab14", "hi-tech laboratory 14x14", "laboratoire hi-tech 14x14", "Four hi-tech research benches and two multi-analyzers. A single door keeps the dirt out.",
             "Quatre postes de recherche hi-tech et deux multi-analyseurs. Une seule porte limite la saleté.", 14, 14, "SterileTile").door((0, 6))
    for x in (1, 8):
        workbench(p, "HiTechResearchBench", N, x, 11); workbench(p, "HiTechResearchBench", S, x, 1)
    p.add("MultiAnalyzer", N, (6, 11), (6, 1)).add("Bookcase", E, (6, 6)).add("Bookcase", W, (7, 6))
    return p.add("StandingLamp", N, (3, 6), (10, 6), (12, 8)).add("Heater", N, (1, 8), (1, 4), (12, 5)).add("PlantPot", N, (1, 9), (12, 9), (12, 4))

def warehouse7():
    return (Plan("Warehouse7", "storeroom 7x7", "réserve 7x7", "Six shelves for a small colony.", "Six étagères pour une petite colonie.", 7, 7, "Concrete").door((3, 0))
            .add("Shelf", N, *[(x, z) for z in (1, 3, 5) for x in (1, 4)]).add("StandingLamp", N, (3, 5)))

CELLS_EN = "Each cell has a bed, a table, a chair and a light. Set the beds for prisoners once built."
CELLS_FR = "Chaque cellule a un lit, une table, une chaise et une lumière. Réserve les lits aux prisonniers une fois construits."

def prison13():
    p = Plan("Prison13", "prison 13x13", "prison 13x13", "Four cells and a single way out. " + CELLS_EN, "Quatre cellules et une seule sortie. " + CELLS_FR, 13, 13, "Concrete")
    p.wall(1, 5, 11, 5).wall(1, 7, 11, 7).wall(6, 1, 6, 4).wall(6, 8, 6, 11).door((0, 6), (3, 5), (9, 5), (3, 7), (9, 7))
    for o in (0, 6):
        p.add("Bed", S, (1 + o, 10)).add("EndTable", S, (2 + o, 11)).add("Table1x2c", N, (5 + o, 10)).add("DiningChair", E, (4 + o, 10)).add("StandingLamp", N, (5 + o, 8)).add("Heater", N, (1 + o, 8))
        p.add("Bed", N, (1 + o, 1)).add("EndTable", N, (2 + o, 1)).add("Table1x2c", N, (5 + o, 1)).add("DiningChair", E, (4 + o, 2)).add("StandingLamp", N, (5 + o, 4)).add("Heater", N, (1 + o, 4))
    return p

LIT = {(x, z) for x in range(-5, 6) for z in range(-5, 6) if x * x + z * z <= 5.8 ** 2}

def basins(keep, count):
    """Range `count` bassins 1x4 dans la zone éclairée par une lampe horticole, sans toucher aux cases `keep`."""
    todo = sorted(LIT - {(0, 0)} - set(keep)); skips = len(todo) - 4 * count; out = []
    seen = set()
    def go(free, skip):
        if len(out) == count: return True
        if (free, skip) in seen: return False
        x, z = min(free)
        for r, cells in ((N, [(x, z + i) for i in range(4)]), (E, [(x + i, z) for i in range(4)])):
            if free.issuperset(cells):
                out.append((x, z, r))
                if go(free - set(cells), skip): return True
                out.pop()
        if skip and go(free - {(x, z)}, skip - 1): return True
        seen.add((free, skip)); return False
    assert go(frozenset(todo), skips), "rangement impossible"
    return out

def grow(p, cx, cz, keep=(), count=24):
    p.add("SunLamp", N, (cx, cz))
    for x, z, r in basins(keep, count): p.add("HydroponicsBasin", r, (cx + x, cz + z))
    return p

GROW_EN = "Twenty-four hydroponics basins fill the light of one sun lamp. Colonists step over the basins to work."
GROW_FR = "Vingt-quatre bassins hydroponiques remplissent la lumière d'une lampe horticole. Les colons enjambent les bassins pour travailler."

def green13():
    p = Plan("Greenhouse13", "greenhouse 13x13", "serre 13x13", GROW_EN, GROW_FR, 13, 13, "Concrete").door((1, 0))
    return grow(p, 6, 6).add("Heater", N, (1, 11), (11, 1)).add("FirefoamPopper", N, (11, 11))

def power9():
    p = Plan("Power9", "power room 9x9", "salle électrique 9x9", "Two wood-fired generators, six batteries and a firefoam popper. Use stone walls.",
             "Deux générateurs à bois, six batteries et un extincteur à mousse. Préfère des murs en pierre.", 9, 9, "Concrete").door((4, 0))
    p.add("WoodFiredGenerator", N, (1, 6), (6, 6)).add("Battery", N, *[(x, 1) for x in (1, 2, 3, 5, 6, 7)])
    return p.add("StandingLamp", N, (4, 7)).add("FirefoamPopper", N, (4, 4))

def barn13():
    p = Plan("Barn13", "barn 13x13", "étable 13x13", "Twenty-four sleeping boxes, shelves for hay and heating.", "Vingt-quatre box, des étagères à foin et du chauffage.", 13, 13, "StrawMatting").door((6, 0))
    p.add("AnimalSleepingBox", N, *[(x, z) for z in (3, 5, 7, 9) for x in (2, 3, 4, 8, 9, 10)])
    return p.add("Shelf", N, (1, 11), (3, 11), (8, 11), (10, 11)).add("StandingLamp", N, (6, 11), (1, 1), (11, 1)).add("Heater", N, (1, 6), (11, 6))

# ---- rectangles
def shell_rect():
    return Plan("Shell13x9", "empty room 13x9", "pièce vide 13x9", "An empty rectangular room with one door.", "Une pièce rectangulaire vide avec une porte.", 13, 9).door((6, 0))

def bedroom5x7():
    p = Plan("Bedroom5x7", "double bedroom 5x7", "chambre double 5x7", "A 3x5 interior, the cheapest size that can become very impressive once decorated.",
             "Un intérieur de 3x5, la plus petite taille qui peut devenir très impressionnante une fois décorée.", 5, 7).door((2, 0))
    return p.add("DoubleBed", S, (1, 4)).add("EndTable", S, (3, 5)).add("Dresser", E, (1, 2)).add("StandingLamp", N, (1, 1)).add("Heater", N, (3, 1)).add("PlantPot", N, (3, 2))

def barracks17():
    p = Plan("Barracks17x9", "barracks 17x9", "dortoir 17x9", "Fourteen beds in two rows with a wide aisle.", "Quatorze lits en deux rangées avec une large allée.", 17, 9).door((8, 0))
    for z, r, e in ((6, S, 7), (1, N, 1)):
        p.add("Bed", r, *[(x, z) for x in (1, 3, 5, 7, 9, 11, 13, 15) if z == 6 or x not in (7, 9)]).add("EndTable", r, *[(x, e) for x in (2, 6, 10, 14)])
    return p.add("Dresser", E, (1, 4)).add("Dresser", W, (15, 4)).add("StandingLamp", N, (4, 7), (12, 7), (4, 1), (12, 1)).add("Heater", N, (7, 1), (9, 1))

def dining19():
    p = Plan("Dining19x11", "great hall 19x11", "grande salle 19x11", "Twenty-four seats, chess, the game of Ur and a television corner.",
             "Vingt-quatre places, des échecs, un jeu d'Ur et un coin télévision.", 19, 11).door((9, 0))
    for o in (2, 8, 14):
        p.add("Table2x4c", E, (o, 7)).add("DiningChair", S, *[(o + i, 9) for i in range(4)]).add("DiningChair", N, *[(o + i, 6) for i in range(4)])
    p.add("ChessTable", N, (2, 3)).add("DiningChair", E, (1, 3)).add("DiningChair", W, (3, 3))
    p.add("GameOfUrBoard", N, (6, 3)).add("DiningChair", E, (5, 3)).add("DiningChair", W, (7, 3))
    p.add("TubeTelevision", N, (14, 1)).add("Armchair", S, (13, 4), (14, 4), (15, 4))
    return p.add("StandingLamp", N, (4, 1), (11, 3), (1, 5), (17, 5)).add("Heater", N, (8, 1), (10, 1)).add("PlantPot", N, (1, 1), (17, 1), (1, 9))

def kitchen17():
    p = Plan("Kitchen17x9", "kitchen and freezer 17x9", "cuisine et chambre froide 17x9",
             "Freezer on the left with the butcher table and a door outside for game, clean kitchen on the right. Set the coolers to a negative temperature.",
             "Chambre froide à gauche avec la boucherie et une porte vers l'extérieur pour le gibier, cuisine propre à droite. Règle les climatiseurs sur une température négative.",
             17, 9, "SterileTile").wall(8, 1, 8, 7).door((8, 3), (6, 0), (12, 0))
    p.add("Cooler", W, (0, 3), (0, 5)).add("Shelf", N, (2, 7), (4, 7), (6, 7), (3, 5), (5, 5)).add("StandingLamp", N, (1, 7))
    workbench(p, "TableButcher", S, 2, 1); workbench(p, "ElectricStove", N, 9, 7); workbench(p, "ElectricStove", N, 13, 7)
    return p.add("Shelf", N, (9, 1), (14, 1)).add("StandingLamp", N, (12, 7))

def infirmary15():
    p = Plan("Infirmary15x9", "infirmary 15x9", "infirmerie 15x9", "Ten medical beds in pairs, one vitals monitor between each pair.",
             "Dix lits médicalisés par paires, un moniteur entre les deux lits.", 15, 9, "SterileTile").door((7, 0))
    for x in (2, 6, 10): p.add("HospitalBed", S, (x, 6), (x + 2, 6)).add("VitalsMonitor", S, (x + 1, 7))
    for x in (2, 10): p.add("HospitalBed", N, (x, 1), (x + 2, 1)).add("VitalsMonitor", N, (x + 1, 1))
    return p.add("ShelfSmall", N, (6, 1), (8, 1)).add("StandingLamp", N, (1, 4), (13, 4)).add("Heater", N, (1, 7), (13, 7)).add("PlantPot", N, (1, 1), (13, 1))

def workshop17():
    p = Plan("Workshop17x9", "workshop 17x9", "atelier 17x9", "Six workbenches, each within reach of two tool cabinets.", "Six établis, chacun à portée de deux caisses à outils.",
             17, 9, "Concrete").door((8, 0))
    workbench(p, "ElectricTailoringBench", N, 1, 7); workbench(p, "TableMachining", N, 6, 7); workbench(p, "FabricationBench", N, 11, 6)
    workbench(p, "TableStonecutter", S, 1, 1); workbench(p, "ElectricSmithy", S, 5, 1); workbench(p, "DrugLab", S, 10, 1)
    return p.add("ToolCabinet", N, (6, 4), (8, 4)).add("Shelf", N, (13, 1), (4, 7)).add("StandingLamp", N, (9, 7), (4, 1), (15, 1)).add("Heater", N, (1, 4), (15, 4))

def warehouse19():
    p = Plan("Warehouse19x9", "warehouse 19x9", "entrepôt 19x9", "Thirty-two shelves with aisles and two doors.", "Trente-deux étagères avec allées et deux portes.", 19, 9, "Concrete").door((9, 0), (9, 8))
    return p.add("Shelf", N, *[(x, z) for z in (1, 3, 5, 7) for x in (1, 3, 5, 7, 10, 12, 14, 16)]).add("StandingLamp", N, (1, 4), (17, 4))

def prison17():
    p = Plan("Prison17x9", "prison 17x9", "prison 17x9", "Four cells along one corridor. " + CELLS_EN, "Quatre cellules le long d'un couloir. " + CELLS_FR, 17, 9, "Concrete").wall(1, 3, 15, 3).door((8, 0))
    for x in (1, 5, 9, 13):
        if x > 1: p.wall(x - 1, 4, x - 1, 7)
        p.door((x + 1, 3)).add("Bed", S, (x, 6)).add("Table1x2c", N, (x + 2, 6)).add("DiningChair", N, (x + 2, 5)).add("StandingLamp", N, (x, 4)).add("Heater", N, (x + 2, 4))
    return p.add("StandingLamp", N, (1, 1), (15, 1))

def green24():
    p = Plan("Greenhouse24x13", "large greenhouse 24x13", "grande serre 24x13", "Two sun lamps and forty-eight hydroponics basins. Colonists step over the basins to work.",
             "Deux lampes horticoles et quarante-huit bassins hydroponiques. Les colons enjambent les bassins pour travailler.", 24, 13, "Concrete").door((11, 0))
    return grow(grow(p, 6, 6), 17, 6).add("Heater", N, (1, 1), (22, 1), (1, 11), (22, 11)).add("FirefoamPopper", N, (11, 11))

def power13():
    p = Plan("Power13x7", "power room 13x7", "salle électrique 13x7", "Three wood-fired generators, eight batteries and a firefoam popper. Use stone walls.",
             "Trois générateurs à bois, huit batteries et un extincteur à mousse. Préfère des murs en pierre.", 13, 7, "Concrete").door((6, 0))
    p.add("WoodFiredGenerator", N, (1, 4), (4, 4), (8, 4)).add("Battery", N, *[(x, 1) for x in (1, 2, 3, 4, 8, 9, 10, 11)])
    return p.add("StandingLamp", N, (11, 5)).add("FirefoamPopper", N, (6, 5))

def barn19():
    p = Plan("Barn19x9", "barn 19x9", "étable 19x9", "Thirty-two sleeping boxes, shelves for hay and heating.", "Trente-deux box, des étagères à foin et du chauffage.", 19, 9, "StrawMatting").door((9, 0))
    p.add("AnimalSleepingBox", N, *[(x, z) for z in (2, 4) for x in (2, 3, 4, 5, 6, 7, 11, 12, 13, 14, 15, 16)], *[(x, 6) for x in (2, 3, 4, 5, 13, 14, 15, 16)])
    return p.add("Shelf", N, (7, 7), (10, 7)).add("StandingLamp", N, (9, 7), (1, 1), (17, 1)).add("Heater", N, (1, 7), (17, 7))

# ---- ronds
def disc(name, en, fr, den, dfr, size, r, floor="WoodPlankFloor"):
    """Pièce ronde : l'intérieur est le disque de rayon r, le mur l'entoure."""
    c = size // 2
    inside = lambda x, z: (x - c) ** 2 + (z - c) ** 2 <= r * r
    return Plan(name, en, fr, den, dfr, size, size, floor, lambda x, z: any(inside(x + a, z + b) for a in (-1, 0, 1) for b in (-1, 0, 1)))

def d13(name, en, fr, den, dfr, floor="WoodPlankFloor", door=True):
    p = disc(name, en, fr, den, dfr, 13, 5.8, floor)
    return p.door((6, 0)) if door else p

TOP = (0, 1, 3)  # nord, est, ouest : le sud reste libre pour la porte

def shell_round():
    return d13("ShellRound13", "empty round room 13x13", "pièce ronde vide 13x13", "An empty round room. Its roof needs no columns.", "Une pièce ronde vide. Son toit tient sans colonne.")

def bedroom_round():
    p = disc("BedroomRound9", "round bedroom 9x9", "chambre ronde 9x9", "A round double bedroom.", "Une chambre double ronde.", 9, 3.5).door((4, 0))
    return (p.around("DoubleBed", -1, 2, S, (0,)).around("EndTable", 1, 3, S, (0,)).around("Dresser", 3, 0, W, (0,)).around("StandingLamp", -3, 1, N, (0,))
            .around("Heater", -3, -1, N, (0,)).around("PlantPot", 2, -2, N, (0,)))

def four_round(name, en, fr, den, dfr, floor, doors):
    """Quatre quartiers de disque autour d'un couloir en croix."""
    p = disc(name, en, fr, den, dfr, 17, 7.8, floor); c = 8
    for (x, z), v in list(p.g.items()):
        if v == "." and 1 in (abs(x - c), abs(z - c)) and min(abs(x - c), abs(z - c)) != 0: p.g[x, z] = "#"
    p.door(*doors)
    for a, b in ((1, 4), (4, -1), (-1, -4), (-4, 1)): p.door((c + a, c + b))
    return p

def rooms_round():
    p = four_round("BedroomsRound17", "four round bedrooms 17x17", "quatre chambres en rond 17x17", "Four double bedrooms, one per quarter, around a cross-shaped corridor.",
                   "Quatre chambres doubles, une par quartier, autour d'un couloir en croix.", "WoodPlankFloor", [(8, 0), (8, 16)])
    return p.around("DoubleBed", 4, 2, N).around("EndTable", 6, 2, N).around("Dresser", 3, 6, S).around("StandingLamp", 2, 7, N).around("Heater", 2, 2, N).around("PlantPot", 5, 5, N)

def prison_round():
    p = four_round("PrisonRound17", "round prison 17x17", "prison ronde 17x17", "Four cells, one per quarter, and a single way out. " + CELLS_EN,
                   "Quatre cellules, une par quartier, et une seule sortie. " + CELLS_FR, "Concrete", [(8, 0)])
    return p.around("Bed", 5, 2, N).around("EndTable", 6, 2, N).around("Table1x2c", 3, 6, E).around("DiningChair", 3, 5, N).around("StandingLamp", 2, 7, N).around("Heater", 2, 2, N)

def barracks_round():
    p = d13("BarracksRound13", "round barracks 13x13", "dortoir rond 13x13", "Nine beds around a shared table.", "Neuf lits autour d'une table commune.")
    p.around("Bed", -2, 4, S, TOP).around("Bed", 0, 4, S, TOP).around("Bed", 2, 4, S, TOP).around("EndTable", -1, 5, S, TOP).around("EndTable", 1, 5, S, TOP)
    p.around("Table2x2c", 0, 0, N, (0,)).around("DiningChair", 0, 2, S, (0,)).around("DiningChair", 1, 2, S, (0,)).around("DiningChair", 0, -1, N, (0,)).around("DiningChair", 1, -1, N, (0,))
    return p.around("StandingLamp", 4, 4, N, (0, 2)).around("StandingLamp", -4, 4, N, (0,)).around("Heater", 4, -4, N, (0,)).around("Dresser", -3, -4, N, (0,))

def dining_round():
    p = d13("DiningRound13", "round dining hall 13x13", "salle à manger ronde 13x13", "Twelve seats around a large central table.", "Douze places autour d'une grande table centrale.").door((6, 12))
    p.around("Table3x3c", -1, -1, N, (0,))
    for i in (-1, 0, 1): p.around("DiningChair", i, 2, S)
    return p.around("StandingLamp", 5, 0, N, (0, 2)).around("Heater", 2, -5, N, (0,)).around("Heater", -2, -5, N, (0,)).around("PlantPot", 4, 4, N).around("PlantPot", 2, 5, N, (0,)).around("PlantPot", -2, 5, N, (0,))

def rec_round():
    p = d13("RecreationRound13", "round recreation room 13x13", "salle de loisirs ronde 13x13", "Billiards in the centre, television, chess and the game of Ur around it.",
            "Un billard au centre, entouré d'une télévision, d'échecs et d'un jeu d'Ur.")
    p.around("BilliardsTable", -1, -1, N, (0,)).around("TubeTelevision", 0, 5, S, (0,))
    for i in (-1, 0, 1): p.around("Armchair", i, 2, N, (0,))
    p.around("ChessTable", 0, 4, N, (1,)).around("DiningChair", -1, 4, E, (1,)).around("DiningChair", 1, 4, W, (1,))
    p.around("GameOfUrBoard", 0, 4, N, (3,)).around("DiningChair", -1, 4, E, (3,)).around("DiningChair", 1, 4, W, (3,))
    return p.around("StandingLamp", 4, 4, N, (0, 2)).around("Heater", 4, 4, N, (1, 3)).around("Bookcase", 1, -5, N, (0,)).around("Bookcase", -2, 5, S, (0,)).around("PlantPot", 2, 5, N, (0,)).around("PlantPot", -2, -5, N, (0,))

def kitchen_round():
    p = d13("KitchenRound13", "round kitchen and freezer 13x13", "cuisine et chambre froide rondes 13x13",
            "Freezer with the butcher table in the upper half and a door outside for game, clean kitchen below. Set the coolers to a negative temperature.",
            "Chambre froide et boucherie en haut avec une porte vers l'extérieur pour le gibier, cuisine propre en bas. Règle les climatiseurs sur une température négative.", "SterileTile")
    p.wall(1, 6, 11, 6).door((6, 6), (12, 8))
    one = (0,)
    p.around("Cooler", -1, 6, N, one).around("Cooler", 1, 6, N, one)
    for x, z in ((-5, 1), (-3, 1), (2, 1), (4, 1), (-4, 3), (-2, 3)): p.around("Shelf", x, z, N, one)
    p.around("StandingLamp", -4, 4, N, one).bench("TableButcher", 2, 4, N)
    p.bench("ElectricStove", -4, -1, N).bench("ElectricStove", 2, -1, N).around("Shelf", 1, -5, N, one)
    return p.around("StandingLamp", -4, -3, N, one).around("StandingLamp", 4, -3, N, one)

def infirmary_round():
    p = d13("InfirmaryRound13", "round infirmary 13x13", "infirmerie ronde 13x13", "Nine medical beds in three groups, medicine by the door.", "Neuf lits médicalisés en trois groupes, les médicaments près de la porte.", "SterileTile")
    for x in (-2, 0, 2): p.around("HospitalBed", x, 4, S, TOP)
    p.around("VitalsMonitor", -1, 5, S, TOP).around("VitalsMonitor", 1, 5, S, TOP)
    for x in (-2, -1, 1, 2): p.around("ShelfSmall", x, -5, N, (0,))
    return p.around("StandingLamp", 0, 0, N, (0,)).around("StandingLamp", 4, 4, N, (0, 3)).around("Heater", 4, -4, N, (0, 1))

def workshop_round():
    p = d13("WorkshopRound13", "round workshop 13x13", "atelier rond 13x13", "Three workbenches around two tool cabinets, with shelves beside each bench.",
            "Trois établis autour de deux caisses à outils, avec des étagères à côté de chaque établi.", "Concrete")
    p.bench("ElectricTailoringBench", -1, 5, N).bench("TableMachining", -1, 5, N, (1,)).bench("ElectricSmithy", -1, 5, N, (3,))
    p.around("ToolCabinet", -1, 0, N, (0,)).around("ToolCabinet", -1, -1, N, (0,))
    p.around("Shelf", 2, 4, N, TOP).around("Shelf", -3, 4, N, TOP)
    return p.around("StandingLamp", 4, 4, N, (1, 2)).around("StandingLamp", 1, 0, N, (0,)).around("Heater", 2, -5, N, (0,))

def lab_round():
    p = d13("LabRound13", "round hi-tech laboratory 13x13", "laboratoire hi-tech rond 13x13", "Three hi-tech research benches and two multi-analyzers.",
            "Trois postes de recherche hi-tech et deux multi-analyseurs.", "SterileTile")
    p.bench("HiTechResearchBench", -2, 4, N, TOP).around("MultiAnalyzer", -2, 1, N, (0,)).around("MultiAnalyzer", 1, 1, N, (0,))
    return p.around("StandingLamp", 4, 4, N, (0, 3)).around("Bookcase", 1, -5, N, (0,)).around("Bookcase", -2, -5, N, (0,)).around("Heater", 4, -4, N, (0, 1))

def warehouse_round():
    p = d13("WarehouseRound13", "round warehouse 13x13", "entrepôt rond 13x13", "Twenty shelves with a central aisle and two doors.", "Vingt étagères avec une allée centrale et deux portes.", "Concrete").door((6, 12))
    for z in (-4, -2, 0, 2, 4):
        for x in (1, 3, -2, -4): p.around("Shelf", x, z, N, (0,))
    return p.around("StandingLamp", 5, 1, N, (0,)).around("StandingLamp", -5, 1, N, (0,))

def green_round():
    p = d13("GreenhouseRound13", "round greenhouse 13x13", "serre ronde 13x13", "The exact shape of a sun lamp's light, with no wasted wall. " + GROW_EN,
            "La forme exacte de la lumière d'une lampe horticole, sans mur perdu. " + GROW_FR, "Concrete", False).door((8, 0))
    return grow(p, 6, 6, [(2, -5)])

def power_round():
    p = disc("PowerRound9", "round power room 9x9", "salle électrique ronde 9x9", "One wood-fired generator, four batteries and a firefoam popper. Use stone walls.",
             "Un générateur à bois, quatre batteries et un extincteur à mousse. Préfère des murs en pierre.", 9, 3.5, "Concrete").door((4, 0))
    p.around("WoodFiredGenerator", -1, 2, N, (0,))
    for x, z in ((-3, 0), (3, 0), (-2, -2), (2, -2)): p.around("Battery", x, z, N, (0,))
    return p.around("StandingLamp", 2, 2, N, (0,)).around("FirefoamPopper", -2, 2, N, (0,))

def barn_round():
    p = d13("BarnRound13", "round barn 13x13", "étable ronde 13x13", "Twenty-four sleeping boxes in a ring.", "Vingt-quatre box en anneau.", "StrawMatting")
    for x, z in ((1, 3), (2, 3), (1, 4), (-1, 3), (-2, 3), (-1, 4)): p.around("AnimalSleepingBox", x, z, N)
    return p.around("StandingLamp", 0, 0, N, (0,)).around("StandingLamp", 4, 4, N, (0, 2)).around("Heater", 4, 4, N, (1, 3)).around("Shelf", -1, 5, S, (0,))


six = lambda: bedroom_row(3, "Bedrooms13x17", "six bedrooms 13x17", "six chambres 13x17", "Six double bedrooms on both sides of a wide corridor.", "Six chambres doubles de part et d'autre d'un large couloir.")
eight = lambda: bedroom_row(4, "Bedrooms17", "eight bedrooms 17x17", "huit chambres 17x17", "Eight double bedrooms on both sides of a wide corridor.", "Huit chambres doubles de part et d'autre d'un large couloir.")

BOOK = {
    "Square": [("Bedroom", bedroom5, bedroom7, quad, eight), ("Barracks", barracks), ("Dining", dining, rec11), ("Kitchen", kitchen), ("Hospital", infirmary9, infirmary),
               ("Workshop", workshop), ("Laboratory", lab7, lab14), ("Storage", warehouse7, warehouse), ("Prison", prison13), ("Greenhouse", green13), ("Power", power9), ("Barn", barn13), ("Empty", shell7, shell)],
    "Rectangle": [("Bedroom", bedroom5x7, six), ("Barracks", barracks17), ("Dining", dining19), ("Kitchen", kitchen17), ("Hospital", infirmary15), ("Workshop", workshop17),
                  ("Laboratory", lab1, lab2), ("Storage", warehouse19), ("Prison", prison17), ("Greenhouse", green24), ("Power", power13), ("Barn", barn19), ("Empty", shell_rect)],
    "Round": [("Bedroom", bedroom_round, rooms_round), ("Barracks", barracks_round), ("Dining", dining_round, rec_round), ("Kitchen", kitchen_round), ("Hospital", infirmary_round), ("Workshop", workshop_round),
              ("Laboratory", lab_round), ("Storage", warehouse_round), ("Prison", prison_round), ("Greenhouse", green_round), ("Power", power_round), ("Barn", barn_round), ("Empty", shell_round)],
    "Other": [("Base", lhouse, base), ("Dining", cross)],
}
SHAPES = [("Square", "plans-carres", [((20, 20, 108, 108), "rectangle")]), ("Rectangle", "plans-rectangles", [((10, 34, 118, 94), "rectangle")]),
          ("Round", "plans-ronds", [((18, 18, 110, 110), "ellipse")]), ("Other", "plans-autres", [((16, 16, 62, 112), "rectangle"), ((54, 66, 112, 112), "rectangle")])]
PLANS = []
for shape, groups in BOOK.items():
    for room, *makers in groups:
        for make in makers:
            plan = make(); plan.shape, plan.room = shape, room; PLANS.append(plan)




def feeds(t):
    """Cases d'où un câble alimente l'objet."""
    cells = rect(*t)[0]
    if D[t[0]][1] == 2: return {(x + a, z + b) for x, z in cells for a, b in VEC} - set(cells)
    return {(x + a, z + b) for x, z in cells for a in range(-6, 7) for b in range(-6, 7)}


def autowire(p):
    """Réseau de câbles court, caché sous les murs et les portes, qui alimente tout le plan."""
    walls = {c for c, v in p.g.items() if v in "#D"}
    need = [feeds(t) & walls for t in p.t if D[t[0]][1]]
    if not need: return
    best = None
    for start in sorted(min(need, key=len))[:60]:
        net, left = {start}, [n for n in need if start not in n]
        while left:
            q, prev, hit = deque(sorted(net)), dict.fromkeys(net), None
            while q and hit is None:
                c = q.popleft()
                for a, b in VEC:
                    n = c[0] + a, c[1] + b
                    if n in walls and n not in prev:
                        prev[n] = c; q.append(n)
                        if any(n in s for s in left): hit = n; break
            if hit is None: break
            while hit is not None: net.add(hit); hit = prev[hit]
            left = [n for n in left if not n & net]
        if not left and (best is None or len(net) < len(best)): best = net
    p.wires = best or set()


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
    hold = [c for c, v in p.g.items() if v in "#D"] + [t[1:3] for t in p.t if t[0] == "Column"]
    # fermeture : l'extérieur ne doit pas toucher l'intérieur
    for (x, z), v in p.g.items():
        if v == ".":
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    if p.g.get((x + a, z + b), "_") == "_": err.append(f"trou près de {(x, z)}")
            if not any((x - a) ** 2 + (z - b) ** 2 <= 6.9 ** 2 for a, b in hold):
                err.append(f"toit non soutenu en {(x, z)}")
    # une porte relie deux côtés opposés dégagés
    solid = {c for c, d in occ.items() if d not in WALKABLE}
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
        if D[t[0]][1] and not feeds(t) & p.wires: err.append(f"{t} sans câble à portée")
    # chevets contre une tête de lit (tête du côté opposé à la rotation)
    heads = set()
    for d, x, z, r in p.t:
        if d.endswith("Bed"):
            cells, w, h = rect(d, x, z, r); a, b = VEC[r]
            heads |= {c for c in cells if (c[0] - a, c[1] - b) not in cells}
    for d, x, z, r in p.t:
        if d == "EndTable" and not any((x + a, z + b) in heads for a, b in VEC): err.append(f"chevet isolé {(x, z)}")
    # liaisons entre meubles
    mid = lambda t: (t[1] + rect(*t)[1] / 2, t[2] + rect(*t)[2] / 2)
    near = lambda t, d, r: sum((mid(t)[0] - mid(u)[0]) ** 2 + (mid(t)[1] - mid(u)[1]) ** 2 <= r * r for u in p.t if u[0] == d)
    for t in p.t:
        if t[0] in TOOLED and near(t, "ToolCabinet", 8) < 2: err.append(f"{t} : moins de deux caisses à outils")
        if t[0] == "HiTechResearchBench" and not near(t, "MultiAnalyzer", 4): err.append(f"{t} : analyseur trop loin")
        if t[0] == "HospitalBed" and not any(u[0] == "VitalsMonitor" and any(max(abs(u[1] - x), abs(u[2] - z)) <= 1 for x, z in rect(*t)[0]) for u in p.t):
            err.append(f"{t} : sans moniteur")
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
        autowire(p)
        for e in check(p): bad += 1; print(p.name, ":", e)
    if bad: sys.exit(f"{bad} erreur(s), rien n'est écrit")
    o = ['<?xml version="1.0" encoding="utf-8"?>', "<!-- Généré par tools/build_plans.py -->", "<Defs>"]
    fr = ['<?xml version="1.0" encoding="utf-8"?>', "<LanguageData>"]
    for i, p in enumerate(PLANS):
        o += ["  <ReadyMadeRooms.PresetPlanDef>", f"    <defName>RMR_{p.name}</defName>", f"    <label>{escape(p.en)}</label>",
              f"    <description>{escape(p.den)}</description>", f"    <iconPath>ReadyMadeRooms/{p.name}</iconPath>", f"    <order>{(i + 1) * 10}</order>", f"    <shape>{p.shape}</shape>", f"    <room>{p.room}</room>",
              f"    <floor>{p.floor}</floor>", "    <rows>"] + [f"      <li>{r}</li>" for r in p.rows()] + ["    </rows>"]
        if p.t:
            o.append("    <things>")
            for d, x, z, r in p.t:
                fb = "".join(f"<li>{f}</li>" for f in D[d][4])
                o.append(f"      <li><def>{d}</def><at>({x},{z})</at><rot>{ROT[r]}</rot>" + (f"<fallbacks>{fb}</fallbacks>" if fb else "") + "</li>")
            o.append("    </things>")
        o.append("  </ReadyMadeRooms.PresetPlanDef>")
        fr += [f"  <RMR_{p.name}.label>{escape(p.fr)}</RMR_{p.name}.label>", f"  <RMR_{p.name}.description>{escape(p.dfr)}</RMR_{p.name}.description>"]
        c = max(2, 248 // max(p.w, p.h)); a = draw(p, min(c, 24)); im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
        im.paste(a, ((256 - a.width) // 2, (256 - a.height) // 2)); d = os.path.join(ROOT, "Textures/ReadyMadeRooms"); os.makedirs(d, exist_ok=True)
        im.save(f"{d}/{p.name}.png")
    write("Defs/PresetPlans.xml", "\n".join(o + ["</Defs>", ""]))
    write("Languages/French/DefInjected/ReadyMadeRooms.PresetPlanDef/PresetPlans.xml", "\n".join(fr + ["</LanguageData>", ""]))
    # une planche d'aperçu par forme, et une icône par forme
    try: font = ImageFont.truetype("DejaVuSans.ttf", 14)
    except OSError: font = ImageFont.load_default(14)
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    for shape, file, icon in SHAPES:
        c, x, y, line, spots = 14, 20, 14, 0, []
        for p in (q for q in PLANS if q.shape == shape):
            w = max(p.w * c, int(font.getlength(p.fr)))
            if x + w > 1330: x, y, line = 20, y + line, 0
            spots.append((p, x, y)); x += w + 24; line = max(line, p.h * c + 46)
        sheet = Image.new("RGB", (1350, y + line), "#20272d"); g = ImageDraw.Draw(sheet)
        for p, x, y in spots:
            im = draw(p, c); g.text((x, y), p.fr, fill="white", font=font); sheet.paste(im, (x, y + 22), im)
        sheet.save(os.path.join(ROOT, f"docs/{file}.png"))
        im = Image.new("RGBA", (128, 128), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
        for box, kind in icon: getattr(g, kind)(box, fill="#3d4a55", outline="#d9dde0", width=9)
        im.save(os.path.join(ROOT, f"Textures/ReadyMadeRooms/Shape{shape}.png"))
    os.makedirs(os.path.join(ROOT, "About"), exist_ok=True)
    # vignette du Workshop
    big = lambda n: ImageFont.truetype("DejaVuSans-Bold.ttf", n)
    pick = {p.name: p for p in PLANS}
    pv = Image.new("RGB", (640, 360), "#20272d"); g = ImageDraw.Draw(pv)
    g.text((320, 44), "Ready-Made Rooms", fill="white", font=big(46), anchor="mm")
    g.text((320, 88), f"{len(PLANS)} furnished plans, one click to place", fill="#ffe27a", font=big(18), anchor="mm")
    for name, x in (("Bedrooms13", 28), ("RecreationRound13", 229), ("CrossRec13", 430)):
        im = draw(pick[name], 14); pv.paste(im, (x, 134), im)
    pv.save(os.path.join(ROOT, "About/Preview.png"))
    print(len(PLANS), "plans vérifiés et générés")


if __name__ == "__main__": main()
