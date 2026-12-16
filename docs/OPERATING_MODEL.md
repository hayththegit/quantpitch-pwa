# QuantPitch — modèle de pilotage et feuille de route

État de référence : 16 décembre 2026. Ce document organise les pôles et les compétences du projet. Il complète la spécification produit maîtresse sans remplacer ses règles.

## Mission et limites
QuantPitch est une PWA gratuite d’analyse rétrospective du football. Elle expose calendriers, résultats, profils, statistiques observées, couverture et provenance. Chaque chiffre doit être relié à une source, une période et une méthode.

Le produit ne prédit pas les résultats. Il ne propose ni probabilités futures, conseils, sélections, cotes, paris, mises ou règlement de pronostics. Les archives héritées restent inertes et hors de l’application tant qu’une décision approuvée ne change pas leur statut.

Objectif produit : aider les amateurs francophones à comprendre le football à partir de données vérifiables. Indicateur directeur : visiteurs qui reviennent chaque semaine. Activation : ouverture d’une fiche match. Ces mesures ne seront utilisées qu’après mise en place d’une mesure respectueuse de la vie privée.

## Pôles et responsabilités
Les pôles sont des responsabilités, pas des équipes permanentes. Le propriétaire peut les tenir avec l’aide d’un agent spécialisé au besoin. Un seul pôle mène le bloc courant; les autres contribuent à sa revue.

| Pôle | Décision | Travail et livrables | Compétence |
| --- | --- | --- | --- |
| Pilotage produit | Haytham | Priorités, limites, critères, arbitrages et validation des changements qui publient | .agents/skills/quantpitch-product-coordination/SKILL.md |
| Données et provenance | Haytham arbitre | Connecteurs, normalisation des clubs, schéma, fraîcheur, sources, erreurs et snapshots | .agents/skills/quantpitch-data-integrity/SKILL.md |
| Analyse historique | Haytham arbitre | Définitions, agrégats descriptifs, fenêtres, échantillons et limites | .agents/skills/quantpitch-historical-analytics/SKILL.md |
| PWA et expérience | Haytham arbitre | Parcours match/club/compétition, accessibilité, erreurs, cache et partage | .agents/skills/quantpitch-pwa-experience/SKILL.md |
| Qualité et exploitation | Haytham arbitre | Tests, CI, workflows, sauvegardes, déploiement, retour arrière et preuves | .agents/skills/quantpitch-quality-release/SKILL.md |
| Audience et découverte | Haytham arbitre | Méthodologie publique, SEO, mesure minimale, contenus partageables et retours | .agents/skills/quantpitch-audience-growth/SKILL.md |

Codex coordonne la tâche, choisit la compétence pertinente et prépare les changements. Haytham reste propriétaire des arbitrages. Une compétence ne confère aucune permission GitHub, dépense, publication ou approbation.

## Déroulement de chaque bloc
1. Choisir un résultat mesurable et préciser les utilisateurs concernés.
2. Lire l’état du code, des données, des workflows, des issues/PR et des décisions.
3. Définir périmètre, critères visibles, dépendances, risques et fichiers concernés.
4. Implémenter dans une branche isolée; garder main stable et préserver les dépendances des PR.
5. Valider avec tests unitaires, contrôles statiques, schéma, tests navigateur pertinents et CI. Corriger puis relancer après revue du diff.
6. Présenter les preuves : branche, commit, fichiers, résultats, limites, risques et prochaine action.
7. Attendre un accord explicite avant fusion, déploiement, publication, dépense, suppression d’archives ou activation d’une collecte personnelle.

Un bloc reste ouvert si un contrôle requis manque, échoue ou n’a pas pu être vérifié. Une limitation réseau ou de fournisseur est rapportée, jamais masquée par une valeur inventée.

## Feuille de route

### Bloc courant — Phase 0 : fiabiliser les fondations
La PR brouillon #13 porte les clés canoniques de clubs, la collecte Understat AJAX avec repli, les écritures atomiques et le chaînage CI/déploiement.

État observé le 16/12 : la synchronisation planifiée s’est terminée avec succès et a poussé les données. La CI de la PR #13 a réussi sur sa branche le 04/12. Les exécutions récentes visibles sont des synchronisations planifiées; elles ne prouvent pas à elles seules que le workflow de qualité puis Pages a tourné sur les données synchronisées. Comme #13 n’est pas fusionnée, ce chaînage reste à démontrer après décision de fusion.

Critères de sortie :
- revoir le diff de #13 et ses workflows;
- vérifier les résultats Understat par ligue et les cinq doublons signalés;
- obtenir les résultats CI complets sur le commit candidat;
- après autorisation et fusion, vérifier sync → qualité verte sur le dernier commit main → déploiement Pages, puis contrôler l’application publique;
- si Understat est indisponible, l’interface l’indique clairement;
- unifier les clés de clubs dans scripts/match_details.py;
- décider si les placeholders Cloudflare sont inutilisés avant tout retrait.

**Approbation requise :** la fusion de #13 peut déclencher une publication Pages. Ne pas fusionner ni déployer sans accord explicite de Haytham.

### Phase 1 — Rendre méthode et qualité vérifiables
- Ajouter « Méthodologie et sources » : définitions, sources, fenêtres, couverture et limites.
- Mesurer visites, retours et ouvertures de fiches avec une solution gratuite et minimale, après examen des données collectées et de l’information affichée.
- Critère : aucune donnée personnelle superflue; événements et limites documentés; métriques produit définies.

### Phase 2 — Être trouvable
- Pages statiques match/club avec titres, descriptions et Open Graph uniques.
- Sitemap, robots.txt et métadonnées en français.
- Critère : URL canonique stable, contenu fidèle, liens utiles, rendu mobile et métadonnées validées.

### Phase 3 — Être partageable
- Cartes partageables qui décrivent uniquement les observations disponibles, avec provenance et fenêtre.
- Rythme éditorial léger autour des grandes affiches, sans prédiction ni sélection.
- Critère : chaque visuel cite date, source, périmètre et limites; aucune allégation de résultat futur.

### Phase 4 — Faire revenir
- Favoris de clubs et vue « mes matchs de la semaine » dans la PWA.
- Critère : fonctionnement local compréhensible, états vides et récupération documentés; pas de compte requis sauf décision ultérieure.

Les phases 1 à 4 restent séquentielles : une seule phase active à la fois. Aucune date ou estimation n’est promise avant le cadrage du bloc.

## Tableau d’état
| Domaine | État constaté | Prochaine action |
| --- | --- | --- |
| Synchronisation planifiée | Succès le 16/12 | Vérifier données publiées et provenance |
| PR fiabilité #13 | Brouillon ouvert, CI de branche réussie le 04/12 | Revue technique et décision du propriétaire |
| Qualité → Pages après sync | Non démontré sur main | Vérifier après fusion autorisée |
| Understat live | Non vérifié récemment; maintenance précédemment signalée | Contrôler les statuts par ligue et expliciter l’indisponibilité |
| Phase 1 | À faire | Cadrer après clôture de la phase 0 |

## Sources
- Spécification maîtresse : QuantPitch PWA — Master Skill & Codebase pour Sources ChatGPT.md.
- État antérieur : Notion, « Pilotage — stratégie produit et roadmap (reprise Claude, 4 déc. 2026) ».
- État GitHub : github.com/hayththegit/quantpitch-pwa/pull/13.
Toute donnée GitHub est datée et doit être re-vérifiée avant action.
