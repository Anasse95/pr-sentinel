# Notes de parcours — PR Sentinel

## Routine
- `source .venv/bin/activate` (le venv se crée une seule fois, étape 0)
- `make check` = ruff + ruff format + mypy + pytest
- repartir de main à jour, puis `git switch -c feat/...`

## Étape 0 — Squelette (22/11)
- Appris : base propre avant le code (pyproject, Makefile, .gitignore, CLAUDE.md).
- Bloqué : `make check` rouge sur pytest "no tests ran" (code 5) — normal, aucun test encore.
- À refaire :

## Étape 1 — Modèles (25/11)
- Appris : Pydantic valide à la porte d'entrée. `frozen` = identité immuable, partageable
  entre agents parallèles, hachable pour la déduplication.
- Appris : les tests n'appellent aucun modèle (TestModel + ALLOW_MODEL_REQUESTS=False),
  donc CI gratuite.
- Bloqué : "ruff: No such file or directory" = venv pas activé dans ce terminal.
- À refaire : activer le venv en premier ; nommer les fichiers dans `git add`.

## Étape 2 — Parseur de diff (29/11)
- Appris : anatomie d'un diff. `/dev/null` = fichier créé ou supprimé. `@@ -10,3 +10,5 @@`
  = 3 lignes avant / 5 après à partir de la ligne 10. Marques : espace, `-`, `+`.
- Appris : le parseur suit les compteurs de l'en-tête, pas le texte — sinon une ligne
  de code qui ressemble à un en-tête le trompe.
- Appris : lignes supprimées non gardées (pas commentables). `commentable_lines()` servira
  au vérificateur de l'étape 7.
- Appris : forme et sens séparés — parseur déterministe, testable sans modèle.
- Bloqué : diff collé en brut dans un .py (50 erreurs) ; `:` au lieu de `=` ; espace en
  début de ligne ; `git diff` vide sur des fichiers non suivis (`git add -N` pour voir,
  puis vrai `git add` pour commiter).
- À refaire : générer mes échantillons avec git plutôt qu'à la main ; faire expliquer le
  code fonction par fonction au lieu de lire 159 lignes d'un bloc.
- Bloqué : commit posé sur main au lieu d'une branche.
- À refaire : récupéré avec `git branch docs/notes` pour sauver le commit, puis
  `git reset --hard origin/main` pour remettre main d'aplomb, puis push depuis la branche.

## Étape 3 — Config, logs, erreurs (22/12)
- Appris : `Settings` lit le `.env`, vérifie les réglages et refuse de démarrer s'il
  manque le token. Mieux vaut planter au démarrage qu'en pleine relecture.
- Appris : `SecretStr` = un toString() qui affiche `**********`. C'est un masque contre
  les fuites par accident, pas un chiffrement.
- Appris : logs clé=valeur = comme une ligne de table SQL, facile à filtrer contrairement a une simple phrase.
- Appris : panne prévue (GitHub) = hérite de `SentinelError`. Vrai bug (division par
  zéro) = n'en hérite pas, sinon on le cacherait.
- Appris : Il proposait 13 classes d'erreurs, j'en ai gardé 5.
- Bloqué : lire les tests Python (`pytest.raises`, `with`, `assert`). L'équivalent
  en Java (`assertThrows`, `toString()`) m'a aidé.
- Bloqué : je croyais que `SecretStr` protégeait mes secrets sur GitHub. Non, ça c'est
  le `.env` avec le `.gitignore`.
- Bloqué : session Claude Code expirée, il fallait `/login`.
- À refaire : comprendre mes corrections avant de les envoyer à l'agent.
- À refaire : relire un test seul (il prépare quoi, lance quoi, exige quoi ?).
- À refaire : dans gh pr merge, le numéro va juste après merge (gh pr merge 5 --squash), et ne pas oublier --delete-branch.
## Général
- Intention en français d'abord, commande ensuite, puis lire la réponse du terminal.
- Ne rien valider que je ne saurais pas expliquer, même écrit par l'agent.
- L'agent ne voit que le prompt, CLAUDE.md et le dépôt : lui donner les noms et les
  limites, sinon il devine et en fait trop.
- Commits, branches et PR en anglais ; notes en français.