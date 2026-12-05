"""Nettoyage des doublons laissés par le bug du 5 déc. (un lancement du robot qui ne voyait pas le précédent).
Lancé à la main par .github/workflows/nettoyer-doublons.yml. SIMULATION=1 : n'efface rien, affiche seulement.
- YouTube : vidéo au MÊME titre mise en ligne moins de 3 h après une autre -> la plus récente est supprimée ;
  commentaires de la chaîne Solfito en double sous une vidéo (même texte, ou 2 commentaires principaux) -> on garde le plus ancien.
- Facebook : Reel à la même légende publié moins de 3 h après un autre -> le plus récent est supprimé ;
  commentaires de la page en double (même texte) sous un Reel -> on garde le plus ancien.
- Instagram : seulement signalé (l'API ne permet pas de supprimer une publication)."""
import os, sys, datetime, requests
SIM = os.environ.get("SIMULATION", "1") != "0"
ECART = datetime.timedelta(hours=3)
d = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00").replace("+0000", "+00:00"))
n = {"supprimé": 0, "erreur": 0}

def effacer(quoi, fn):
    if SIM: print("  [simulation] à supprimer :", quoi); return
    r = fn(); ok = r.status_code in (200, 204) or (r.ok and r.text.strip() in ("", "true", '{"success":true}'))
    n["supprimé" if ok else "erreur"] += 1
    print("  supprimé :" if ok else "  ÉCHEC :", quoi, "" if ok else f"{r.status_code} {r.text[:200]}")

def doublons_videos(liste):  # liste de (cle, date, id, libellé) -> ceux à supprimer
    out, vus = [], {}
    for cle, t, i, lib in sorted(liste, key=lambda v: v[1]):
        prec = vus.get(cle)
        if prec and t - prec <= ECART: out.append((i, lib, t))
        else: vus[cle] = t
    return out

# ---------------- YouTube ----------------
if os.environ.get("YT_REFRESH_TOKEN"):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "youtube"))
    from publier import jeton
    h = {"Authorization": "Bearer " + jeton()}; API = "https://www.googleapis.com/youtube/v3/"
    ch = requests.get(API + "channels?part=id,contentDetails&mine=true", headers=h, timeout=30).json()["items"][0]
    up, moi = ch["contentDetails"]["relatedPlaylists"]["uploads"], ch["id"]
    vids, page = [], ""
    while True:
        j = requests.get(API + f"playlistItems?part=snippet&maxResults=50&playlistId={up}&pageToken={page}", headers=h, timeout=30).json()
        vids += [(it["snippet"]["title"], d(it["snippet"]["publishedAt"]), it["snippet"]["resourceId"]["videoId"], it["snippet"]["title"]) for it in j.get("items", [])]
        page = j.get("nextPageToken")
        if not page: break
    print(f"YouTube : {len(vids)} vidéos sur la chaîne.")
    a_suppr = doublons_videos(vids); suppr_ids = {i for i, _, _ in a_suppr}
    print(f"YouTube : {len(a_suppr)} vidéo(s) en double.")
    for i, lib, t in a_suppr:
        effacer(f"vidéo YouTube « {lib} » ({t:%d/%m %H:%M}) https://youtu.be/{i}",
                lambda i=i: requests.delete(API + f"videos?id={i}", headers=h, timeout=30))
    for _, _, vid, titre in vids:
        if vid in suppr_ids: continue
        threads, page = [], ""
        while True:
            j = requests.get(API + f"commentThreads?part=snippet,replies&maxResults=100&videoId={vid}&pageToken={page}", headers=h, timeout=30).json()
            threads += j.get("items", []); page = j.get("nextPageToken")
            if not page: break
        a_moi = lambda c: ((c["snippet"].get("authorChannelId") or {}).get("value")) == moi
        # commentaires principaux de Solfito : on n'en garde qu'un
        tops = sorted([t["snippet"]["topLevelComment"] for t in threads if a_moi(t["snippet"]["topLevelComment"])], key=lambda c: c["snippet"]["publishedAt"])
        for c in tops[1:]:
            effacer(f"commentaire en double sous « {titre} » : {c['snippet']['textOriginal'][:60]}",
                    lambda c=c: requests.delete(API + f"comments?id={c['id']}", headers=h, timeout=30))
        # réponses de Solfito : même texte sous le même commentaire -> on garde la plus ancienne
        for t in threads:
            if t["snippet"].get("totalReplyCount", 0) < 2: continue
            reps = t.get("replies", {}).get("comments", [])
            if t["snippet"]["totalReplyCount"] > len(reps):
                reps = requests.get(API + f"comments?part=snippet&maxResults=100&parentId={t['id']}", headers=h, timeout=30).json().get("items", [])
            vus = set()
            for c in sorted([c for c in reps if a_moi(c)], key=lambda c: c["snippet"]["publishedAt"]):
                txt = c["snippet"].get("textOriginal", "").strip()
                if txt in vus:
                    effacer(f"réponse en double sous « {titre} » : {txt[:60]}",
                            lambda c=c: requests.delete(API + f"comments?id={c['id']}", headers=h, timeout=30))
                vus.add(txt)

