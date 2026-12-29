using System.Collections.Generic;
using RimWorld;
using Verse;

namespace PresetBaseBuilder;

public enum CellState { Ready, Done, Blocked }

/// <summary>Un élément prêt à poser, décalé par rapport à la case centrale du plan.</summary>
public class PlacedPart
{
    public BuildableDef def;
    public ThingDef stuff;
    public IntVec3 offset;
    public Rot4 rot;
    public bool isWall;
    /// <summary>Tous les objets qui comptent comme « déjà fait » ici (l'original et ses remplaçants).</summary>
    public List<ThingDef> accepted;
    public CellState state;
    public string reason;
}

/// <summary>Un plan après rotation, choix des matériaux et prise en compte des recherches.</summary>
public class ResolvedPlan
{
    public readonly List<PlacedPart> parts = new();
    public readonly List<ThingDefCountClass> cost = new();
    public readonly HashSet<string> notResearched = new();

    public ResolvedPlan(PresetPlanDef plan, Rot4 rot)
    {
        IntVec3 pivot = new(plan.Width / 2, 0, plan.Height / 2);
        var replacedWalls = new HashSet<IntVec2>();
        var furniture = new List<PlacedPart>();

        foreach (PlanThing t in plan.things)
        {
            if (t.def == null) continue;
            // Un objet encastré (climatiseur) remplace le mur, même quand le mobilier est masqué.
            char symbol = plan.At(t.at.x, t.at.z);
            bool inWall = symbol == '#' || symbol == '%';
            if (!PlanOptions.furniture && !inWall) continue;
            ThingDef def = Choose(t);
            if (def == null) continue;
            if (inWall) replacedWalls.Add(t.at);
            furniture.Add(MakeThing(def, t, pivot, rot));
        }

        var floors = new List<PlacedPart>();
        var conduits = new List<PlacedPart>();
        ThingDef conduit = ThingDefOf.PowerConduit;
        bool wire = PlanOptions.power && conduit.IsResearchFinished;
        bool floor = PlanOptions.floors && plan.floor != null;
        if (floor && !plan.floor.IsResearchFinished)
        {
            notResearched.Add(plan.floor.label);
            floor = false;
        }

        for (int x = 0; x < plan.Width; x++)
        for (int z = 0; z < plan.Height; z++)
        {
            char c = plan.At(x, z);
            if (c == '_') continue;
            IntVec3 offset = (new IntVec3(x, 0, z) - pivot).RotatedBy(rot);
            bool wall = c == '#' || c == '%';
            bool door = c == 'D' || c == '+';
            if (wall && !replacedWalls.Contains(new IntVec2(x, z)))
                parts.Add(new PlacedPart { def = ThingDefOf.Wall, stuff = PlanOptions.StuffFor(ThingDefOf.Wall, PlanOptions.WallStuff), offset = offset, rot = Rot4.North, isWall = true });
            if (door)
                parts.Add(new PlacedPart { def = ThingDefOf.Door, stuff = PlanOptions.StuffFor(ThingDefOf.Door, PlanOptions.FurnitureStuff), offset = offset, rot = Rot4.North });
            if (wire && (c == '%' || c == '+' || c == '~'))
                conduits.Add(new PlacedPart { def = conduit, offset = offset, rot = Rot4.North });
            if (floor && !wall)
                floors.Add(new PlacedPart { def = plan.floor, offset = offset, rot = Rot4.North });
        }

        parts.AddRange(furniture);
        parts.AddRange(conduits);
        parts.AddRange(floors);
        ComputeCost();
    }

    /// <summary>L'objet demandé, ou son premier remplaçant disponible ; null si rien n'est constructible.</summary>
    private ThingDef Choose(PlanThing t)
    {
        if (Usable(t.def)) return t.def;
        if (t.fallbacks != null)
            foreach (ThingDef f in t.fallbacks)
                if (f != null && Usable(f)) return f;
        if (!t.def.IsResearchFinished) notResearched.Add(t.def.label);
        return null;
    }

