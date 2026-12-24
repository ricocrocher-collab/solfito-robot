# Sortir les vidéos du dépôt (Release « videos »)

But : `videos/` pèse environ 1,2 Go et ralentit chaque clonage. Les vidéos vont dans une Release GitHub, non téléchargée au clonage.

## Étape 1 : double stockage (rien n'est effacé)
1. Mettre ce code sur `main`.
2. Lancer le workflow `videos-release.yml` : il copie tout, compare chaque fichier (taille et empreinte) et teste un téléchargement public.
3. Ensuite `usine`, `tutos` et `anecdotes` copient aussi leurs nouvelles vidéos dans la Release, en plus du dépôt.
   Tant qu'une vidéo est dans le dépôt, la publication continue de la prendre là, comme avant.

## Étape 2 : alléger le dépôt (SEULEMENT avec l'accord du propriétaire)
1. Relancer `videos-release.yml` : il doit finir en vert.
2. Essai avec UNE vidéo à venir : `git rm --cached` sur elle seule, puis vérifier sa publication, surtout sur Instagram
   (qui télécharge lui-même la vidéo depuis la Release : pas encore essayé en vrai).
3. Si c'est bon : ajouter `videos/*.mp4` au `.gitignore`, puis `git rm --cached videos/*.mp4` (garder `videos/.gitkeep`).
   Si un envoi vers la Release rate, `stockage.py` garde la vidéo dans git (`git add -f`).
4. Une vidéo ajoutée à la main devra être envoyée avec `stockage.py envoyer`, ou ajoutée avec `git add -f`.

L'historique git complet garde les vidéos. Un clonage limité aux 50 dernières versions s'allège quand 50 versions ont passé.
Un clonage `--depth 1` est léger tout de suite.
