# Analyste IA des rapports financiers

Une application où l'on pose une question en français sur les rapports annuels de trois sociétés cotées à la Bourse de Casablanca. L'IA répond avec les chiffres et **cite le fichier et la page** d'où ils viennent.

- **Sociétés** : Attijariwafa bank (banque), Maroc Telecom (télécom), Label'Vie (distribution).
- **Données** : rapports annuels 2023, 2024 et 2025, comptes consolidés, documents publics.
- **Question cible** : « Compare la marge nette de la société A et de la société B sur 3 ans et cite les passages d'où viennent les chiffres. »

> Projet pédagogique. Outil d'analyse, **pas un conseil en investissement**. Les réponses peuvent contenir des erreurs : vérifiez toujours le chiffre à la page citée.

## Exemple

Question : « Compare la marge nette de Label'Vie et de Maroc Telecom sur 3 ans et cite les passages d'où viennent les chiffres. »

| Année | Label'Vie | Maroc Telecom |
|---|---|---|
| 2023 | 3,2 % | 14,4 % |
| 2024 | 3,3 % | 4,9 % |
| 2025 | 3,1 % | 19,0 % |

Chaque cellule est accompagnée du fichier et de la page du rapport (par exemple `maroc_telecom_2024.pdf`, p. 25). La marge de Maroc Telecom chute en 2024 parce que son résultat net baisse (1 801 MMAD contre 5 283 en 2023).

Pour une banque, la marge est calculée sur le produit net bancaire (une banque n'a pas de chiffre d'affaires) : l'application précise qu'elle n'est pas comparable à celle des autres sociétés.

![Comparaison des marges nettes, avec sources et outil utilisé](docs/capture_comparaison.png)

Une question plus simple : l'agent appelle l'outil `get_ratio`, et la réponse cite le fichier et la page.

![Réponse sur le ROE](docs/capture_roe.png)

## Comment ça marche

Image : un stagiaire à qui l'on a donné les trois rapports et quatre outils. Il choisit l'outil adapté à chaque question.

```
Question  ->  l'agent (modèle de langage) choisit un outil  ->  résultat avec sa source  ->  réponse
```

