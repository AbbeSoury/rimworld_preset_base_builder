using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace PresetBaseBuilder;

/// <summary>Premier niveau du menu : la forme.</summary>
public enum PlanShape { Square, Rectangle, Round, Other }

/// <summary>Second niveau du menu : l'usage de la pièce, dans l'ordre d'affichage.</summary>
public enum PlanRoom { Base, Bedroom, Barracks, Dining, Kitchen, Hospital, Workshop, Laboratory, Storage, Prison, Greenhouse, Power, Barn, Empty }

/// <summary>Un meuble du plan. <c>at</c> est le coin bas gauche de la surface occupée.</summary>
public class PlanThing
{
    public ThingDef def;
    public IntVec2 at;
    public Rot4 rot = Rot4.North;
    /// <summary>Remplaçants, par ordre de préférence, quand la recherche de <c>def</c> n'est pas faite.</summary>
    public List<ThingDef> fallbacks;
}

/// <summary>
/// Un plan préfabriqué. Grille (première ligne = nord) :
/// # mur, % mur + câble, D porte, + porte + câble, . intérieur, ~ intérieur + câble, _ dehors.
/// </summary>
public class PresetPlanDef : Def
{
    [NoTranslate] public string iconPath;
    public int order;
    public PlanShape shape;
    public PlanRoom room;
    public TerrainDef floor;
    [NoTranslate] public List<string> rows = new();
    public List<PlanThing> things = new();

    private Texture2D icon;
    /// <summary>Image du plan, chargée au premier affichage.</summary>
    public Texture2D Icon => icon ??= iconPath.NullOrEmpty() ? BaseContent.BadTex : ContentFinder<Texture2D>.Get(iconPath);

    public int Width => rows.Count == 0 ? 0 : rows[0].Length;
    public int Height => rows.Count;

    /// <summary>Symbole à la case (x, z), z = 0 étant la ligne du bas.</summary>
    public char At(int x, int z) =>
        x < 0 || z < 0 || x >= Width || z >= Height ? '_' : rows[Height - 1 - z][x];

    public override IEnumerable<string> ConfigErrors()
    {
        foreach (string e in base.ConfigErrors()) yield return e;
        if (rows.Count == 0) { yield return "rows is empty"; yield break; }
        for (int i = 0; i < rows.Count; i++)
        {
            if (rows[i].Length != Width) yield return $"row {i + 1} has {rows[i].Length} cells, expected {Width}";
            foreach (char c in rows[i])
                if ("#%D+.~_".IndexOf(c) < 0) yield return $"row {i + 1}: unknown symbol '{c}'";
        }
    }
}
