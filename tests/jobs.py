"""jobs.py first|again   Who can publish and who can read. image.sh runs this beside Pulp. "again" is after a crash."""
import base64
import hashlib
import http.server
import io
import json
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
import zipfile

import django
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

django.setup()
from pulp_python.app.models import PythonRepository  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from pulpcore.app.models.role import Role  # noqa: E402
from pulpcore.app.util import get_url  # noqa: E402

INDEX, FILES = "http://127.0.0.1:24817", "http://127.0.0.1:24816"
OWN = INDEX + "/pypi/python-own"
key, other = (rsa.generate_private_key(65537, 2048) for _ in range(2))
KID = secrets.token_hex(4)
PUBLIC = {"keys": [{**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key())), "kid": KID, "alg": "RS256", "use": "sig"}]}


class Keys(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(PUBLIC).encode())

    def log_message(self, *_):
        pass


threading.Thread(target=http.server.HTTPServer(("127.0.0.1", 9000), Keys).serve_forever, daemon=True).start()


def token(signer=key, minutes=5, **claims):
    body = {"iss": "https://issuer.test", "aud": "packages-test", "exp": int(time.time()) + minutes * 60, "sub": "test",
            "ref": "refs/heads/main", "repository_owner_id": "999", "repository_id": "111", "event_name": "push", **claims}
    return jwt.encode(body, signer, "RS256", headers={"kid": KID})


def send(url, secret=None, data=None, kind=None, method=None, user="__token__"):
    headers = {"Content-Type": kind} if kind else {}
    if secret:
        headers["Authorization"] = "Basic " + base64.b64encode(f"{user}:{secret}".encode()).decode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers, method=method), timeout=30) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except OSError:
        return 0, b""


sent = []  # The checksum of every file that was sent, in order.


def publish(version, secret, user="__token__"):
    file, info, edge = io.BytesIO(), f"pf_demo-{version}.dist-info", uuid.uuid4().hex
    with zipfile.ZipFile(file, "w") as wheel:
        wheel.writestr("pf_demo.py", f"x = {len(sent)}\n")
        wheel.writestr(f"{info}/METADATA", f"Metadata-Version: 2.1\nName: pf-demo\nVersion: {version}\n")
        wheel.writestr(f"{info}/WHEEL", "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        wheel.writestr(f"{info}/RECORD", "")
    raw = file.getvalue()
    sent.append(hashlib.sha256(raw).hexdigest())
    fields = {":action": "file_upload", "protocol_version": "1", "name": "pf-demo", "version": version, "filetype": "bdist_wheel",
              "pyversion": "py3", "metadata_version": "2.1", "sha256_digest": hashlib.sha256(raw).hexdigest()}
    body = "".join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in fields.items())
    body += f'--{edge}\r\nContent-Disposition: form-data; name="content"; filename="pf_demo-{version}-py3-none-any.whl"\r\nContent-Type: application/octet-stream\r\n\r\n'
    return send(OWN + "/legacy/", secret, body.encode() + raw + f"\r\n--{edge}--\r\n".encode(), f"multipart/form-data; boundary={edge}", user=user)[0]


def listed(version):
    """The address of this version's file, once the list has it."""
    for _ in range(60):
        found = re.search(rb'href="([^"#]*pf_demo-' + version.encode() + rb'-py3[^"#]*)', send(OWN + "/simple/pf-demo/")[1])
        if found:
            return found[1].decode()
        time.sleep(0.5)
    return ""


wrong = 0


def check(what, got, want):
    global wrong
    wrong += got not in want
    print("ok   " if got in want else "FAIL ", what, got)


for url in (INDEX + "/pulp/api/v3/status/", FILES + "/pulp/content/"):
    for _ in range(60):
        if send(url)[0] == 200:
            break
        time.sleep(1)
    else:
        sys.exit(f"{url} did not start")

REFUSED, turn = (401, 403), sys.argv[1]


def closed():
    """Every page that a job does not need, for a job that may only download and for one that may publish."""
    own = get_url(PythonRepository.objects.get(name="python-own"))
    empty = json.dumps({}).encode()
    for who, secret in (("a job that may download", token(repository_id="222")), ("a job that may publish", token())):
        for page, data, method in (
            ("/pulp/api/v3/tasks/purge/", empty, "POST"), ("/pulp/api/v3/tasks/", None, "GET"), ("/pulp/api/v3/content/python/packages/", empty, "POST"),
            ("/pulp/api/v3/remotes/python/python/", empty, "POST"), (own + "modify/", empty, "POST"), (own, empty, "PATCH"), (own, None, "DELETE"),
            ("/pypi/python-own/", None, "GET"), ("/pypi/python-own/pypi/pf-demo/json/", None, "GET"), ("/pypi/python-own/rss/packages.xml", None, "GET"),
            ("/pypi/python-own/yank/", empty, "POST"), ("/auth/login/", None, "GET"), ("//pulp/api/v3/tasks/", None, "GET"),
        ):
            got = send(INDEX + page, secret, data, "application/json" if data else None, method)[0]
            check(f"closed to {who}: {method} {page}", got, (404,))


if turn == "again":
    check("the package from before the crash is still there", send(listed("1.0") or FILES, token())[0], (200,))
    check("the keys are the same, and a new version can be published", publish("2.0", token()), (200, 202))
    check("the new version is in the list", bool(listed("2.0")), (True,))
    closed()
    sys.exit(wrong)

check("the named repository can publish", publish("1.0", token()), (200, 202))
check("not without a token", publish("1.1", None), REFUSED)
check("not from another repository", publish("1.1", token(repository_id="222")), REFUSED)
check("not from another branch", publish("1.1", token(ref="refs/heads/x")), REFUSED)
check("not from a pull request, also when it runs on main", publish("1.1", token(event_name="pull_request_target")), REFUSED)
check("not with a token for another environment", publish("1.1", token(aud="packages-other")), REFUSED)
check("not with an old token", publish("1.1", token(minutes=-5)), REFUSED)
check("not with a token that someone else signed", publish("1.1", token(signer=other)), REFUSED)
file = listed("1.0")
check("the package is in the list, at the address of the files", file.startswith(FILES), (True,))
check("the organization's other jobs can download it", send(file, token(repository_id="222"))[0], (200,))
check("nobody can without a token", send(file)[0], REFUSED)
check("another organization cannot", send(file, token(repository_owner_id="1", repository_id="222"))[0], REFUSED)
check("nor its description", send(file + ".metadata")[0], REFUSED)
check("a published file cannot be replaced", publish("1.0", token()), (400,))
# The second one arrives before the first is in the list, so only the list's own rule can refuse it.
first, second = publish("1.5", token()), publish("1.5", token())
address = listed("1.5")
time.sleep(4)
check("not even by two uploads at once: the second was", second, (202,))
check("and the first one stays", hashlib.sha256(send(address, token())[1]).hexdigest() == sent[-2], (True,))
closed()
person = get_user_model().objects.create_superuser("person", password="password")
check("not with a password, even of an administrator", publish("1.1", "password", "person"), REFUSED)
person.delete()
check("the publisher's role holds one right", list(Role.objects.get(name="publisher").permissions.values_list("codename", flat=True)), (["modify_pythonrepository"],))
sys.exit(wrong)
