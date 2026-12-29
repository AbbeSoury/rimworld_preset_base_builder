using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace PresetBaseBuilder;

/// <summary>Bibliothèque de plans : la forme en haut, le type de pièce à gauche, les plans à droite.</summary>
public class Window_PlanLibrary : Window
{
    private const float SideWidth = 190f, CardWidth = 152f, CardHeight = 186f, Gap = 10f, ImageSize = 132f;

    // Gardé d'une ouverture à l'autre ; null = toutes les pièces.
    private static PlanRoom? room;

    private PlanShape shape;
    private List<PresetPlanDef> plans;
    private List<PlanRoom> rooms;
    private Vector2 scroll;

    public override Vector2 InitialSize => new(900f, 640f);

    public Window_PlanLibrary(PlanShape shape)
    {
        doCloseX = true;
        closeOnClickedOutside = true;
        absorbInputAroundWindow = false;
        draggable = true;
        Show(shape);
    }

    private void Show(PlanShape newShape)
    {
        shape = newShape;
        plans = DefDatabase<PresetPlanDef>.AllDefsListForReading
            .Where(p => p.shape == shape && p.rows.Count > 0).OrderBy(p => p.order).ToList();
        rooms = plans.Select(p => p.room).Distinct().OrderBy(r => (int)r).ToList();
        if (room.HasValue && !rooms.Contains(room.Value)) room = null;
        scroll = Vector2.zero;
    }

    public override void DoWindowContents(Rect inRect)
    {
        Text.Font = GameFont.Medium;
        Widgets.Label(new Rect(0f, 0f, inRect.width - 40f, 34f), "PBB_LibraryTitle".Translate());
        Text.Font = GameFont.Small;

        var shapes = (PlanShape[])Enum.GetValues(typeof(PlanShape));
        float w = (inRect.width - Gap * (shapes.Length - 1)) / shapes.Length;
        for (int i = 0; i < shapes.Length; i++)
            if (Choice(new Rect(i * (w + Gap), 42f, w, 34f), ("PBB_Shape" + shapes[i]).Translate(), shapes[i] == shape))
                Show(shapes[i]);

        float y = 90f;
        if (Choice(new Rect(0f, y, SideWidth, 30f), "PBB_RoomAll".Translate(), room == null)) Pick(null);
        foreach (PlanRoom r in rooms)
        {
            y += 34f;
            if (Choice(new Rect(0f, y, SideWidth, 30f), ("PBB_Room" + r).Translate(), room == r)) Pick(r);
        }

        DrawPlans(new Rect(SideWidth + 16f, 90f, inRect.width - SideWidth - 16f, inRect.height - 90f));
    }

    private void Pick(PlanRoom? r)
    {
        room = r;
        scroll = Vector2.zero;
    }

    private static bool Choice(Rect rect, string label, bool selected)
    {
        bool clicked = Widgets.ButtonText(rect, label);
        if (selected) Widgets.DrawBox(rect, 2);
        return clicked;
    }

    private void DrawPlans(Rect outer)
    {
        List<PresetPlanDef> shown = room == null ? plans : plans.Where(p => p.room == room).ToList();
        int columns = Mathf.Max(1, Mathf.FloorToInt((outer.width - 16f + Gap) / (CardWidth + Gap)));
        int lines = (shown.Count + columns - 1) / columns;
        var view = new Rect(0f, 0f, outer.width - 16f, lines * (CardHeight + Gap));
        PresetPlanDef chosen = null;

        Widgets.BeginScrollView(outer, ref scroll, view);
        for (int i = 0; i < shown.Count; i++)
        {
            var card = new Rect(i % columns * (CardWidth + Gap), i / columns * (CardHeight + Gap), CardWidth, CardHeight);
            if (DrawCard(card, shown[i])) chosen = shown[i];
        }
        Widgets.EndScrollView();

        if (chosen == null) return;
        Close();
        Find.DesignatorManager.Select(new Designator_PresetPlan(chosen));
    }

    private static bool DrawCard(Rect card, PresetPlanDef plan)
    {
        Widgets.DrawMenuSection(card);
        Widgets.DrawHighlightIfMouseover(card);
        GUI.DrawTexture(new Rect(card.x + (card.width - ImageSize) / 2f, card.y + 8f, ImageSize, ImageSize), plan.Icon, ScaleMode.ScaleToFit);
        TextAnchor anchor = Text.Anchor;
        Text.Anchor = TextAnchor.MiddleCenter;
        Text.Font = GameFont.Tiny;
        Widgets.Label(new Rect(card.x + 4f, card.y + ImageSize + 10f, card.width - 8f, card.height - ImageSize - 14f), plan.LabelCap);
        Text.Font = GameFont.Small;
        Text.Anchor = anchor;
        TooltipHandler.TipRegion(card, plan.description);
        return Widgets.ButtonInvisible(card);
    }
}
