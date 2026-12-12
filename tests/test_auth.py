import base64
import json
import unittest

from steam_free_license_remover import auth
from steam_free_license_remover.web import Response
from tests.fakes import FakeWeb, api

# A small RSA key from two Mersenne primes, enough to check the padding round-trips.
P, Q, E = 2**89 - 1, 2**107 - 1, 65537
N = P * Q
D = pow(E, -1, (P - 1) * (Q - 1))


def rsa_decrypt(b64):
    k = (N.bit_length() + 7) // 8
    block = pow(int.from_bytes(base64.b64decode(b64), "big"), D, N).to_bytes(k, "big")
    assert block[:2] == b"\x00\x02" and 0 not in block[2:10]
    return block[block.index(0, 2) + 1:]


class RsaTest(unittest.TestCase):
    def test_round_trip(self):
        for msg in (b"pw", "sênha".encode()):
            self.assertEqual(rsa_decrypt(auth.rsa_encrypt(msg, f"{N:x}", f"{E:x}")), msg)

    def test_too_long(self):
        with self.assertRaises(auth.LoginError):
            auth.rsa_encrypt(b"x" * 40, f"{N:x}", f"{E:x}")


def steam(guard_types, code_results=(1,), polls=({"refresh_token": "RT", "account_name": "me"},)):
    code_results, polls = list(code_results), list(polls)
    seen = {}

    def begin(u, d):
        seen["password"] = rsa_decrypt(d["encrypted_password"])
        return api({"client_id": "C", "request_id": "R", "steamid": "765", "interval": 1,
                    "allowed_confirmations": [{"confirmation_type": t} for t in guard_types]})

    def code(u, d):
        seen.setdefault("codes", []).append((d["code"], d["code_type"]))
        r = code_results.pop(0)
        return api({}, eresult=r)

    web = FakeWeb([
        ("GET", auth.API + "/GetPasswordRSAPublicKey", lambda u, d: api(
            {"publickey_mod": f"{N:x}", "publickey_exp": f"{E:x}", "timestamp": "123"})),
        ("POST", auth.API + "/BeginAuthSessionViaCredentials", begin),
        ("POST", auth.API + "/UpdateAuthSessionWithSteamGuardCode", code),
        ("POST", auth.API + "/PollAuthSessionStatus", lambda u, d: api(polls.pop(0))),
    ])
    return web, seen


class LoginTest(unittest.TestCase):
    def run_login(self, web, codes):
        codes, said, asked = list(codes), [], []

        def ask(kind, can_confirm):
            asked.append((kind, can_confirm))
            return codes.pop(0)
        session = auth.login(web, "me", "hunter2", ask, said.append, sleep=lambda s: None)
        return session, said, asked

    def test_mobile_code(self):
        web, seen = steam([auth.GUARD_DEVICE_CODE, auth.GUARD_DEVICE_CONFIRM])
        session, _, asked = self.run_login(web, ["ab12c"])
        self.assertEqual(session, {"steamid": "765", "refresh_token": "RT", "account_name": "me"})
        self.assertEqual(seen["password"], b"hunter2")
        self.assertEqual(seen["codes"], [("ab12c", "3")])
        self.assertEqual(asked, [("app", True)])

    def test_email_code_wrong_then_right(self):
        web, seen = steam([auth.GUARD_EMAIL_CODE], code_results=(65, 1))
        _, said, _ = self.run_login(web, ["bad", "good"])
        self.assertEqual(seen["codes"], [("bad", "2"), ("good", "2")])
        self.assertEqual(said, ["wrong Steam Guard code, try again."])

    def test_three_wrong_codes_fail(self):
        web, _ = steam([auth.GUARD_EMAIL_CODE], code_results=(65, 65, 65))
        with self.assertRaisesRegex(auth.LoginError, "wrong Steam Guard code"):
            self.run_login(web, ["a", "b", "c"])

    def test_confirm_in_app_polls_until_approved(self):
        web, seen = steam([auth.GUARD_DEVICE_CODE, auth.GUARD_DEVICE_CONFIRM],
                          polls=({}, {}, {"refresh_token": "RT"}))
        session, _, _ = self.run_login(web, [""])
        self.assertNotIn("codes", seen)
        self.assertEqual(session["refresh_token"], "RT")
        self.assertEqual(sum(1 for c in web.calls if "PollAuthSessionStatus" in c[1]), 3)

    def test_wrong_password(self):
        web = FakeWeb([
            ("GET", auth.API + "/GetPasswordRSAPublicKey", lambda u, d: api(
                {"publickey_mod": f"{N:x}", "publickey_exp": f"{E:x}", "timestamp": "1"})),
            ("POST", auth.API + "/BeginAuthSessionViaCredentials", lambda u, d: api({}, eresult=5)),
        ])
        with self.assertRaisesRegex(auth.LoginError, "wrong account name or password"):
            self.run_login(web, [])


class WebLoginTest(unittest.TestCase):
    SESSION = {"steamid": "765", "refresh_token": "RT"}

    def test_transfers_set_store_cookie(self):
        web = None

        def settoken(u, d):
            self.assertEqual(d, {"nonce": "n", "auth": "a", "steamID": "765"})
            web.set_cookie(auth.STORE_DOMAIN, "steamLoginSecure", "x")
            return Response(200, u, "{}")
        web = FakeWeb([
            ("POST", auth.FINALIZE_URL, lambda u, d: Response(200, u, json.dumps({"transfer_info": [
                {"url": "https://store.steampowered.com/login/settoken", "params": {"nonce": "n", "auth": "a"}}]}))),
            ("POST", "https://store.steampowered.com/login/settoken", settoken),
        ])
        sid = auth.web_login(web, self.SESSION)
        self.assertEqual(web.cookie(auth.STORE_DOMAIN, "sessionid"), sid)
        self.assertEqual(web.calls[0][2]["nonce"], "RT")

    def test_expired_token(self):
        web = FakeWeb([("POST", auth.FINALIZE_URL, lambda u, d: Response(401, u, '{"error": 1}'))])
        with self.assertRaisesRegex(auth.LoginError, "run `login` again"):
            auth.web_login(web, self.SESSION)


if __name__ == "__main__":
    unittest.main()
