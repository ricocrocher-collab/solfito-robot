"""Stockage des vidéos HORS du dépôt git : Release GitHub « videos » de solfito-robot (le dépôt reste léger à cloner).
  python outils/videos/stockage.py envoyer   -> copie dans la Release les vidéos de videos/ qui n'y sont pas (ou qui ont changé)
  python outils/videos/stockage.py verifier  -> compare le planning, le dossier videos/ et la Release (lecture seule)
Ce script n'efface jamais une vidéo du dépôt. Écriture : GITHUB_TOKEN (dans un workflow : ${{ github.token }}). Lecture : sans clé.
Voir outils/videos/LISEZ-MOI.md."""
import hashlib, json, os, subprocess, sys, time
import requests

DEPOT, TAG = "ricocrocher-collab/solfito-robot", "videos"
API = f"https://api.github.com/repos/{DEPOT}"
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

def url(fichier):
    """Adresse publique de videos/xxx.mp4 dans la Release."""
    return f"https://github.com/{DEPOT}/releases/download/{TAG}/{os.path.basename(fichier)}"

def url_directe(fichier):
    """Adresse finale, sans redirection (valable peu de temps) : pour Instagram, qui télécharge la vidéo lui-même."""
    with requests.get(url(fichier), stream=True, timeout=30) as r:
        r.raise_for_status(); return r.url

def telecharger(fichier, dest=None):
    dest = dest or fichier; tmp = dest + ".part"
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    with requests.get(url(fichier), stream=True, timeout=60) as r:
        r.raise_for_status(); n = 0
        with open(tmp, "wb") as f:
            for bloc in r.iter_content(1 << 20): f.write(bloc); n += len(bloc)
        attendu = int(r.headers.get("Content-Length") or n)
    if n != attendu: os.remove(tmp); raise IOError(f"{fichier} : téléchargement incomplet ({n}/{attendu})")
    os.replace(tmp, dest)

def entetes():
    t = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    return {"Accept": "application/vnd.github+json", **({"Authorization": "Bearer " + t} if t else {})}

def release(creer=False):
    r = requests.get(f"{API}/releases/tags/{TAG}", headers=entetes(), timeout=30)
    if r.status_code == 404 and creer:
        r = requests.post(f"{API}/releases", headers=entetes(), timeout=30, json={
            "tag_name": TAG, "target_commitish": "main", "name": "Vidéos des réseaux",
            "body": "Stockage des vidéos publiées par les robots (outils/videos/stockage.py). Ne pas supprimer.", "make_latest": "false"})
    r.raise_for_status(); return r.json()

def presents(rel):
    d, page = {}, 1
    while True:
        r = requests.get(f"{API}/releases/{rel['id']}/assets", params={"per_page": 100, "page": page}, headers=entetes(), timeout=30)
        r.raise_for_status(); L = r.json()
        d.update({a["name"]: a for a in L})
        if len(L) < 100: return d
        page += 1

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return "sha256:" + h.hexdigest()

def identique(p, a):
    if not a or a["state"] != "uploaded" or a["size"] != os.path.getsize(p): return False
    return not a.get("digest") or a["digest"] == sha(p)

def locales():
    d = os.path.join(R, "videos")
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".mp4")] if os.path.isdir(d) else []

def envoyer():
    fichiers = locales()
    if not fichiers: print("Aucune vidéo locale à envoyer."); return
    rates = []
    try: rel = release(creer=True); deja = presents(rel)
    except Exception as e: print("Release injoignable :", e); rel, rates = None, fichiers
    for p in fichiers if rel else []:
        n = os.path.basename(p)
        if identique(p, deja.get(n)): continue
        for essai in range(4):
            try:
                a = presents(rel).get(n) if essai else deja.get(n)
                if identique(p, a): break
                if a: requests.delete(f"{API}/releases/assets/{a['id']}", headers=entetes(), timeout=30).raise_for_status()   # ancienne version ou envoi coupé
                with open(p, "rb") as f:
                    r = requests.post(f"https://uploads.github.com/repos/{DEPOT}/releases/{rel['id']}/assets", params={"name": n},
                                      headers={**entetes(), "Content-Type": "video/mp4"}, data=f, timeout=600)
                if r.status_code != 201: raise RuntimeError(f"{r.status_code} {r.text[:200]}")
                if not identique(p, r.json()): raise RuntimeError("copie différente de l'original")
                print("envoyée :", n, flush=True); break
            except Exception as e: print(f"   {n}, essai {essai + 1} raté : {e}", flush=True); time.sleep(5 * (essai + 1))
        else: rates.append(p)
    if rates:   # filet de sécurité : la vidéo reste dans git (même si videos/*.mp4 est un jour ignoré), rien n'est perdu
        subprocess.run(["git", "add", "-f", *rates], cwd=R, check=True)
        print(f"⚠️ {len(rates)} vidéo(s) non envoyée(s), gardée(s) dans le dépôt :", ", ".join(map(os.path.basename, rates)))
    else: print("✅ Toutes les vidéos locales sont dans la Release.")

def verifier():
    plan = json.load(open(os.path.join(R, "outils", "reseaux", "planning.json"), encoding="utf-8"))
    a = presents(release())
    voulues = {os.path.basename(x["fichier"]) for x in plan if x["fichier"].startswith("videos/")}
    manque = sorted(n for n in voulues if n not in a or a[n]["state"] != "uploaded")
    diff = [os.path.basename(p) for p in locales() if not identique(p, a.get(os.path.basename(p)))]
    print(f"Release : {len(a)} vidéos, {sum(x['size'] for x in a.values()) / 1e6:.0f} Mo | planning : {len(voulues)} | dossier videos/ : {len(locales())}")
    print("Au planning mais absentes de la Release :", manque or "aucune"); print("Locales absentes ou différentes :", diff or "aucune")
    if manque or diff: sys.exit(1)

if __name__ == "__main__":
    {"envoyer": envoyer, "verifier": verifier}[sys.argv[1] if len(sys.argv) > 1 else "verifier"]()
