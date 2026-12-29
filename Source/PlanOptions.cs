using System.Collections.Generic;
using RimWorld;
using Verse;

namespace PresetBaseBuilder;

/// <summary>Choix du joueur, communs à tous les plans et gardés pendant la session de jeu.</summary>
public static class PlanOptions
{
    public static ThingDef wallStuff;
    public static ThingDef furnitureStuff;
    public static bool furniture = true;
    public static bool floors;
    public static bool power = true;

    /// <summary>Change à chaque modification, pour recalculer le plan affiché.</summary>
    public static int version;

    public static ThingDef WallStuff => wallStuff ??= ThingDefOf.WoodLog;
    public static ThingDef FurnitureStuff => furnitureStuff ??= ThingDefOf.WoodLog;

    /// <summary>Matériau préféré s'il convient, sinon le bois, sinon celui du jeu (tissu pour un fauteuil, par exemple).</summary>
    public static ThingDef StuffFor(ThingDef def, ThingDef preferred)
    {
        if (!def.MadeFromStuff) return null;
        if (preferred.stuffProps != null && preferred.stuffProps.CanMake(def)) return preferred;
        if (ThingDefOf.WoodLog.stuffProps.CanMake(def)) return ThingDefOf.WoodLog;
        return GenStuff.DefaultStuffFor(def);
    }

    public static IEnumerable<ThingDef> Choices(ThingDef sample) => GenStuff.AllowedStuffsFor(sample);
}
