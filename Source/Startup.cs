using System.Collections.Generic;
using System.Linq;
using Verse;

namespace PresetBaseBuilder;

/// <summary>Ajoute un bouton par plan dans l'onglet « Plans » du menu Architecte.</summary>
[StaticConstructorOnStartup]
public static class Startup
{
    static Startup()
    {
        DesignationCategoryDef category = DefDatabase<DesignationCategoryDef>.GetNamed("PBB_Plans");
        List<Designator> list = category.AllResolvedDesignators;
        foreach (PresetPlanDef plan in DefDatabase<PresetPlanDef>.AllDefsListForReading.OrderBy(p => p.order))
            if (plan.rows.Count > 0) list.Add(new Designator_PresetPlan(plan));
    }
}
