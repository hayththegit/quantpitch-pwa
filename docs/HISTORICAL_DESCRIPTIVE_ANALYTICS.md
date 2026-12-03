# Statistiques historiques descriptives

## Objectif

L'onglet Historique présente des statistiques descriptives déjà observées à partir des profils de clubs présents dans `public/data/teams_intel.json`. Il ne produit aucune prévision de rencontre, probabilité future, classement pré-match ou recommandation.

## Indicateurs affichés

- **Couverture historique** : nombre de profils de clubs dont `has_history` vaut explicitement `true` et dont le nombre de matchs référencés est supérieur à zéro, rapporté au nombre total de profils dans le filtre courant.
- **Profils sans historique** : tous les profils du filtre qui ne satisfont pas ce critère de couverture.
- **Médiane buts marqués / match** : médiane non pondérée de `gf_pg` pour les profils couverts disposant d'une valeur numérique non négative.
- **Médiane buts encaissés / match** : médiane non pondérée de `ga_pg` pour les profils couverts disposant d'une valeur numérique non négative.
- **Listes descriptives** : cinq valeurs disponibles les plus élevées de buts marqués par match et cinq valeurs disponibles les plus faibles de buts encaissés par match. Le nombre de matchs référencés est affiché pour chaque profil.

Les médianes ne sont pas pondérées par le nombre de matchs. Les profils clubs sont des enregistrements du snapshot, pas nécessairement des entités uniques ; le tableau de bord parle donc de « profils » et ne prétend pas dédupliquer les clubs.

## Traçabilité et limites

Le panneau indique l'horodatage `updated_at`, la version du schéma si elle existe et la présence ou l'absence de métadonnées de qualité/provenance. Il ne fabrique pas de source, de saison ou de période de référence.

Le snapshot disponible pendant le développement du lot C ne contenait que `updated_at`, `clubs` et `leagues`. Il ne déclarait ni `schema_version`, ni `quality_summary`, ni provenance détaillée. L'interface doit donc afficher explicitement ces informations comme non renseignées/absentes. Les statistiques ne doivent pas être étiquetées comme celles de la saison en cours.

## Validation

Le test Playwright vérifie l'accès à l'onglet Historique, les indicateurs de couverture et de médiane, la traçabilité du snapshot, le filtre par compétition, l'absence d'erreurs JavaScript et l'absence de débordement horizontal.

Aucune synchronisation réelle de fournisseur n'est déclenchée par ce tableau de bord. Le collecteur et les workflows existants restent inchangés.


## Périmètre fonctionnel strict

QuantPitch affiche uniquement des observations historiques et leur provenance. Les calculs de résultats futurs, probabilités de rencontre, scores attendus, classements pré-match et indices de confiance prédictifs sont exclus de l'application et des collecteurs actifs. Les valeurs manquantes restent explicitement N/D ; aucun champ de snapshot ancien n'est requalifié artificiellement en schéma v2.
