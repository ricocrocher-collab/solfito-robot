"""Envoie UNE vidéo du planning en BROUILLON dans le TikTok @solfito (lancé par planning.py).
Passe par la fonction Supabase « tiktok » (action "robot") avec le jeton OIDC de GitHub (audience solfito-tiktok) :
aucune clé TikTok ici. Le jeton du compte est rangé dans Supabase quand le propriétaire se connecte sur
https://solfito.com/outils/tiktok/?mode=sandbox (ou ?mode=production une fois l'appli validée).
Entrées : FICHIER (site/videos/reseaux/NN.mp4), TIKTOK_MODE (sandbox | production, défaut sandbox).
Code de sortie : 0 = brouillon envoyé ; 3 = pas encore de compte connecté (on passe sans erreur) ; 1 = échec."""
import json, os, sys, urllib.request, urllib.error

fichier = os.environ["FICHIER"]
mode = os.environ.get("TIKTOK_MODE") or "sandbox"
url_vid = "https://solfito.com/" + fichier[len("site/"):] if fichier.startswith("site/") else fichier
u, t = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL"), os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
if not u or not t:
    print("TikTok : pas de jeton OIDC (permission id-token: write manquante ?)"); sys.exit(1)
oidc = json.load(urllib.request.urlopen(urllib.request.Request(u + "&audience=solfito-tiktok", headers={"Authorization": "Bearer " + t})))["value"]
req = urllib.request.Request("https://lskljjzijrtmakbinecr.supabase.co/functions/v1/tiktok", method="POST",
    data=json.dumps({"action": "robot", "mode": mode, "video_url": url_vid}).encode(),
    headers={"Authorization": "Bearer " + oidc, "Content-Type": "application/json"})
try:
    r = json.load(urllib.request.urlopen(req, timeout=180))
except urllib.error.HTTPError as e:
    r = json.loads(e.read() or b"{}")
print("TikTok (" + mode + ") :", json.dumps(r, ensure_ascii=False)[:400])
if (r.get("data") or {}).get("publish_id"):
    sys.exit(0)
if ((r.get("error") or {}) if isinstance(r.get("error"), dict) else {}).get("code") == "pas_de_jeton":
    sys.exit(3)
sys.exit(1)
