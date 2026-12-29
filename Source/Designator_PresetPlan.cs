using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace PresetBaseBuilder;

/// <summary>Pose un plan entier : aperçu sous la souris, rotation, puis plans de construction.</summary>
public class Designator_PresetPlan : Designator
{
    private const float PanelWidth = 300f, PanelHeight = 214f, RefreshSeconds = 0.25f;
    private static readonly Color ReadyColor = new(0.5f, 1f, 0.6f, 0.4f);
    private static readonly Color BlockedColor = new(1f, 0.25f, 0.2f, 0.5f);

    private readonly PresetPlanDef plan;
    private readonly List<IntVec3> blockedCells = new();
    private Rot4 rot = Rot4.North;

    private ResolvedPlan resolved;
    private Rot4 resolvedRot;
    private int resolvedVersion = -1;

    private IntVec3 evaluatedAt = IntVec3.Invalid;
    private float evaluatedTime;

    public Designator_PresetPlan(PresetPlanDef plan)
    {
        this.plan = plan;
        defaultLabel = plan.LabelCap;
        defaultDesc = plan.description;
        icon = plan.iconPath.NullOrEmpty() ? BaseContent.BadTex : ContentFinder<Texture2D>.Get(plan.iconPath);
        soundDragSustain = SoundDefOf.Designate_DragStandard;
        soundDragChanged = SoundDefOf.Designate_DragStandard_Changed;
        soundSucceeded = SoundDefOf.Designate_PlaceBuilding;
        useMouseIcon = false;
    }

    public override void Selected()
    {
        base.Selected();
        resolved = null; // les recherches ont pu avancer depuis la dernière fois
    }

    private ResolvedPlan Current
    {
        get
        {
            if (resolved == null || resolvedRot != rot || resolvedVersion != PlanOptions.version)
            {
                resolved = new ResolvedPlan(plan, rot);
                resolvedRot = rot;
                resolvedVersion = PlanOptions.version;
                evaluatedAt = IntVec3.Invalid;
            }
            return resolved;
        }
    }

    private ResolvedPlan EvaluatedAt(IntVec3 cell, bool force = false)
    {
        ResolvedPlan p = Current;
        if (force || evaluatedAt != cell || Time.realtimeSinceStartup - evaluatedTime > RefreshSeconds)
        {
            p.Evaluate(cell, Map);
            evaluatedAt = cell;
            evaluatedTime = Time.realtimeSinceStartup;
            blockedCells.Clear();
            foreach (PlacedPart part in p.parts)
                if (part.state == CellState.Blocked)
                    foreach (IntVec3 c in GenAdj.OccupiedRect(cell + part.offset, part.rot, part.def.Size))
                        if (c.InBounds(Map)) blockedCells.Add(c);
        }
        return p;
    }

    public override AcceptanceReport CanDesignateCell(IntVec3 loc)
    {
        if (!loc.InBounds(Map)) return false;
        ResolvedPlan p = EvaluatedAt(loc, true);
        int blocked = p.parts.Count(x => x.state == CellState.Blocked);
        if (!p.parts.Any(x => x.state == CellState.Ready))
            return blocked == 0 ? "PBB_AlreadyDone".Translate() : "PBB_NothingFits".Translate();
        if (blocked > 0 && !ShiftHeld)
        {
            string reason = p.parts.First(x => x.state == CellState.Blocked).reason;
            string text = "PBB_Blocked".Translate(blocked);
            return reason.NullOrEmpty() ? text : text + " (" + reason + ")";
        }
        return true;
    }

