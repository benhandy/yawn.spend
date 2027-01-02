// Private, disposable provider. No network bindings beyond the supervisor's loopback pair.
import { Provider } from "oidc-provider";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { createPrivateKey, createPublicKey, hash, randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { join } from "node:path";
import assert from "node:assert/strict";

const env = process.env;
assert.equal(env.YAWN_RUNTIME, "stage-test");
assert.equal(env.YAWN_ENV, "local");
assert.equal(env.YAWN_FRESH_CHECK, "1");
assert.equal(env.YAWN_FACTOR_CHECK, "required");
assert.equal(env.YAWN_NODE_PROVIDER, "1");
assert(!env.DEBUG, "Never trace provider requests");
const helper = spawn("python", ["-m", "evaluation.identity.bridge"], {stdio:["pipe","pipe","inherit"]});
const messages = createInterface({ input:helper.stdout })[Symbol.asyncIterator]();
const receive = async () => JSON.parse((await messages.next()).value);
const cfg = await receive();
const privateKey = createPrivateKey(readFileSync(join(env.YAWN_ISSUER_DIR, "private.pem")));
const publicKey = createPublicKey(privateKey).export({type:"spki", format:"der"});
const kid = hash("sha256", publicKey, "base64url");
const key = {...privateKey.export({format:"jwk"}), use:"sig", alg:"RS256", kid};

const op = new Provider(cfg.origin, {
  clients:[{client_id:cfg.client, grant_types:["authorization_code"], redirect_uris:[cfg.callback],
            response_types:["code"], token_endpoint_auth_method:"none", id_token_signed_response_alg:"RS256"}],
  routes:{authorization:"/authorize"},
  jwks:{keys:[key]},
  cookies:{keys:[randomBytes(32).toString("base64url")], short:{secure:false}, long:{secure:false}},
  responseTypes:["code"], clientAuthMethods:["none"], scopes:["openid","email"], acrValues:[cfg.acr],
  pkce:{required:()=>true},
  claims:{openid:["sub","acr","amr","auth_time"],email:["email","email_verified"]},
  ttl:{IdToken:120, AuthorizationCode:60, Interaction:180, Session:600, Grant:600, AccessToken:120},
  features:{devInteractions:{enabled:false}, userinfo:{enabled:false}, rpInitiatedLogout:{enabled:false},
            requestObjects:{enabled:false}, pushedAuthorizationRequests:{enabled:false}},
  interactions:{url:(ctx, flow)=>"/verify/"+flow.uid},
  findAccount:async (ctx, id)=>!Object.hasOwn(cfg.accounts,id) ? undefined : ({
    accountId:id, claims:async()=>({sub:id,email:cfg.accounts[id],email_verified:true}),
  }),
});
op.removeAllListeners("server_error");
op.on("server_error", ()=>console.error("Isolated provider rejected an operation."));
const handle = op.callback();
const assets = {"/provider.css":"evaluation/identity/provider.css","/pilot.css":"pilot/pilot.css", "/mark.svg":"web/mark.svg", "/inter.woff2":"web/inter.woff2"};
const options = Object.entries(cfg.accounts).map(([id, email])=>'<option value="'+id+'">'+email+'</option>').join("");
const form = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Two-step verification · Isolated provider</title><link rel="stylesheet" href="/pilot.css"><link rel="stylesheet" href="/provider.css"><link rel="icon" href="/mark.svg">
<header><span class="brand"><img src="/mark.svg" alt="" width="30"> yawn.spend</span><span class="label">Local identity provider</span></header>
<main class="spread welcome">
<div><p class="label">Fictional identity · Independent provider</p><h1>Verify both steps</h1>
<p class="lead">Use the generated passphrase and the next one-time code.</p><p>Never use real credentials here.</p></div>
<form method="post" class="sheet">
<label>Test account<select name="subject" required>${options}</select></label>
<label>Test passphrase<input type="password" name="passphrase" autocomplete="current-password" required></label>
<label>One-time code<input name="number" inputmode="numeric" autocomplete="one-time-code" maxlength="8" required></label>
<div class="actions"><button class="primary">Verify and continue</button></div></form></main></html>`;

let busy = false;
async function dispatch(req, res) {
  assert.equal(req.socket.remoteAddress, "127.0.0.1");
  assert.equal("http://"+req.headers.host, cfg.origin);
  assert(!req.url.startsWith("//"));
  const path = new URL(req.url, cfg.origin).pathname;
  assert(Number(req.headers["content-length"] ?? 0) <= 4096 && !req.headers["transfer-encoding"]);
  if (path === "/health/") return res.end("ready");
  if (Object.hasOwn(assets, path)) {
    res.setHeader("Content-Type",path.endsWith(".css")?"text/css":path.endsWith(".svg")?"image/svg+xml":"font/woff2");
    return res.end(readFileSync(assets[path]));
  }
  if (!path.startsWith("/verify/")) {
    assert(["/authorize","/token","/jwks","/.well-known/openid-configuration"].includes(path) || path.startsWith("/authorize/"));
    return handle(req,res);
  }
  res.setHeader("Cache-Control","no-store");
  res.setHeader("Referrer-Policy","same-origin");
  res.setHeader("Content-Security-Policy","default-src 'self'; script-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self' "+cfg.callback);
  const {uid,params,prompt,session,grantId} = await op.interactionDetails(req,res);
  assert.equal(path,"/verify/"+uid);
  assert.equal(params.client_id,cfg.client);
  assert.equal(params.redirect_uri,cfg.callback);
  assert.equal(params.scope,"openid email");
  assert.equal(params.acr_values,cfg.acr);
  if (prompt.name === "consent") {
    // A single fixed offline exercise client. Never grant refresh or additional scopes.
    const grant = grantId ? await op.Grant.find(grantId) :
      new op.Grant({accountId:session.accountId, clientId:cfg.client});
    grant.addOIDCScope("openid email");
    return op.interactionFinished(req,res,{consent:{grantId:await grant.save()}},{mergeWithLastSubmission:true});
  }
  assert.equal(prompt.name,"login");
  if (req.method === "GET") {
    res.setHeader("Content-Type","text/html; charset=utf-8");
    return res.end(form);
  }
  assert.equal(req.method,"POST");
  assert.equal(req.headers.origin,cfg.origin);
  assert.equal(req.headers["content-type"],"application/x-www-form-urlencoded");
  let body="";
  for await (const part of req) { body+=part; assert(body.length<=4096); }
  assert(!busy);
  busy=true;
  try {
    helper.stdin.write(JSON.stringify(body)+"\n");
    const accountId=await receive();
    if (!accountId) return res.writeHead(400).end("Verification failed or expired.");
    await op.interactionFinished(req,res,{login:{accountId,amr:cfg.amr,acr:cfg.acr,remember:false}},
                                 {mergeWithLastSubmission:false});
  } finally { busy=false; }
}
const server=createServer((req,res)=>dispatch(req,res).catch(()=>{
  if (!res.headersSent) res.writeHead(400);
  res.end("Invalid local request.");
}));
server.requestTimeout=10000;
server.maxConnections=24;
server.listen(cfg.port, "127.0.0.1");
helper.on("exit",()=>process.exit(1));
