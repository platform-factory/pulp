"""Ask Kubernetes for a snapshot of the disk, wait until it is usable, then delete all but the newest seven."""
import json
import os
import ssl
import time
import urllib.request

KEEP = 7
PLACE = "/var/run/secrets/kubernetes.io/serviceaccount"
URL = "https://kubernetes.default.svc/apis/snapshot.storage.k8s.io/v1/namespaces/platform-packages/volumesnapshots"
TRUST = ssl.create_default_context(cafile=f"{PLACE}/ca.crt")


def call(method, name="", body=None):
    headers = {"Authorization": "Bearer " + open(f"{PLACE}/token").read(), "Content-Type": "application/json"}
    request = urllib.request.Request(URL + name, method=method, headers=headers, data=json.dumps(body).encode() if body else None)
    with urllib.request.urlopen(request, timeout=30, context=TRUST) as answer:
        return json.load(answer)


def usable(snapshot):
    return snapshot.get("status", {}).get("readyToUse") is True


name = time.strftime("packages-%Y%m%d-%H%M%S", time.gmtime())
call("POST", body={
    "apiVersion": "snapshot.storage.k8s.io/v1", "kind": "VolumeSnapshot",
    "metadata": {"name": name, "labels": {"app.kubernetes.io/name": "packages"}},
    "spec": {"volumeSnapshotClassName": "packages", "source": {"persistentVolumeClaimName": os.environ["PACKAGES_DISK"]}},
})
for _ in range(60):
    if usable(call("GET", "/" + name)):
        break
    time.sleep(10)
else:
    raise SystemExit(f"{name} is not usable after 10 minutes. Nothing was deleted.")
print("made", name)

# One that a person made has no label, so it stays. The names sort by date. One that never became usable does not count as one of the seven.
found = call("GET", "?labelSelector=app.kubernetes.io/name=packages")["items"]
for snapshot in sorted(filter(usable, found), key=lambda item: item["metadata"]["name"])[:-KEEP]:
    call("DELETE", "/" + snapshot["metadata"]["name"])
    print("deleted", snapshot["metadata"]["name"])
