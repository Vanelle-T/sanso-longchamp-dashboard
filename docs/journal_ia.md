# Journal d'usage de l'IA

## Étape 0 — Initialisation du projet (2026-12-12)

- **Demandé à l'IA** : lire le cahier des charges (CLAUDE.md), le résumer, initialiser le dépôt git, créer le `.gitignore`, la structure de dossiers (section 5) avec des fichiers vides, et `requirements.txt`.
- **Produit** : arborescence complète, `.gitignore` Python (exclut `.venv/` et `*.docx`), `requirements.txt` avec versions minimales, notebook vide valide, fichiers `.gitkeep` pour versionner `data/` et `docs/captures/` vides.
- **Vérifié** : `git status` confirme que le document Word des consignes n'est pas suivi ; arborescence comparée à la section 5.
- **Corrections** : aucune.

## Étape 1 — Configuration et chargement des données (2026-12-13)

- **Demandé à l'IA** : implémenter `src/config.py` et `src/data_loader.py` (sections 3, 4, 8), télécharger tout l'historique de ENR.DE, S92.DE et ^GDAXI, créer le cache CSV dans `data/`, écrire `tests/test_data_loader.py`.
- **Produit** :
  - `config.py` : tickers, DAX, fenêtres, λ EWMA, seuils et couleurs des régimes, `MIN_HISTORY_DAYS = 300`, TTL 12 h.
  - `data_loader.py` : `download_prices` (yfinance, `period="max"`, `auto_adjust=True`), `clean_prices` (MultiIndex, fuseau horaire, tri, doublons, clôtures manquantes), `load_cache` / `save_cache`, `load_prices` (téléchargement puis cache de secours, erreur `DataLoadError` au message clair si ticker invalide ou historique < 300 jours), `refresh_cache` (lancé à la main : `.venv\Scripts\python -m src.data_loader`).
  - Cache : `data/ENR.DE.csv`, `data/S92.DE.csv`, `data/_GDAXI.csv` (le « ^ » est remplacé par « _ » dans le nom de fichier).
  - 9 tests sans réseau (yfinance simulé par `monkeypatch`).
- **Vérifié** :
  - `pytest` : 9 tests passent, dont la bascule sur le cache quand le téléchargement est vide (exigence de la section 10).
  - Données réelles : ENR.DE du 2020-09-29 au 2026-12-11 (1 582 lignes), S92.DE du 2008-08-20 au 2026-12-11 (4 653 lignes), ^GDAXI du 1987-12-30 au 2026-12-11 (9 852 lignes). Aucune valeur manquante, aucun jour avec plus haut < plus bas.
  - Le début d'ENR.DE est cohérent avec l'introduction en Bourse de fin septembre 2020 (les données Yahoo commencent le 29/09).
- **Points relevés** :
  - S92.DE contenait 10 jours « figés » (ouverture = plus haut = plus bas = clôture, volume 0), par exemple le 25/12/2015 : jours fériés où Yahoo recopie le cours de la veille. Ils créent des rendements nuls qui font légèrement baisser la volatilité. **Corrigé** sur décision de l'utilisatrice (voir ci-dessous).
  - ^GDAXI : 1 490 jours avec plus haut = plus bas avant 1997, et un volume nul sur une grande partie de l'historique ancien. Seule la clôture est connue pour ces jours, mais elle varie : ce sont de vraies séances. On les conserve ; c'est sans effet, car on ne calcule sur le DAX que des volatilités close-to-close.
- **Correction : suppression des jours figés** :
  - Première idée : supprimer toutes les lignes où ouverture = plus haut = plus bas = clôture avec un volume nul. **Vérification avant d'appliquer** : cette règle aurait aussi supprimé 1 490 vraies séances du DAX, celles d'avant 1997.
  - Règle retenue dans `clean_prices` : on exige en plus que la clôture soit identique à celle de la veille. Résultat vérifié : 10 lignes supprimées pour S92.DE (4 653 → 4 643), 0 pour ENR.DE, 0 pour ^GDAXI (9 852 inchangé).
  - 2 tests ajoutés : un jour figé est supprimé ; un jour plat dont le cours varie (cas du DAX ancien) est conservé. `pytest` : 11 tests passent. Cache régénéré.
- **Choix de conception** : `load_prices` ne réécrit pas le cache à chaque chargement, pour que les CSV versionnés ne changent pas à chaque lancement de l'application. La mise à jour du cache se fait volontairement avec `refresh_cache`. Les tests se lancent avec `.venv\Scripts\python -m pytest`, qui rend le paquet `src` importable sans fichier de configuration supplémentaire.

## Limites de l'IA constatées

_(à compléter au fil des étapes)_
