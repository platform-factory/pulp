# Make the folders and Pulp's two keys, once. The keys stay on the disk, and nobody ever sees them.
set -eu
umask 077
mkdir -p /data/keys /data/media /data/tmp
[ -s /data/keys/secret ] || python -c 'import secrets; print(secrets.token_urlsafe(48))' > /data/keys/secret
[ -s /data/keys/fernet ] || python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())' > /data/keys/fernet
