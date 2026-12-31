# Work on pulp

When you work in this repository, do the following:

1. Read [`README.md`](README.md).
2. Run `bash tests/check.sh`.
3. Report any checks that couldn't run.

This repository holds our image and settings for Pulp, not Pulp itself. The `platform-config` repository, not this one, decides who can connect, who can publish, and which image runs.

Never add a user or a password. Don't edit `requirements.txt` by hand. Keep credentials out of Git, and leave the clusters and cloud accounts untouched.
