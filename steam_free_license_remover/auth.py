"""Steam login without a browser (IAuthenticationService), the way the web login does it.

The password is used once to get a refresh token and is never stored. The refresh token
later turns into store.steampowered.com cookies through Steam's own finalizelogin step.
"""

import base64
import json
import os
import secrets
import time
from urllib.parse import urlencode

API = "https://api.steampowered.com/IAuthenticationService"
COMMUNITY = "https://steamcommunity.com"
FINALIZE_URL = "https://login.steampowered.com/jwt/finalizelogin"
STORE_DOMAIN = "store.steampowered.com"
HEADERS = {"Origin": COMMUNITY, "Referer": COMMUNITY + "/"}

# EAuthSessionGuardType
GUARD_NONE, GUARD_EMAIL_CODE, GUARD_DEVICE_CODE, GUARD_DEVICE_CONFIRM = 1, 2, 3, 4
# EResult values worth naming
ERESULT_TEXT = {
    5: "wrong account name or password",
    63: "this account needs a Steam Guard code",
    65: "wrong Steam Guard code",
    84: "too many attempts; wait a while and try again",
    88: "wrong Steam Guard code",
}


class LoginError(Exception):
    pass


def rsa_encrypt(message: bytes, mod_hex: str, exp_hex: str, randbytes=os.urandom) -> str:
    """RSA PKCS#1 v1.5 encryption, base64-encoded, as Steam's login page does it."""
    n, e = int(mod_hex, 16), int(exp_hex, 16)
    k = (n.bit_length() + 7) // 8
    if len(message) > k - 11:
        raise LoginError("password too long")
    pad = b""
    while len(pad) < k - 3 - len(message):
        pad += bytes(b for b in randbytes(k) if b)
    block = b"\x00\x02" + pad[: k - 3 - len(message)] + b"\x00" + message
    c = pow(int.from_bytes(block, "big"), e, n)
    return base64.b64encode(c.to_bytes(k, "big")).decode()


def _api(web, method, data, http="POST"):
    url = f"{API}/{method}/v1"
    if http == "GET":
        r = web.get(url + "?" + urlencode(data), headers=HEADERS)
    else:
        r = web.post(url, data, headers=HEADERS)
    eresult = int(r.headers.get("X-eresult") or r.headers.get("x-eresult") or 1)
    try:
        body = json.loads(r.text).get("response", {})
    except ValueError:
        body = {}
    if r.status != 200 or eresult != 1:
        why = ERESULT_TEXT.get(eresult, f"Steam error {eresult} (HTTP {r.status})")
        raise LoginError(f"{method}: {why}", eresult)
    return body


def login(web, account_name, password, ask_code, say, sleep=time.sleep, timeout=300):
    """Log in with a password and Steam Guard; returns {'steamid', 'refresh_token', ...}.

    ask_code(kind, can_confirm_in_app) returns the code typed, or "" to confirm in the app.
    """
    key = _api(web, "GetPasswordRSAPublicKey", {"account_name": account_name}, http="GET")
    begin = _api(web, "BeginAuthSessionViaCredentials", {
        "account_name": account_name,
        "encrypted_password": rsa_encrypt(password.encode(), key["publickey_mod"], key["publickey_exp"]),
        "encryption_timestamp": key["timestamp"],
        "persistence": "1",
    })
    client_id, request_id, steamid = begin["client_id"], begin["request_id"], begin["steamid"]
    kinds = {c.get("confirmation_type") for c in begin.get("allowed_confirmations", [])}
    code_kind = GUARD_DEVICE_CODE if GUARD_DEVICE_CODE in kinds else (
        GUARD_EMAIL_CODE if GUARD_EMAIL_CODE in kinds else None)

    if code_kind:
        for attempt in range(3):
            code = ask_code("app" if code_kind == GUARD_DEVICE_CODE else "email",
                            GUARD_DEVICE_CONFIRM in kinds).strip()
            if not code:
                break
            try:
                _api(web, "UpdateAuthSessionWithSteamGuardCode", {
                    "client_id": client_id, "steamid": steamid,
                    "code": code, "code_type": str(code_kind),
                })
                break
            except LoginError as e:
                if attempt == 2:
                    raise
                say(f"{e.args[0].split(': ', 1)[-1]}, try again.")
    elif GUARD_DEVICE_CONFIRM in kinds:
        say("Approve the login in the Steam mobile app.")
    elif GUARD_NONE not in kinds and kinds:
        raise LoginError(f"unsupported Steam Guard method {sorted(kinds)}")

    interval = float(begin.get("interval") or 5)
    deadline = time.monotonic() + timeout
    while True:
        status = _api(web, "PollAuthSessionStatus", {"client_id": client_id, "request_id": request_id})
        if status.get("refresh_token"):
            return {"steamid": steamid, "refresh_token": status["refresh_token"],
                    "account_name": status.get("account_name") or account_name}
        if status.get("new_client_id"):
            client_id = status["new_client_id"]
        if time.monotonic() > deadline:
            raise LoginError("timed out waiting for Steam Guard approval")
        sleep(interval)


def web_login(web, session):
    """Turn the saved refresh token into store.steampowered.com cookies."""
    sessionid = secrets.token_hex(12)
    web.set_cookie(STORE_DOMAIN, "sessionid", sessionid)
    web.set_cookie("steamcommunity.com", "sessionid", sessionid)
    r = web.post(FINALIZE_URL, {
        "nonce": session["refresh_token"], "sessionid": sessionid,
        "redir": COMMUNITY + "/login/home/?goto=",
    }, headers=HEADERS)
    try:
        data = json.loads(r.text)
    except ValueError:
        data = {}
    transfers = data.get("transfer_info") or []
    if r.status != 200 or not transfers:
        raise LoginError("the saved Steam login has expired or was revoked; run `login` again")
    for t in transfers:
        web.post(t["url"], {**t.get("params", {}), "steamID": session["steamid"]})
    if not web.cookie(STORE_DOMAIN, "steamLoginSecure"):
        raise LoginError("Steam did not accept the saved login; run `login` again")
    return sessionid
