using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace ReadyMadeRooms;

/// <summary>Bouton « Chambres », « Cuisines »... de l'onglet : ouvre la liste des plans de cette pièce.</summary>
public abstract class Designator_PlanRoom : Designator
{
    private readonly PlanRoom room;

    protected Designator_PlanRoom(PlanRoom room)
    {
        this.room = room;
        defaultLabel = ("RMR_Room" + room).Translate();
        defaultDesc = "RMR_RoomDesc".Translate();
        PresetPlanDef first = DefDatabase<PresetPlanDef>.AllDefsListForReading.Where(p => p.room == room).OrderBy(p => p.order).FirstOrDefault();
        icon = first?.Icon ?? BaseContent.BadTex;
    }

    public override void ProcessInput(Event ev)
    {
        if (!CheckCanInteract()) return;
        CurActivateSound?.PlayOneShotOnCamera();
        Find.DesignatorManager.Deselect();
        Find.WindowStack.TryRemove(typeof(Window_PlanLibrary), false);
        Find.WindowStack.Add(new Window_PlanLibrary(room));
    }

    // Ce bouton n'agit jamais lui-même sur la carte.
    public override AcceptanceReport CanDesignateCell(IntVec3 loc) => false;
}

public class Designator_BasePlans : Designator_PlanRoom { public Designator_BasePlans() : base(PlanRoom.Base) { } }
public class Designator_BedroomPlans : Designator_PlanRoom { public Designator_BedroomPlans() : base(PlanRoom.Bedroom) { } }
public class Designator_BarracksPlans : Designator_PlanRoom { public Designator_BarracksPlans() : base(PlanRoom.Barracks) { } }
public class Designator_DiningPlans : Designator_PlanRoom { public Designator_DiningPlans() : base(PlanRoom.Dining) { } }
public class Designator_KitchenPlans : Designator_PlanRoom { public Designator_KitchenPlans() : base(PlanRoom.Kitchen) { } }
public class Designator_HospitalPlans : Designator_PlanRoom { public Designator_HospitalPlans() : base(PlanRoom.Hospital) { } }
public class Designator_WorkshopPlans : Designator_PlanRoom { public Designator_WorkshopPlans() : base(PlanRoom.Workshop) { } }
public class Designator_LaboratoryPlans : Designator_PlanRoom { public Designator_LaboratoryPlans() : base(PlanRoom.Laboratory) { } }
public class Designator_StoragePlans : Designator_PlanRoom { public Designator_StoragePlans() : base(PlanRoom.Storage) { } }
public class Designator_PrisonPlans : Designator_PlanRoom { public Designator_PrisonPlans() : base(PlanRoom.Prison) { } }
public class Designator_GreenhousePlans : Designator_PlanRoom { public Designator_GreenhousePlans() : base(PlanRoom.Greenhouse) { } }
public class Designator_PowerPlans : Designator_PlanRoom { public Designator_PowerPlans() : base(PlanRoom.Power) { } }
public class Designator_BarnPlans : Designator_PlanRoom { public Designator_BarnPlans() : base(PlanRoom.Barn) { } }
public class Designator_EmptyPlans : Designator_PlanRoom { public Designator_EmptyPlans() : base(PlanRoom.Empty) { } }
