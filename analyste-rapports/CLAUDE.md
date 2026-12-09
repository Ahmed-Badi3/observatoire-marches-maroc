# Module « Analyste IA des rapports financiers »

Module de l'observatoire des marchés marocains. Ces consignes s'appliquent à ce dossier et
**priment sur le `CLAUDE.md` de la racine** pour tout ce qui touche à ce module.

@SPECS.md

## Objectif
Poser des questions en français sur les rapports financiers de quelques sociétés cotées à la
Bourse de Casablanca. L'IA répond avec les chiffres et cite la source (document et page).

Question cible : « Compare la marge nette de la société A et de la société B sur 3 ans et cite
les passages d'où viennent les chiffres. »

## Façon de travailler
- Module d'apprentissage : Claude **écrit et exécute le code**, l'auteur ne souhaite pas le taper.
  Expliquer chaque étape avant, puis ce que fait le code et ce que montre le résultat.
- Une petite étape à la fois. Attendre qu'elle soit terminée et testée.
- Chaque concept d'abord en mots simples avec un exemple, puis la définition formelle.
- Répondre en français. Code, noms de variables et commentaires en anglais.
- Face à une erreur, expliquer la cause avant le correctif. Dire franchement quand une approche
  est mauvaise.
- Le profil et le niveau de l'auteur sont dans `CLAUDE.local.md` (non publié).

## Emplacement
Tout le module vit dans `analyste-rapports/`, avec son propre environnement Python et son propre
`requirements.txt`. Ne pas modifier le pipeline, la base ni le site existants sans demande explicite.

```
analyste-rapports/
├── CLAUDE.md, SPECS.md
├── README.md
├── .env              (clés d'API, ignoré par Git)
├── requirements.txt
├── data/
│   ├── raw/          (PDF téléchargés, ignorés par Git)
│   └── processed/    (textes extraits, tableaux)
├── notebooks/        (étape 1 et explorations)
├── src/              (extract.py, rag.py, agent.py, tools.py)
├── eval/             (questions.csv, results.md)
└── app.py
```

## Les 6 étapes
On passe à la suivante quand le livrable est prêt.

1. **Préparer les données (Python).** PDF de 3 sociétés de secteurs différents (4 ou 5 ensuite),
   extraction du texte (pdfplumber ou PyMuPDF), tableau pandas (chiffre d'affaires, résultat net,
   dette, capitaux propres), ratios (marge nette, ROE, endettement), 2 ou 3 graphiques.
   Livrable : notebook propre et fichier de données.
2. **Extraire avec une API de LLM.** Réponse JSON (chiffre d'affaires, résultat net, dividende,
   3 risques), comparée à l'extraction manuelle. À apprendre : écrire un bon prompt, obtenir un
   format fiable, gérer le coût. Livrable : script et tableau de comparaison.
3. **RAG.** Découpage, index (Chroma ou FAISS), réponse avec source.
   Livrable : chaque réponse affiche document et page.
4. **Agents.** Trois outils : recherche dans les rapports, calcul de ratios, comparaison.
   Livrable : questions montrant les outils utilisés.
5. **Évaluation.** Environ 20 questions vérifiées à la main ; mesurer réponse, chiffre et source ;
   comparer 2 versions. Livrable : jeu de référence et tableau de résultats.
6. **Déploiement.** Streamlit ou Gradio, en ligne, README (description, captures, limites,
   résultats). Livrable : appli en ligne et dépôt propre.

## Outils prévus
Python 3.11 ou plus, Jupyter, pandas, matplotlib, pdfplumber ou PyMuPDF, API de LLM par sa
bibliothèque officielle, ChromaDB ou FAISS, Streamlit.

## Règles
- Données publiques uniquement (sites des sociétés, Bourse de Casablanca, AMMC).
- Aucun chiffre sans sa référence (document et page).
- Outil d'analyse, **pas un conseil d'investissement** : le dire dans l'interface et le README.
- Jamais de clé d'API dans le code ni sur GitHub : fichier `.env` ignoré par Git.
- Le dépôt est public : aucune information personnelle dans les fichiers suivis par Git.
