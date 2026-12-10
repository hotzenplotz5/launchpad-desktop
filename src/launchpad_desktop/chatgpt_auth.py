"""Official Sign in with ChatGPT for a locally hosted open-source client."""
import base64
import hashlib
import json
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError

from .auth import credential_store
from .launchpad import Cancelled

ISSUER = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
AUTHORIZE = ISSUER + "/api/accounts/authorize"
TOKEN = ISSUER + "/api/accounts/oauth/token"
JWKS = ISSUER + "/.well-known/jwks.json"
DISCOVERY = ISSUER + "/.well-known/openid-configuration"
USAGE_URL = "https://chatgpt.com/settings/usage"
SERVICE = "LaunchpadApp.ChatGPT"
SCOPES = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
PLAN_SCOPES = {"resource.invoke", "chatgpt.tokens.use.direct"}
APP_NAME = "Launchpad App"


class ChatGPTError(ValueError):
    """User-facing, credential-free error."""


def check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request_json(url, *, form=None, token=None, empty=False):
    if url not in (TOKEN, JWKS, DISCOVERY, RESOURCE + "/models"):
        parsed = urlsplit(url)
        if not (empty and parsed.scheme == "https" and parsed.netloc == "auth.openai.com"
                and not parsed.query and not parsed.fragment):
            raise ChatGPTError("OpenAI endpoint not confirmed.")
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = urlencode(form).encode() if form is not None else None
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        with build_opener(NoRedirect()).open(Request(url, data=data, headers=headers), timeout=15) as response:
            payload = response.read(1024 * 1024 + 1)
        if empty and not payload:
            return {}
        if len(payload) > 1024 * 1024:
            raise ChatGPTError("OpenAI response too large.")
        result = json.loads(payload)
        if not isinstance(result, dict):
            raise ChatGPTError("Unexpected OpenAI response.")
        return result
    except HTTPError as exc:
        if exc.code == 429:
            raise ChatGPTError("ChatGPT usage limit reached. Manage usage in ChatGPT settings.") from None
        raise ChatGPTError("OpenAI HTTP " + str(exc.code) + ".") from None
    except ChatGPTError:
        raise
    except Exception:
        raise ChatGPTError("OpenAI connection or response unavailable.") from None


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def authorization_parameters(host, client_id, redirect, state, nonce, verifier):
    values = {"client_id": client_id or "dynamic_agent_client",
              "ext_agent_host_id": host, "response_type": "code", "redirect_uri": redirect,
              "scope": SCOPES, "resource": RESOURCE, "state": state, "nonce": nonce,
              "code_challenge_method": "S256",
              "code_challenge": _b64(hashlib.sha256(verifier.encode("ascii")).digest())}
    if not client_id:
        values["agent_name_hint"] = APP_NAME
    return values


def _identity(id_token, client_id, nonce):
    import jwt
    try:
        header = jwt.get_unverified_header(id_token)
        if header.get("alg") != "RS256" or not header.get("kid"):
            raise ValueError()
        keys = [key for key in request_json(JWKS)["keys"] if key.get("kid") == header["kid"]]
        if len(keys) != 1 or keys[0].get("kty") != "RSA":
            raise ValueError()
        key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(keys[0]))
        if key.key_size < 2048:
            raise ValueError()
        claims = jwt.decode(id_token, key, algorithms=["RS256"], issuer=ISSUER,
                            audience=client_id, leeway=5,
                            options={"require": ["iss", "aud", "sub", "exp", "iat", "nonce"]})
        if (not isinstance(claims.get("nonce"), str)
                or not secrets.compare_digest(claims["nonce"], nonce)
                or not isinstance(claims.get("sub"), str) or not claims["sub"]
                or (claims.get("azp") is not None and claims["azp"] != client_id)
                or (isinstance(claims.get("aud"), list) and len(claims["aud"]) > 1
                    and claims.get("azp") != client_id)):
            raise ValueError()
        return claims
    except ChatGPTError:
        raise
    except Exception:
        raise ChatGPTError("ChatGPT identity could not be verified.") from None


