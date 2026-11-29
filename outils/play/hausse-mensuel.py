"""HAUSSE des abonnements MENSUELS Google Play (Solo 7,99 -> 9,99 EUR, Famille 11,99 -> 14,99 EUR ; x1,25 dans chaque pays).
  python outils/play/hausse-mensuel.py voir        -> affiche les hausses prévues (ne change rien)
  python outils/play/hausse-mensuel.py appliquer   -> nouveaux prix pour les NOUVEAUX abonnés seulement
Les abonnés actuels gardent leur prix (règle Google : ils restent sur l'ancien prix tant qu'on ne lance pas
« migratePrices », que ce script n'appelle JAMAIS). Annuels jamais touchés (seulement les forfaits de base P1M).
⚠️ GOOGLE PLAY GELÉ (29 nov.) tant que la vérification n'est pas finie : ne lancer QUE sur demande du propriétaire,
en même temps qu'Apple (dépôt solfito : outils/app-store/asc-hausse-mensuel.py), puis retirer « if(nativeApp)return; »
dans site/js/264-prix-locaux.js (dépôt solfito).
Secret : GOOGLE_PLAY_JSON (compte de service, droit « Gérer les commandes et les abonnements »)."""
import json, os, sys, math, requests
from google.oauth2 import service_account
from google.auth.transport.requests import Request
MODE = sys.argv[1] if len(sys.argv) > 1 else "voir"; PKG = "com.solfito.app"; FACTEUR = 1.25
cr = service_account.Credentials.from_service_account_info(json.loads(os.environ["GOOGLE_PLAY_JSON"]), scopes=["https://www.googleapis.com/auth/androidpublisher"]); cr.refresh(Request())
H = {"Authorization": "Bearer " + cr.token}
B = f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{PKG}"
ENTIERES = ("JPY", "KRW", "IDR", "VND", "CLP", "COP", "PYG", "HUF", "UGX", "TZS", "KZT", "MNT", "LAK", "KHR", "MMK", "UZS", "NGN", "PKR", "LKR", "INR")
def ok(r, quoi):
    if r.status_code >= 300: sys.exit(f"{quoi} : {r.status_code} {r.text[:500]}")
    return r.json() if r.text else {}
def money(units, nanos): return int(units or 0) + (nanos or 0) / 1e9
def mk(cur, v):
    u = math.floor(v); n = int(round((v - u) * 1e9)); return {"currencyCode": cur, "units": str(u), "nanos": n}
def joli(v, cur):
    # Prix « propres » vers le haut : 9,9875 -> 9,99 ; 14,9875 -> 14,99 ; 1375 -> 1380 ; 98750 -> 99000
    if v >= 1000: pas = 10 if v < 10000 else 100 if v < 100000 else 1000; return float(math.ceil(v / pas - 0.02) * pas)
    if v >= 100 or cur in ENTIERES: return float(math.ceil(v - 0.02))
    return math.ceil(v - 0.02) - 0.01
subs = ok(requests.get(f"{B}/subscriptions", headers=H, timeout=60), "liste").get("subscriptions", [])
print(f"{len(subs)} abonnement(s)")
for s in subs:
    pid = s["productId"]; chg = False
    for bp in s.get("basePlans", []):
        per = (bp.get("autoRenewingBasePlanType") or {}).get("billingPeriodDuration")
        if per != "P1M": print(f"\n{pid}/{bp['basePlanId']} ({per}) : pas mensuel, ignoré"); continue
        print(f"\n{pid}/{bp['basePlanId']} ({bp.get('state')}) : {len(bp.get('regionalConfigs', []))} pays")
        for r in bp.get("regionalConfigs", []):
            if "price" not in r: continue
            cur = r["price"]["currencyCode"]; avant = money(r["price"].get("units"), r["price"].get("nanos"))
            apres = joli(avant * FACTEUR, cur)
            if apres <= avant * 1.03: continue
            if r["regionCode"] in ("FR", "DE", "US", "GB", "BR", "JP", "IN", "ID"): print(f"   {r['regionCode']} : {avant:g} -> {apres:g} {cur}")
            r["price"] = mk(cur, apres); chg = True
        o = bp.get("otherRegionsConfig")
        if o:   # prix des futurs nouveaux pays
            for k in ("usdPrice", "eurPrice"):
                if k in o: v = money(o[k].get("units"), o[k].get("nanos")); o[k] = mk(o[k]["currencyCode"], joli(v * FACTEUR, o[k]["currencyCode"])); chg = True
    if chg and MODE == "appliquer":
        for ver in ["2026/01", "2025/07", "2025/03", "2025/01", "2024/07", "2024/01", "2023/07", "2023/01", "2022/02"]:
            r = requests.patch(f"{B}/subscriptions/{pid}", headers=H, params={"updateMask": "basePlans", "regionsVersion.version": ver, "latencyTolerance": "PRODUCT_UPDATE_LATENCY_TOLERANCE_LATENCY_TOLERANT"}, json=s, timeout=120)
            if r.status_code < 300: print(f"  -> {pid} mis à jour (pays {ver})"); break
            if "version" in r.text.lower(): print(f"   (pays {ver} : {r.json().get('error',{}).get('message','')[:120]})"); continue
            ok(r, f"mise à jour {pid}")
        else: sys.exit(f"aucune version des pays acceptée pour {pid}")
print("\nMode :", MODE, "(rien n'a été changé)" if MODE != "appliquer" else "(nouveaux abonnés seulement ; abonnés actuels à l'ancien prix)")
