"""Pays où l'appli Android est visible sur Google Play (piste production).
  python outils/play/pays.py voir       -> montre les langues de fiches, les pays actuels, et les pays SANS fiche (ne change rien)
  python outils/play/pays.py appliquer  -> limite la production aux pays qui ont une fiche (langue de la fiche = langue du pays)
Secret : GOOGLE_PLAY_JSON."""
import json, os, sys, requests
from google.oauth2 import service_account
from google.auth.transport.requests import Request
MODE = sys.argv[1] if len(sys.argv) > 1 else "voir"; PKG = "com.solfito.app"
cr = service_account.Credentials.from_service_account_info(json.loads(os.environ["GOOGLE_PLAY_JSON"]), scopes=["https://www.googleapis.com/auth/androidpublisher"]); cr.refresh(Request())
H = {"Authorization": "Bearer " + cr.token}
A = f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{PKG}/edits"
def ok(r, quoi):
    if r.status_code >= 300: sys.exit(f"{quoi} : {r.status_code} {r.text[:500]}")
    return r.json() if r.text else {}
e = ok(requests.post(A, headers=H, json={}, timeout=60), "ouverture")["id"]
ls = ok(requests.get(f"{A}/{e}/listings", headers=H, timeout=60), "fiches").get("listings", [])
print("Fiches :", " ".join(sorted(l["language"] for l in ls)))
for t in ("production",):
    tr = ok(requests.get(f"{A}/{e}/tracks/{t}", headers=H, timeout=60), "piste")
    for r in tr.get("releases", []):
        print(t, r.get("status"), r.get("name"), "pays:", json.dumps(r.get("countryTargeting"))[:3000])
ca = ok(requests.get(f"{A}/{e}/countryavailability/production", headers=H, timeout=60), "disponibilité")
print("Disponibilité production :", json.dumps(ca)[:6000])
requests.delete(f"{A}/{e}", headers=H, timeout=60)