    private static bool Usable(ThingDef def) =>
        def.IsResearchFinished && (PlanOptions.power || !def.HasComp(typeof(CompPowerTrader)));

    private static PlacedPart MakeThing(ThingDef def, PlanThing t, IntVec3 pivot, Rot4 planRot)
    {
        // Rectangle occupé dans le plan non tourné, puis tourné avec lui.
        CellRect local = GenAdj.OccupiedRect(IntVec3.Zero, t.rot, def.size);
        IntVec3 a = (new IntVec3(t.at.x, 0, t.at.z) - pivot).RotatedBy(planRot);
        IntVec3 b = (new IntVec3(t.at.x + local.Width - 1, 0, t.at.z + local.Height - 1) - pivot).RotatedBy(planRot);
        CellRect target = CellRect.FromLimits(a, b);
        Rot4 rot = new((t.rot.AsInt + planRot.AsInt) % 4);
        if (!def.rotatable && def.size.x == def.size.z) rot = Rot4.North;
        // Le centre d'un objet de taille paire dépend de sa rotation : on laisse le jeu le dire.
        IntVec3 center = target.Min - GenAdj.OccupiedRect(IntVec3.Zero, rot, def.size).Min;

        var accepted = new List<ThingDef> { t.def };
        if (t.fallbacks != null) accepted.AddRange(t.fallbacks);
        return new PlacedPart
        {
            def = def, stuff = PlanOptions.StuffFor(def, PlanOptions.FurnitureStuff),
            offset = center, rot = rot, accepted = accepted
        };
    }

    private void ComputeCost()
    {
        var totals = new Dictionary<ThingDef, int>();
        foreach (PlacedPart p in parts)
        {
            List<ThingDefCountClass> list = p.def.CostListAdjusted(p.stuff, false);
            if (list == null) continue;
            foreach (ThingDefCountClass c in list)
                totals[c.thingDef] = totals.TryGetValue(c.thingDef, out int n) ? n + c.count : c.count;
        }
        foreach (KeyValuePair<ThingDef, int> kv in totals) cost.Add(new ThingDefCountClass(kv.Key, kv.Value));
        cost.Sort((l, r) => r.count.CompareTo(l.count));
    }

    /// <summary>Met à jour l'état de chaque élément pour un plan centré sur <paramref name="root"/>.</summary>
    public void Evaluate(IntVec3 root, Map map)
    {
        foreach (PlacedPart p in parts)
        {
            p.reason = null;
            IntVec3 c = root + p.offset;
            foreach (IntVec3 cell in GenAdj.OccupiedRect(c, p.rot, p.def.Size))
                if (!cell.InBounds(map)) { p.reason = "OutOfBounds".Translate(); break; }
            if (p.reason != null) { p.state = CellState.Blocked; continue; }
            if (IsDone(p, c, map)) { p.state = CellState.Done; continue; }
            AcceptanceReport r = GenConstruct.CanPlaceBlueprintAt(p.def, c, p.rot, map, DebugSettings.godMode, null, null, p.stuff);
            p.state = r.Accepted ? CellState.Ready : CellState.Blocked;
            p.reason = r.Reason;
        }
    }

    private static bool IsDone(PlacedPart p, IntVec3 c, Map map)
    {
        if (p.def is TerrainDef && map.terrainGrid.TerrainAt(c) == p.def) return true;
        foreach (Thing t in c.GetThingList(map))
        {
            BuildableDef built = GenConstruct.BuiltDefOf(t.def);
            if (built == p.def) return true;
            if (built is not ThingDef other) continue;
            // La roche, un autre mur ou la porte d'une pièce voisine ferment la pièce tout aussi bien.
            if (p.isWall && other.building != null && (other.building.isNaturalRock || other.IsWall || other.IsDoor)) return true;
            if (p.accepted != null && p.accepted.Contains(other)) return true;
        }
        return false;
    }
}
