#!/usr/bin/env python3
"""Nettoyage du serveur Hostinger (solfito.com) : trouve les fichiers EN LIGNE qui ne sont plus dans site/ du dépôt
(anciennes versions jamais effacées par la mise en ligne) et, en mode « effacer », les supprime.

Usage : python3 nettoyer.py <dossier site/ préparé> <lister|effacer> <app-bundle prêt : 1|0>
Secrets (variables d'environnement) : FTP_SERVER, FTP_USERNAME, FTP_PASSWORD, FTP_DIR (facultatif).
"""
import fnmatch, ftplib, os, ssl, sys
from collections import defaultdict

site, mode, bundle_ok = sys.argv[1], sys.argv[2], sys.argv[3] == "1"

# Mêmes exclusions que deploy-site.yml : ces fichiers du dépôt ne doivent PAS être en ligne.
EXCLUS = ["*.git*", "*.DS_Store", "js/ordre.json", "js/00-[!t]*.js", "js/0[1-9]-*.js",
          "js/[1-9][0-9]-*.js", "js/[1-9][0-9][0-9]-*.js"]
# Jamais touchés sur le serveur (fichiers de Hostinger, fichiers d'état de la mise en ligne, dossiers spéciaux).
PROTEGES = [".ftp-deploy-sync-state*", "*/.ftp-deploy-sync-state*", ".htaccess", "*/.htaccess", ".well-known/*", "cgi-bin/*",
            ".user.ini", "php.ini", ".private/*", ".tmb/*", ".quarantine/*", ".logs/*", "logs/*"]
if not bundle_ok:
    PROTEGES.append("app-bundle/*")   # paquet Android pas refabriqué : on n'y touche pas

def correspond(p, motifs):
    return any(fnmatch.fnmatchcase(p, m) for m in motifs)

attendus = set()
for racine, _, fichiers in os.walk(site):
    for f in fichiers:
        p = os.path.relpath(os.path.join(racine, f), site).replace(os.sep, "/")
        if p.startswith("app-bundle/") and not bundle_ok:
            continue
        if not correspond(p, EXCLUS) and not p.startswith(".git/"):
            attendus.add(p)
if len(attendus) < 1000 or "index.html" not in attendus:
    sys.exit(f"ERREUR : seulement {len(attendus)} fichiers dans le dépôt, on arrête (rien n'est effacé).")

ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE  # comme la mise en ligne
ftp = ftplib.FTP_TLS(os.environ["FTP_SERVER"], context=ctx, timeout=120)
ftp.login(os.environ["FTP_USERNAME"], os.environ["FTP_PASSWORD"]); ftp.prot_p()
base = (os.environ.get("FTP_DIR") or "./").rstrip("/") or "."
ftp.cwd(base); base = ftp.pwd().rstrip("/")

serveur = {}  # chemin relatif -> taille
def parcourir(rel):
    chemin = base + ("/" + rel if rel else "")
    for nom, info in ftp.mlsd(chemin, facts=["type", "size"]):
        if nom in (".", ".."): continue
        p = (rel + "/" + nom) if rel else nom
        t = info.get("type", "")
        if t == "dir": parcourir(p)
        elif t == "file": serveur[p] = int(info.get("size", 0))
parcourir("")

a_effacer = sorted(p for p in serveur if p not in attendus and not correspond(p, PROTEGES))
total_serveur = sum(serveur.values()); total = sum(serveur[p] for p in a_effacer)
mo = lambda n: f"{n/1048576:,.1f} Mo".replace(",", " ")
par_dossier = defaultdict(lambda: [0, 0])
for p in a_effacer:
    d = p.split("/")[0] if "/" in p else "(racine)"
    par_dossier[d][0] += 1; par_dossier[d][1] += serveur[p]
manquants = sorted(p for p in attendus if p not in serveur)

lignes = [f"## Nettoyage du serveur ({mode})", "",
          f"- Fichiers en ligne : **{len(serveur)}** ({mo(total_serveur)})",
          f"- Fichiers du dépôt attendus en ligne : {len(attendus)} (dont {len(manquants)} absents du serveur)",
          f"- **Vieux fichiers à effacer : {len(a_effacer)} ({mo(total)})**", "",
          "| Dossier | Fichiers | Taille |", "|---|---|---|"]
for d, (n, s) in sorted(par_dossier.items(), key=lambda x: -x[1][1]):
    lignes.append(f"| {d} | {n} | {mo(s)} |")
lignes += ["", "### Les 150 plus gros", "```"] + [f"{mo(serveur[p]):>12}  {p}" for p in sorted(a_effacer, key=lambda p: -serveur[p])[:150]] + ["```"]
texte = "\n".join(lignes); print(texte)
print("\n--- Liste complète ---"); print("\n".join(a_effacer))
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(texte + "\n")

if mode == "effacer":
    if len(a_effacer) > 0.6 * len(serveur):
        sys.exit("ERREUR : plus de 60 % des fichiers seraient effacés, c'est louche : on arrête (rien n'est effacé).")
    ok = err = 0
    for p in a_effacer:
        try: ftp.delete(base + "/" + p); ok += 1
        except ftplib.all_errors as e: err += 1; print(f"Échec : {p} ({e})")
    print(f"\nEffacés : {ok} ({mo(total)} environ), échecs : {err}")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(f"\n**Effacés : {ok}, échecs : {err}**\n")
ftp.quit()