def _record(token, previous=None):
    previous = previous or {}
    scope = token.get("scope", previous.get("scope", ""))
    if not isinstance(scope, str) or not PLAN_SCOPES.issubset(scope.split()):
        raise ChatGPTError("ChatGPT plan usage permission was not granted.")
    if str(token.get("token_type", "")).lower() != "bearer":
        raise ChatGPTError("Unexpected ChatGPT credential type.")
    access, refresh = token.get("access_token"), token.get("refresh_token", previous.get("refresh_token"))
    expiry = token.get("expires_in")
    if (not isinstance(access, str) or not access or not isinstance(refresh, str) or not refresh
            or not isinstance(expiry, (int, float)) or not 0 < expiry <= 86400 * 30):
        raise ChatGPTError("Incomplete ChatGPT credentials.")
    return dict(previous, access_token=access, refresh_token=refresh,
                scope=scope, expires_at=time.time() + expiry)


def _pointer(store, client):
    raw = store.get_password(SERVICE, client)
    if not raw:
        return None
    value = json.loads(raw)
    if (not isinstance(value, dict) or not isinstance(value.get("generation"), str)
            or not isinstance(value.get("count"), int) or not 1 <= value["count"] <= 128):
        raise ChatGPTError("Stored ChatGPT registration is unreadable.")
    return value


def _chunk_key(client, pointer, index):
    return client + ":" + pointer["generation"] + ":" + str(index)


def load_record(client, store=None):
    store = store or credential_store()
    pointer = _pointer(store, client)
    if pointer is None:
        return None
    parts = [store.get_password(SERVICE, _chunk_key(client, pointer, i))
             for i in range(pointer["count"])]
    if not all(isinstance(part, str) for part in parts):
        raise ChatGPTError("Stored ChatGPT registration is incomplete.")
    result = json.loads("".join(parts))
    if result.get("client_id") != client:
        raise ChatGPTError("Stored ChatGPT registration does not match.")
    return result


def _delete_chunks(store, client, pointer):
    if pointer:
        for i in range(pointer["count"]):
            try:
                store.delete_password(SERVICE, _chunk_key(client, pointer, i))
            except Exception:
                pass


def save_record(record, store=None):
    """Use the existing native store; small chunks fit Windows Credential Manager."""
    store = store or credential_store()
    client = record["client_id"]
    payload = json.dumps(record, ensure_ascii=True, separators=(",", ":"))
    chunks = [payload[i:i + 900] for i in range(0, len(payload), 900)]
    if not 1 <= len(chunks) <= 128:
        raise ChatGPTError("ChatGPT credential record exceeds local storage limit.")
    old = _pointer(store, client)
    pointer = {"generation": secrets.token_hex(12), "count": len(chunks)}
    try:
        for i, part in enumerate(chunks):
            store.set_password(SERVICE, _chunk_key(client, pointer, i), part)
        store.set_password(SERVICE, client, json.dumps(pointer))
    except Exception:
        _delete_chunks(store, client, pointer)
        raise ChatGPTError("ChatGPT credentials could not be stored securely.") from None
    _delete_chunks(store, client, old)


