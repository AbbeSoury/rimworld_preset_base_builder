# Preset Base Builder (RimWorld 1.7)

Des pièces et des bases prêtes à poser : murs, portes, câbles et mobilier en un clic. Les colons n'ont plus qu'à construire.

54 plans, rangés par forme puis par type de pièce : [carrés](docs/plans-carres.png), [rectangles](docs/plans-rectangles.png), [ronds](docs/plans-ronds.png), [bases et autres formes](docs/plans-autres.png).

![Plans ronds](docs/plans-ronds.png)

## Installer

1. Télécharge le dépôt (bouton **Code > Download ZIP**) et décompresse-le dans le dossier `Mods` de RimWorld.
   Sous Steam : clic droit sur RimWorld > Gérer > Parcourir les fichiers locaux > `Mods`.
2. Active **Preset Base Builder** dans le menu Mods du jeu. Aucun autre mod n'est nécessaire.

## Utiliser

Menu **Architecte > Préfabs**, choisis une forme, un type de pièce et un plan, puis clique sur la carte.

- **Q / E** (touches de rotation du jeu) tournent le plan.
- Le panneau en bas à gauche règle le matériau des murs, celui des portes et meubles, et active ou non le mobilier, l'électricité et les sols (désactivés au départ, car ils coûtent cher).
- Vert : posable. Rouge : bloqué. **Maj + clic** pose tout ce qui peut l'être.
- Ce qui existe déjà (mur voisin, roche) est conservé, donc deux plans peuvent partager un mur.
- Si une recherche manque, une version plus simple est posée (torche au lieu de lampe, cuisinière à bois au lieu d'électrique) ou l'objet est ignoré. Repose le plan au même endroit plus tard pour compléter.

## Ajouter ou modifier un plan

Les plans sont décrits dans `tools/build_plans.py`. Après une modification, lance `python3 tools/build_plans.py` (Pillow requis) : le script vérifie les plans (chevauchements, accès, toit, établis à portée des caisses à outils, lits à côté d'un moniteur), place les câbles sous les murs, puis régénère `Defs/PresetPlans.xml`, les icônes et les images ci-dessus.

## Compiler

`dotnet build Source -c Release` avec le SDK .NET 10. Le jeu n'est pas nécessaire pour compiler.
