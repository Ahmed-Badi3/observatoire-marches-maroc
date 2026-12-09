# Étape 2 : le modèle sait-il lire un rapport financier ?

Modèle : `openai/gpt-oss-120b`, via Hugging Face (prestataire fixé). Température 0.
Chaque test est répété 3 fois sur les mêmes pages. Les chiffres du modèle sont comparés au tableau relevé et contrôlé à la main (`data/processed/figures.csv`, `dividends.csv`).

## Résultats

| Champ | Consigne | Réponses | Exactes | Propres | Erreurs serveur |
|---|---|---|---|---|---|
| Chiffre d'affaires et résultat net | essai initial, prestataire automatique | 18 | 15 | n.m. | 0 |
| Chiffre d'affaires et résultat net | v1 | 54 | 51 | 28 | 0 |
| Chiffre d'affaires et résultat net | v2 | 54 | 54 | 54 | 0 |
| Dividende par action | consigne dédiée | 27 | 27 | n.m. | 0 |

« Exactes » : les chiffres sont les bons. « Propres » : le champ ne contient que le nombre, sans unité ni texte collé. Dividende : sur 6 réponses où le rapport n'imprime pas de dividende par action (Label'Vie 2023 et 2024), le modèle a répondu « je ne sais pas » 6 fois.

### Les erreurs de la consigne v1

| Société | Année | Champ | Attendu | Réponse du modèle |
|---|---|---|---|---|
| maroc_telecom | 2023 | revenue | 36 786 | 17 36 786 (en millions de MAD) |
| maroc_telecom | 2023 | net_income | 5 283 | 283 million de MAD |
| maroc_telecom | 2023 | revenue | 36 786 | 17 36 786 en millions de MAD |

La consigne v2 ajoute deux règles : un numéro de note n'est jamais un montant, et le champ ne contient que le nombre.

### Les risques

| Mesure | Résultat |
|---|---|
| Pages avec de vrais risques : appels ayant rendu 3 risques | 9 sur 9 |
| Phrases de preuve retrouvées mot pour mot | 15 sur 34 |
| Phrases de preuve retrouvées à 85 % des mots au moins | 34 sur 34 |
| Pages pièges valides : appels ayant bien répondu « aucun risque » | 5 sur 6 |

Les phrases non retrouvées mot pour mot viennent des pages à deux colonnes, où l'extraction du texte mélange les lignes. Le seuil de 85 % est indulgent : il compte les mots présents, pas leur ordre. Le choix des risques a été relu par une personne : il est jugé cohérent.

Un des trois pièges était mal conçu (une note de bas de page décrit un vrai litige) : il est exclu du score. Sur le bilan de Label'Vie, le modèle a une fois pris une ligne « Provisions pour risques » pour un risque.

## Ce que ces résultats ne prouvent pas

- La consigne v2 a été écrite après avoir vu les erreurs sur ces mêmes pages : son score est optimiste.
- Le modèle reçoit la page qui contient la réponse. Retrouver cette page seul est l'objet de l'étape 3.
- Neuf rapports, un seul modèle, un seul prestataire, trois répétitions : c'est un échantillon petit.
- Le corrigé a été relevé avec l'aide d'un assistant IA et contrôlé automatiquement ; une relecture humaine reste nécessaire. Dans le rapport 2024 de Label'Vie, un tableau contredit le texte de la même page (page 38 du PDF).

n.m. : non mesuré.
