# Specs et suivi du projet

Ce document complète `CLAUDE.md` (objectif, règles, 6 étapes). Il note les choix concrets et l'avancement.
C'est le **seul** endroit où l'on coche l'avancement.

## Avancement

Étape en cours : **6. Déploiement** (étapes 1 à 5 terminées)

- [x] 1.0 Exercice Python : liste de dictionnaires, fonction `roe`, boucle (`exercise_roe.py`)
- [x] 1.1 Environnement Python et structure de dossiers
- [x] 1.2 Choisir 3 sociétés et télécharger les rapports
- [x] 1.3 Extraire le texte d'un PDF
- [x] 1.4 Premier tableau pandas des chiffres clés
- [x] 1.5 Ratios et 2 ou 3 graphiques
- [x] 1.6 Notebook propre et fichier de données (livrable)

Étape 2 :

- [x] 2.1 Chiffre d'affaires et résultat net par le modèle (`src/extract.py`)
- [x] 2.2 Dividende par action (`src/extract_dividend.py`, corrigé `data/processed/dividends.csv`)
- [x] 2.3 Trois risques avec phrase de preuve (`src/extract_risks.py`)
- [x] 2.4 Tableau de comparaison (livrable, `eval/results.md`, généré par `src/summary_step2.py`)

Étape 3 :

- [x] 3.1 Découper les pages en morceaux (`src/chunk.py`)
- [x] 3.2 Transformer les morceaux en vecteurs (`src/embed.py`, `src/embed_all.py`)
- [x] 3.3 Index Chroma (`src/build_index.py`)
- [x] 3.4 Mesurer et améliorer la recherche (`src/eval_retrieval.py`)
- [x] 3.5 Faire répondre le modèle avec document et page

Étape 4 :

- [x] 4.1 Outils de calcul de ratios et de comparaison, sans IA (`src/tools.py`)
- [x] 4.2 Outil de recherche dans les rapports (la recherche de l'étape 3, appelable par le modèle)
- [x] 4.3 Le modèle choisit ses outils (`src/agent.py`)
- [x] 4.4 Test sur la question cible, avec les outils utilisés affichés

Étape 5 :

- [x] 5.1 Jeu de référence de 22 questions avec réponses vérifiées (`eval/questions.csv`)
- [x] 5.2 Script qui pose chaque question 3 fois à l'agent et note les résultats
- [x] 5.3 Tableau de résultats et comparaison de 2 versions (`eval/results_step5.md`)

Étape 6 :

- [x] 6.1 Page web en local avec Gradio (`app.py`)
- [ ] 6.2 Mise en ligne sur Hugging Face Spaces (clé en secret, index inclus, limite de questions)
- [ ] 6.3 README : description, captures, résultats de l'examen, limites

## Choix validés (08/12/2026)

### Périmètre
- 3 sociétés : Attijariwafa bank (banque), Maroc Telecom (télécom), Label'Vie (distribution).
- LLM et hébergement : Hugging Face (abonnement PRO, 2 $ de crédits d'inférence par mois).
- Exercices 2023, 2024 et 2025.
- Comptes **consolidés** (pas les comptes sociaux).

### Format des données
Une ligne par chiffre, avec sa source.

| Colonne | Exemple (fictif) |
|---|---|
| `company` | `CompanyA` |
| `year` | `2025` |
| `metric` | `net_income` |
| `value` | `1234.0` |
| `unit` | `MMAD` |
| `source_file` | `companyA_2025.pdf` |
| `page` | `42` |

`page` = numéro de page du fichier PDF (celui du lecteur PDF), pas le numéro imprimé sur la page.

### Points financiers
- **Banque** : pas de chiffre d'affaires, on utilise le produit net bancaire (PNB). Sa marge nette ne se compare pas directement à celle d'un télécom ou d'un distributeur.
- **Endettement** : pour une banque, les dépôts de la clientèle ne sont pas de la dette financière comme ailleurs. Prévoir un traitement à part.
- **Résultat net** : part du groupe, partout.
- **Dette** (brute, trésorerie non déduite) : Maroc Telecom = emprunts et autres passifs financiers (long et court terme) ; Label'Vie = dettes de financement + crédits de trésorerie ; non calculée pour la banque.
- **Label'Vie** : chiffres pris dans le bilan et le compte de résultat consolidés (présentation marocaine), pas dans les tableaux de commentaire.
- **ROE** : résultat net part du groupe / capitaux propres part du groupe moyens (ouverture et clôture). Le ROE 2023 demande le bilan 2022.
- **Retraitements** : si un rapport corrige un chiffre de l'année précédente, noter quelle version on garde.