    private static bool ShiftHeld => Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift);

    public override void DesignateSingleCell(IntVec3 c)
    {
        ResolvedPlan p = EvaluatedAt(c, true);
        foreach (PlacedPart part in p.parts)
            if (part.state == CellState.Ready) Place(part, c + part.offset);
        if (p.notResearched.Count > 0)
            Messages.Message("PBB_NotResearched".Translate(p.notResearched.ToCommaList()), MessageTypeDefOf.NeutralEvent, false);
        evaluatedAt = IntVec3.Invalid;
    }

    private void Place(PlacedPart p, IntVec3 c)
    {
        // Comme le jeu : pose immédiate en mode dieu ou pour ce qui ne demande aucun travail.
        if (DebugSettings.godMode || p.def.GetStatValueAbstract(StatDefOf.WorkToBuild, p.stuff) == 0f)
        {
            if (p.def is TerrainDef terrain) { Map.terrainGrid.SetTerrain(c, terrain); return; }
            Thing thing = ThingMaker.MakeThing((ThingDef)p.def, p.stuff);
            thing.SetFactionDirect(Faction.OfPlayer);
            GenSpawn.Spawn(thing, c, Map, p.rot);
            return;
        }
        GenSpawn.WipeExistingThings(c, p.rot, p.def.blueprintDef, Map, DestroyMode.Deconstruct);
        GenConstruct.PlaceBlueprintForBuild(p.def, c, Map, p.rot, Faction.OfPlayer, p.stuff);
    }

    public override void SelectedUpdate()
    {
        if (ArchitectCategoryTab.InfoRect.Contains(UI.MousePositionOnUIInverted)) return;
        IntVec3 cell = UI.MouseCell();
        if (!cell.InBounds(Map)) return;
        foreach (PlacedPart part in EvaluatedAt(cell).parts)
        {
            // Sols et câbles restent invisibles pour garder l'aperçu lisible.
            if (part.state == CellState.Done || part.def is not ThingDef def || def == ThingDefOf.PowerConduit) continue;
            IntVec3 c = cell + part.offset;
            if (!c.InBounds(Map)) continue;
            GhostDrawer.DrawGhostThing(c, part.rot, def, null, part.state == CellState.Ready ? ReadyColor : BlockedColor,
                AltitudeLayer.Blueprint, null, false, part.stuff);
        }
        if (blockedCells.Count > 0) GenDraw.DrawFieldEdges(blockedCells, Color.red);
    }

    public override void SelectedProcessInput(Event ev)
    {
        base.SelectedProcessInput(ev);
        if (ev.type != EventType.KeyDown) return;
        if (KeyBindingDefOf.Designator_RotateLeft.KeyDownEvent) { Rotate(RotationDirection.Counterclockwise); ev.Use(); }
        else if (KeyBindingDefOf.Designator_RotateRight.KeyDownEvent) { Rotate(RotationDirection.Clockwise); ev.Use(); }
    }

    private void Rotate(RotationDirection dir) => rot = rot.Rotated(dir);

    public override void DoExtraGuiControls(float leftX, float bottomY)
    {
        var rect = new Rect(leftX, bottomY - PanelHeight, PanelWidth, PanelHeight);
        Find.WindowStack.ImmediateWindow(741306117, rect, WindowLayer.GameUI, () =>
        {
            Rect inner = new Rect(0f, 0f, PanelWidth, PanelHeight).ContractedBy(10f);
            float y = inner.y, half = (inner.width - 8f) / 2f;
            Text.Font = GameFont.Small;
            if (Widgets.ButtonText(new Rect(inner.x, y, half, 30f), "PBB_RotateLeft".Translate(KeyBindingDefOf.Designator_RotateLeft.MainKeyLabel)))
                Rotate(RotationDirection.Counterclockwise);
            if (Widgets.ButtonText(new Rect(inner.x + half + 8f, y, half, 30f), "PBB_RotateRight".Translate(KeyBindingDefOf.Designator_RotateRight.MainKeyLabel)))
                Rotate(RotationDirection.Clockwise);
            y += 36f;
            if (Widgets.ButtonText(new Rect(inner.x, y, inner.width, 30f), "PBB_Walls".Translate(PlanOptions.WallStuff.LabelCap)))
                OpenStuffMenu(ThingDefOf.Wall, s => PlanOptions.wallStuff = s);
            y += 34f;
            if (Widgets.ButtonText(new Rect(inner.x, y, inner.width, 30f), "PBB_Furniture".Translate(PlanOptions.FurnitureStuff.LabelCap)))
                OpenStuffMenu(ThingDefOf.Door, s => PlanOptions.furnitureStuff = s);
            y += 38f;
            Toggle(inner, ref y, "PBB_WithFurniture", ref PlanOptions.furniture);
            Toggle(inner, ref y, "PBB_WithPower", ref PlanOptions.power);
            Toggle(inner, ref y, "PBB_WithFloors", ref PlanOptions.floors);
        });
    }

    private static void Toggle(Rect inner, ref float y, string key, ref bool value)
    {
        bool before = value;
        Widgets.CheckboxLabeled(new Rect(inner.x, y, inner.width, 24f), key.Translate(), ref value);
        if (before != value) PlanOptions.version++;
        y += 28f;
    }

    private void OpenStuffMenu(ThingDef sample, System.Action<ThingDef> set)
    {
        Map map = Map;
        List<FloatMenuOption> options = PlanOptions.Choices(sample)
            .OrderByDescending(s => map.resourceCounter.GetCount(s)).ThenBy(s => s.label)
            .Select(s => new FloatMenuOption(s.LabelCap + " (" + map.resourceCounter.GetCount(s) + ")",
                () => { set(s); PlanOptions.version++; }, s)).ToList();
        if (options.Count > 0) Find.WindowStack.Add(new FloatMenu(options));
    }

    public override void DrawPanelReadout(ref float curY, float width)
    {
        Text.Font = GameFont.Small;
        Color old = GUI.color;
        foreach (ThingDefCountClass c in Current.cost)
        {
            Widgets.ThingIcon(new Rect(0f, curY, 22f, 22f), c.thingDef);
            if (Map.resourceCounter.GetCount(c.thingDef) < c.count) GUI.color = Color.red;
            Widgets.Label(new Rect(28f, curY + 1f, width - 28f, 24f), c.count + " " + c.thingDef.label);
            GUI.color = old;
            curY += 23f;
        }
    }
}