def authorize(host, client_id, cancelled, store=None, browser_open=None):
    check(cancelled)
    store = store or credential_store()
    previous = load_record(client_id, store) if client_id else None
    if client_id and not previous:
        raise ChatGPTError("Saved ChatGPT registration unavailable. Add the account again.")
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    result = {}
    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def setup(self):
            super().setup()
            self.connection.settimeout(3)
        def do_GET(self):
            query = urlsplit(self.path)
            try:
                fields = parse_qs(query.query, keep_blank_values=True, max_num_fields=16)
            except ValueError:
                fields = {}
            def one(name):
                items = fields.get(name, [])
                return items[0] if len(items) == 1 else ""
            received_state = one("state")
            valid = (query.path == "/auth/callback" and received_state
                     and secrets.compare_digest(received_state.encode("utf-8"), state.encode("ascii")))
            if valid:
                result.update(code=one("code"), client=one("client_id"), error=one("error"))
            body = (b"Return to Launchpad App." if valid else b"Invalid callback.")
            self.send_response(200 if valid else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        server.timeout = 0.25
        redirect = "http://127.0.0.1:" + str(server.server_port) + "/auth/callback"
        params = authorization_parameters(host, client_id, redirect, state, nonce, verifier)
        if not (browser_open or webbrowser.open)(AUTHORIZE + "?" + urlencode(params)):
            raise ChatGPTError("Could not open the ChatGPT sign-in browser.")
        deadline = time.monotonic() + 180
        while not result and time.monotonic() < deadline:
            check(cancelled)
            server.handle_request()
    check(cancelled)
    if not result or result.get("error") or not result.get("code"):
        raise ChatGPTError("ChatGPT sign-in cancelled, declined or timed out.")
    issued = result.get("client") or client_id
    if (not issued or issued == "dynamic_agent_client" or len(issued) > 200
            or (client_id and issued != client_id)):
        raise ChatGPTError("ChatGPT registration identity could not be confirmed.")
    tokens = request_json(TOKEN, form={"grant_type": "authorization_code", "client_id": issued,
        "code": result["code"], "code_verifier": verifier, "redirect_uri": redirect, "resource": RESOURCE})
    claims = _identity(tokens.get("id_token", ""), issued, nonce)
    if previous and claims["sub"] != previous["subject"]:
        raise ChatGPTError("ChatGPT account differs from the saved registration.")
    record = _record(tokens)
    record.update(client_id=issued, subject=claims["sub"], email=str(claims.get("email") or ""),
                  id_token=tokens["id_token"], host_id=host)
    check(cancelled)
    save_record(record, store)
    return issued, record["email"] or "ChatGPT", True, "ChatGPT plan connected."


def access_for(client, cancelled, store=None):
    check(cancelled)
    store = store or credential_store()
    record = load_record(client, store)
    if not record or not record.get("refresh_token"):
        raise ChatGPTError("Sign in with ChatGPT first.")
    if not PLAN_SCOPES.issubset(str(record.get("scope", "")).split()):
        raise ChatGPTError("ChatGPT plan usage permission is missing.")
    if record.get("expires_at", 0) <= time.time() + 120:
        tokens = request_json(TOKEN, form={"grant_type": "refresh_token", "client_id": client,
            "refresh_token": record["refresh_token"], "resource": RESOURCE})
        record = _record(tokens, record)
        save_record(record, store)
    check(cancelled)
    return record["access_token"]


def sign_out(client, cancelled, store=None):
    check(cancelled)
    store = store or credential_store()
    record = load_record(client, store)
    if not record:
        return client, "ChatGPT", False, "No saved ChatGPT session."
    confirmed = True
    if record.get("refresh_token"):
        try:
            endpoint = request_json(DISCOVERY)["revocation_endpoint"]
            request_json(endpoint, form={"token": record["refresh_token"],
                "token_type_hint": "refresh_token", "client_id": client}, empty=True)
        except Exception:
            confirmed = False
    for name in ("access_token", "refresh_token", "id_token", "scope", "expires_at"):
        record.pop(name, None)
    save_record(record, store)
    return client, record.get("email") or "ChatGPT", False, (
        "ChatGPT signed out." if confirmed else
        "Local ChatGPT session removed; remote revocation not confirmed. Disconnect in ChatGPT settings.")


def account_action(action, host, client, cancelled):
    try:
        if action == "login":
            return authorize(host, client, cancelled)
        if action == "logout" and client:
            return sign_out(client, cancelled)
        raise ChatGPTError("Unknown ChatGPT account action.")
    except Cancelled:
        raise
    except ChatGPTError as exc:
        return client, "", None, str(exc)
    except Exception:
        return client, "", None, "ChatGPT account action failed; check the connection or credential store."
