"""Enlève la VIDÉO promotionnelle (lien YouTube) de TOUTES les fiches Google Play (demande du propriétaire, 9 déc. :
la vidéo est en français et Google la montre aussi dans les autres langues). Ne touche ni aux textes, ni aux captures, ni aux versions.
Secret : GOOGLE_PLAY_JSON (compte de service solfito-fiches)."""
import json, os, sys, requests
from google.oauth2 import service_account
from google.auth.transport.requests import Request
PKG = "com.solfito.app"
cr = service_account.Credentials.from_service_account_info(json.loads(os.environ["GOOGLE_PLAY_JSON"]), scopes=["https://www.googleapis.com/auth/androidpublisher"]); cr.refresh(Request())
H = {"Authorization": "Bearer " + cr.token}
A = f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{PKG}/edits"
def ok(r, quoi):
    if r.status_code >= 300: sys.exit(f"{quoi} : {r.status_code} {r.text[:400]}")
    return r.json() if r.text else {}
e = ok(requests.post(A, headers=H, json={}, timeout=60), "ouverture")["id"]
fiches = ok(requests.get(f"{A}/{e}/listings", headers=H, timeout=60), "lecture").get("listings", [])
n = 0
for f in fiches:
    print(f"{f['language']} : vidéo = {f.get('video') or '(aucune)'}")
    if f.get("video"):
        ok(requests.patch(f"{A}/{e}/listings/{f['language']}", headers=H, json={"video": ""}, timeout=60), f["language"]); n += 1
if not n:
    requests.delete(f"{A}/{e}", headers=H, timeout=60); print("Aucune vidéo trouvée : rien changé."); sys.exit(0)
r = requests.post(f"{A}/{e}:commit", headers=H, timeout=60)
if r.status_code >= 300 and "changesNotSentForReview" in r.text:
    r = requests.post(f"{A}/{e}:commit?changesNotSentForReview=true", headers=H, timeout=60)
ok(r, "validation")
e = ok(requests.post(A, headers=H, json={}, timeout=60), "relecture")["id"]
reste = [f["language"] for f in ok(requests.get(f"{A}/{e}/listings", headers=H, timeout=60), "relecture").get("listings", []) if f.get("video")]
requests.delete(f"{A}/{e}", headers=H, timeout=60)
print(f"Vidéo enlevée de {n} fiche(s). Reste avec vidéo : {reste or 'aucune'}")
