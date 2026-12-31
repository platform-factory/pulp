# Pulp's settings. Every process reads this file.
import json
import os

HOST = os.environ["PACKAGES_HOST"]
GITHUB = json.loads(os.environ["PACKAGES_GITHUB"])

# Both keys are made on the disk at the first start. See keys.sh.
SECRET_KEY = open("/data/keys/secret").read().strip()
DB_ENCRYPTION_KEY = "/data/keys/fernet"
# The database runs in the same pod and listens to nothing outside it.
DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", "NAME": "pulp", "USER": "pulp", "HOST": "127.0.0.1", "PORT": "5432"}}
CACHE_ENABLED = False
TELEMETRY = False

CONTENT_ORIGIN = f"http://{HOST}:24816"
PYPI_API_HOSTNAME = f"http://{HOST}:24817"
MEDIA_ROOT = "/data/media"
WORKING_DIRECTORY = "/data/tmp"
FILE_UPLOAD_TEMP_DIR = "/data/tmp"
STATIC_ROOT = "/tmp/static"

# The only way to sign in is the short-lived token that GitHub gives a job. There are no users and no passwords.
REST_FRAMEWORK__DEFAULT_AUTHENTICATION_CLASSES = ["pulpcore.app.workload_identity.authentication.WorkloadIdentityAuthentication"]
AUTHENTICATION_BACKENDS = [
    "pulpcore.backends.ObjectRolePermissionBackend",
    "pulpcore.app.workload_identity.backend.WorkloadIdentityBackend",
]
READ = {"role": "core.rbaccontentguard_downloader", "scope": {"type": "object", "name": "own-files"}}
PUBLISH = {"role": "python.pythonrepository_owner", "scope": {"type": "object", "name": "python-own"}}
WORKLOAD_IDENTITY = {"providers": {"github": {
    "issuer": GITHUB["issuer"],
    "jwks_url": GITHUB["keys"],
    "audience": "packages",
    "rules": [
        # Any job of our organization may download private packages.
        {"match": {"repository_owner_id": GITHUB["organization"]}, "grants": [READ]},
        # Only a named repository may publish, and only from its main branch.
        *({"match": {"repository_id": number, "ref": "refs/heads/main"}, "grants": [PUBLISH]} for number in GITHUB["publishers"]),
    ],
}}}