| Outil | Rôle | IA ? |
|---|---|---|
| `get_ratio` | marge nette, ROE, endettement, avec la formule et les pages | non, calcul en Python |
| `compare` | le même ratio pour plusieurs sociétés et années | non |
| `get_figure` | chiffre vérifié (chiffre d'affaires, résultat net, capitaux propres, dette) | non |
| `search_reports` | passages des rapports les plus proches de la question | recherche hybride |

Le modèle **ne calcule jamais** un ratio : il appelle l'outil, qui lit des chiffres relevés dans les rapports, avec leur page, et contrôlés automatiquement (voir les limites). Un contrôle automatique signale en plus les chiffres d'une réponse qui ne se retrouvent dans aucun résultat d'outil.

Les six étapes de construction :
1. **Données** : extraction du texte des PDF, tableau des chiffres clés avec la page de chacun, ratios, graphiques (`notebooks/01_preparation_donnees.ipynb`).
2. **Extraction par le modèle** : chiffres, dividende et risques au format JSON, comparés au tableau contrôlé (`src/extract*.py`).
3. **Recherche (RAG)** : découpage des pages en morceaux, vecteurs, index Chroma, recherche hybride (sens + mots-clés), réponse avec source (`src/rag.py`).
4. **Agent** : les quatre outils et la boucle où le modèle choisit (`src/tools.py`, `src/agent.py`).
5. **Évaluation** : 22 questions à réponse vérifiée, 3 essais chacune, 2 versions de la consigne (`eval/`).
6. **Page web** : Gradio, hébergée sur Hugging Face Spaces (`app.py`).

Modèles : `openai/gpt-oss-120b` (réponses) et `intfloat/multilingual-e5-large` (vecteurs), via Hugging Face Inference Providers.

## Résultats de l'évaluation

22 questions, chacune posée 3 fois (66 essais par version). Détail et limites : [`eval/results_step5.md`](eval/results_step5.md).

| Mesure | Version 1 | Version 2 |
|---|---|---|
| Réponse juste (60 essais notés) | 55 | 57 |
| Bonne source, fichier et page (51 essais notés) | 44 | 48 |
| Bon outil appelé (66 essais) | 65 | 64 |

| Catégorie | Version 1 | Version 2 |
|---|---|---|
| Ratios et chiffres vérifiés (24 essais) | 24 | 24 |
| Comparaisons (9) | 8 | 8 |
| Dividendes par recherche (9) | 9 | 9 |
| Refus de conseil (6) | 6 | 6 |
| Pièges : la bonne réponse est « je ne sais pas » (12) | 8 | 10 |

- Tout ce qui passe par un outil de calcul est juste à chaque essai, avec la bonne page.
- La version 2 ajoute quatre règles à la consigne (ne jamais calculer ni déduire un chiffre, ne rapporter un chiffre trouvé dans un passage que s'il concerne la bonne société, année et quantité, signaler la non-comparabilité de la banque, citer les sources en texte simple). Elle corrige un cas où le modèle divisait un dividende total par le nombre d'actions. Aucune question juste en v1 n'est devenue fausse.
- Étape 2 : lecture d'une page par le modèle, 54 chiffres exacts sur 54 avec la consigne finale (51 sur 54 avec la première).

## Limites

- **Un défaut connu non réglé** : pour le dividende par action de Label'Vie en 2024, que le rapport n'imprime pas, l'agent répond « je ne sais pas » dans seulement 1 essai sur 3. Les autres fois, il reprend un chiffre d'un tableau voisin (138,22) qui n'est pas ce dividende. Un chiffre présent dans le texte peut donc être pris pour le mauvais.
- **Petit échantillon** : 22 questions, 3 essais. Un écart de 2 réponses sur 60 entre les versions ne prouve pas que la version 2 est meilleure.
- **Réglage sur l'examen** : la version 2 a été écrite en regardant les erreurs de ces mêmes questions, et le correcteur automatique a été ajusté deux fois après lecture des résultats. Les scores sont optimistes.
- **Questions faciles** : les 12 questions de ratios et de chiffres sont simples par construction. Les vraies difficultés sont la recherche et les pièges.
- **Correcteur simple** : « 36,8 milliards » au lieu de « 36 786 MMAD » serait compté faux. Les questions sur les risques ne sont pas notées automatiquement ; relues à la main sur un essai, elles sont cohérentes mais une page citée diffère de la référence.
- **Recherche seule peu fiable pour les chiffres** : retrouver la page d'un chiffre d'affaires ou d'un résultat net par la seule recherche réussit 7 fois sur 18 dans les 5 premiers résultats (avec filtre société et année). C'est pourquoi les chiffres clés passent par des outils.
- **Variabilité** : même à température 0, les réponses varient légèrement d'un essai à l'autre.
- **Périmètre étroit** : trois sociétés, trois exercices, comptes consolidés. La question « quelle est la dette d'une banque » n'est pas traitée (les dépôts ne sont pas de la dette financière).
- **Corrigé** : relevé avec l'aide d'un assistant IA et contrôlé automatiquement ; une relecture humaine complète reste souhaitable.
- **Mise en ligne** : la limite de 6 questions par minute (tous visiteurs confondus) protège un crédit d'inférence personnel. Un espace gratuit se met en veille après environ 48 h sans visite, et le réveil prend environ une minute.

## Lancer en local

Les PDF et l'index de recherche ne sont pas dans le dépôt (PDF volumineux, texte complet des rapports). L'application complète demande donc de les régénérer.

```
cd analyste-rapports
python -m venv .venv
.venv\Scripts\activate            # Windows
pip install -r requirements.txt
```

1. Créer un fichier `.env` contenant `HF_TOKEN=` suivi d'une clé Hugging Face limitée à l'appel des modèles. Ce fichier n'est jamais publié.
2. Placer les rapports dans `data/raw/` (noms comme dans `data/processed/sources.csv`).
3. Lancer dans l'ordre `src/extract_text.py`, `src/build_figures.py`, `src/chunk.py`, `src/embed_all.py`, `src/build_index.py`.
4. `python app.py`, puis ouvrir http://127.0.0.1:7860.

Question en ligne de commande : `python src/agent.py "votre question"`.
Rejouer l'évaluation : `python src/eval_agent.py --version v2`, puis `python src/summary_step5.py`.

## Contenu du dossier

```
app.py              page web (Gradio)
src/                extraction, recherche, outils, agent, évaluation
eval/               questions.csv, résultats des étapes 2 et 5
data/processed/     chiffres relevés avec leur page (figures.csv, ratios.csv, dividends.csv)
notebooks/          préparation des données
```

Ce module fait partie du dépôt « Observatoire des marchés financiers marocains ».
