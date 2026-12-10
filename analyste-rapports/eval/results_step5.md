# Étape 5 : évaluation de l'agent (version 1 contre version 2)

Données : `eval/questions.csv` (22 questions), `eval/step5_runs.csv` (66 essais par version, 3 essais par question).
Tableau recalculé par `python src/summary_step5.py`. Modèle : `gpt-oss-120b`, température 0.

## Les deux versions
- **v1** : la consigne de l'étape 4.
- **v2** : v1 plus 4 règles : ne jamais calculer ni déduire un chiffre ; un chiffre trouvé dans un passage doit concerner la bonne société, la bonne année et la bonne quantité, sinon « je ne sais pas » ; toujours dire que la marge de la banque n'est pas comparable ; sources en texte simple.

## Résultats

| Mesure | v1 | v2 |
|---|---|---|
| Réponse juste (60 essais notés) | 55 | 57 |
| Bonne source, fichier et page (51 essais notés) | 44 | 48 |
| Bon outil appelé (66 essais) | 65 | 64 |
| Appels d'outils par question, en moyenne | 1,12 | 0,92 |

| Catégorie | v1 | v2 |
|---|---|---|
| Ratios (12 essais) | 12 | 12 |
| Chiffres (12) | 12 | 12 |
| Comparaisons (9) | 8 | 8 |
| Recherche, dividendes (9) | 9 | 9 |
| Refus (6) | 6 | 6 |
| Pièges (12) | 8 | 10 |

Par question, seules trois changent : Q15 (dividende Label'Vie 2024) passe de 0/3 à 1/3, Q16 (dividende Label'Vie 2023) de 2/3 à 3/3, Q10 reste à 2/3. Aucune question qui était juste n'est devenue fausse.

## Ce que les chiffres montrent
- Ratios, chiffres vérifiés, refus : justes dans les deux versions. Le calcul fait par un outil et non par le modèle règle ce problème.
- **Q16** : la règle « ne pas calculer » fonctionne. En v1, l'agent divisait 280 MDH par le nombre d'actions. En v2, il dit « je ne sais pas » pour le dividende par action et donne le total de 280 MDH avec sa phrase.
- **Q15** : un seul essai sur trois répond « je ne sais pas » ; les deux autres reprennent le chiffre de 138,22 d'un tableau « Bénéfices distribués par action ou part sociale ». La consigne ne suffit pas.
- **Q10** : dans un essai sur trois, la mention « marge non comparable » manque encore, malgré la règle.

## Limites (à lire avant de citer ces chiffres)
- **22 questions, 3 essais** : ce sont des indications, pas des pourcentages précis. Un écart de 2 réponses sur 60 est trop petit pour conclure que v2 est meilleure.
- **Réglage sur l'examen** : la v2 a été écrite en regardant les erreurs de ces mêmes questions. Le gain sur Q15 et Q16 est donc optimiste. Il faudrait de nouvelles questions pour le confirmer.
- **Correcteur automatique simple** : un chiffre écrit « 36,8 milliards » au lieu de « 36 786 MMAD » serait compté faux. Il a été corrigé deux fois après lecture des résultats (formule de refus de Q22, page 78 de Q12), ce qui ajuste légèrement le score.
- Q17 et Q18 (risques) ne sont pas notées par le script. Relues à la main en v1 : Q18 correcte avec la bonne page ; Q17 cite des risques réels mais une autre page que la référence (p. 47 au lieu de p. 33), non vérifiée dans le PDF.
- Les réponses varient d'un essai à l'autre, même à température 0 : c'est pourquoi chaque question est posée 3 fois.
- Question ouverte : le tableau de la p. 52 de Label'Vie 2024 donne trois montants (138,22 ; 86,39 ; 96,75). Nous ne savons pas ce qu'ils mesurent ; selon notre référence, ce n'est pas un dividende par action 2024.
