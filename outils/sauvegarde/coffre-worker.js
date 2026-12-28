// Solfito : coffre des sauvegardes (Worker Cloudflare « solfito-sauvegardes » + KV du même nom).
// Par le web, GET /etat donne seulement la date de la dernière copie. 2 fois par jour, le Worker appelle la fonction Edge
// « sauvegarde-alerte », qui envoie un e-mail si cette date a plus de 26 h.
// Écriture seule : ni lecture des copies ni suppression par le web. Seul sauvegarde.yml (solfito-robot, main) peut y déposer (jeton OIDC GitHub).
// Copies du jour gardées 35 jours ; celle du 1er du mois gardée 400 jours.
const ISS = "https://token.actions.githubusercontent.com";
const b64 = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const json = (s) => JSON.parse(new TextDecoder().decode(b64(s)));
async function autorise(tok) {
  const [h, p, sig] = tok.split(".");
  if (!sig) return false;
  const tete = json(h), c = json(p), t = Date.now() / 1000;
  if (tete.alg !== "RS256" || c.iss !== ISS || c.aud !== "solfito-sauvegarde-coffre" || !(c.exp > t) || c.nbf > t + 60) return false;
  if (c.repository !== "ricocrocher-collab/solfito-robot" || c.ref !== "refs/heads/main" ||
      c.workflow_ref !== "ricocrocher-collab/solfito-robot/.github/workflows/sauvegarde.yml@refs/heads/main") return false;
  const { keys } = await (await fetch(ISS + "/.well-known/jwks")).json();
  const jwk = keys.find((k) => k.kid === tete.kid);
  if (!jwk) return false;
  const cle = await crypto.subtle.importKey("jwk", { kty: jwk.kty, n: jwk.n, e: jwk.e }, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  return crypto.subtle.verify("RSASSA-PKCS1-v1_5", cle, b64(sig), new TextEncoder().encode(h + "." + p));
}
async function derniere(env) {
  const l = await Promise.all(["jour/", "mois/"].map((prefix) => env.COFFRE.list({ prefix })));
  const d = l.flatMap((x) => x.keys.map((k) => k.name.slice(5, 21))).sort().pop();
  return d ? d.replace("h", ":") + ":00Z" : null;
}
export default {
  async scheduled(_e, _env, ctx) {
    ctx.waitUntil(fetch("https://lskljjzijrtmakbinecr.supabase.co/functions/v1/sauvegarde-alerte", { method: "POST", body: "{}" }));
  },
  async fetch(req, env) {
    if (req.method === "GET" && new URL(req.url).pathname === "/etat") return Response.json({ derniere: await derniere(env) }, { headers: { "Cache-Control": "no-store" } });
    if (req.method !== "PUT") return new Response("Solfito", { status: 404 });
    let ok = false;
    try { ok = await autorise((req.headers.get("authorization") || "").replace(/^Bearer /i, "")); } catch (_) {}
    if (!ok) return new Response("Refusé", { status: 403 });
    const corps = await req.arrayBuffer();
    if (corps.byteLength < 100000 || corps.byteLength > 25 * 1024 * 1024) return new Response("Taille anormale", { status: 422 });
    const iso = new Date().toISOString(), mois = iso.slice(8, 10) === "01";
    const nom = (mois ? "mois/" : "jour/") + iso.slice(0, 16).replace(":", "h") + ".tar.age";
    await env.COFFRE.put(nom, corps, { expirationTtl: (mois ? 400 : 35) * 86400, metadata: { octets: corps.byteLength } });
    return Response.json({ ok: true, nom, octets: corps.byteLength });
  },
};
