using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace PresetBaseBuilder;

/// <summary>Bouton « Carré », « Rond »... de l'onglet : ouvre la liste des plans de cette forme.</summary>
public abstract class Designator_PlanShape : Designator
{
    private readonly PlanShape shape;

    protected Designator_PlanShape(PlanShape shape)
    {
        this.shape = shape;
        defaultLabel = ("PBB_Shape" + shape).Translate();
        defaultDesc = "PBB_ShapeDesc".Translate();
        icon = ContentFinder<Texture2D>.Get("PresetBaseBuilder/Shape" + shape);
    }

    public override void ProcessInput(Event ev)
    {
        if (!CheckCanInteract()) return;
        CurActivateSound?.PlayOneShotOnCamera();
        Find.DesignatorManager.Deselect();
        Find.WindowStack.TryRemove(typeof(Window_PlanLibrary), false);
        Find.WindowStack.Add(new Window_PlanLibrary(shape));
    }

    // Ce bouton n'agit jamais lui-même sur la carte.
    public override AcceptanceReport CanDesignateCell(IntVec3 loc) => false;
}

public class Designator_SquarePlans : Designator_PlanShape { public Designator_SquarePlans() : base(PlanShape.Square) { } }
public class Designator_RectanglePlans : Designator_PlanShape { public Designator_RectanglePlans() : base(PlanShape.Rectangle) { } }
public class Designator_RoundPlans : Designator_PlanShape { public Designator_RoundPlans() : base(PlanShape.Round) { } }
public class Designator_OtherPlans : Designator_PlanShape { public Designator_OtherPlans() : base(PlanShape.Other) { } }