# ---------------- Facebook / Instagram ----------------
tok = os.environ.get("META_PAGE_TOKEN", "").strip()
if tok:
    G = "https://graph.facebook.com/v21.0"
    me = requests.get(f"{G}/me", params={"fields": "id,instagram_business_account{id}", "access_token": tok}, timeout=30)
    if me.status_code != 200:
        pages = requests.get(f"{G}/me/accounts", params={"fields": "id,name,access_token", "access_token": tok}, timeout=30).json().get("data") or []
        pg = next((p for p in pages if "solfito" in (p.get("name") or "").lower()), pages[0] if pages else None)
        tok = pg["access_token"]; me = requests.get(f"{G}/me", params={"fields": "id,instagram_business_account{id}", "access_token": tok}, timeout=30)
    me = me.json(); pid = me["id"]; ig = (me.get("instagram_business_account") or {}).get("id")
    reels, url, prm = [], f"{G}/{pid}/video_reels", {"fields": "id,description,created_time", "limit": 100, "access_token": tok}
    while url:
        j = requests.get(url, params=prm, timeout=30).json(); prm = None
        reels += j.get("data", []); url = (j.get("paging") or {}).get("next")
    print(f"Facebook : {len(reels)} Reels.")
    liste = [((r.get("description") or "")[:80], d(r["created_time"]), r["id"], (r.get("description") or "")[:50]) for r in reels if r.get("description") and r.get("created_time")]
    a_suppr = doublons_videos(liste); suppr_ids = {i for i, _, _ in a_suppr}
    print(f"Facebook : {len(a_suppr)} Reel(s) en double.")
    for i, lib, t in a_suppr:
        effacer(f"Reel Facebook « {lib} » ({t:%d/%m %H:%M}) id {i}",
                lambda i=i: requests.delete(f"{G}/{i}", params={"access_token": tok}, timeout=30))
    for r in reels:
        if r["id"] in suppr_ids: continue
        c = requests.get(f"{G}/{r['id']}/comments", params={"fields": "id,message,from,created_time", "limit": 100, "filter": "stream", "access_token": tok}, timeout=30).json().get("data", [])
        vus = set()
        for k in sorted([k for k in c if (k.get("from") or {}).get("id") == pid], key=lambda k: k.get("created_time", "")):
            txt = (k.get("message") or "").strip()
            if txt in vus:
                effacer(f"commentaire Facebook en double : {txt[:60]}",
                        lambda k=k: requests.delete(f"{G}/{k['id']}", params={"access_token": tok}, timeout=30))
            vus.add(txt)
    if ig:
        med = requests.get(f"{G}/{ig}/media", params={"fields": "id,caption,timestamp,permalink", "limit": 100, "access_token": tok}, timeout=30).json().get("data", [])
        liste = [((m.get("caption") or "")[:80], d(m["timestamp"]), m.get("permalink"), (m.get("caption") or "")[:50]) for m in med if m.get("caption")]
        for lien, lib, t in doublons_videos(liste):
            print(f"  Instagram (à supprimer À LA MAIN) : « {lib} » ({t:%d/%m %H:%M}) {lien}")

print(("SIMULATION : rien n'a été effacé." if SIM else f"Terminé : {n['supprimé']} supprimé(s), {n['erreur']} échec(s)."))
