# Pulp

[Pulp](https://pulpproject.org/) is a package server. It keeps copies of the public Python packages that builds download, and it stores private packages. It runs in the platform's shared environments, for jobs on the platform's [own GitHub runners](https://github.com/platform-factory/platform-config/tree/main/fleet/runners) only.

This repository builds the image. The [`fleet/packages`](https://github.com/platform-factory/platform-config/tree/main/fleet/packages) chart in `platform-config` runs it, and its README explains how a job uses it.

The following diagram shows how packages move through Pulp:

```text
pypi.org ──> python-proxy ──┐
                            ├──> a runner job
named repositories ──> python-own ──┘
```

The following points explain how Pulp handles packages:

- **`python-proxy` copies public packages.** Pulp fetches a file from pypi.org the first time that a job asks for it. If pypi.org doesn't answer, Pulp serves the copies that it has, but each package takes a few seconds longer.
- **`python-own` holds private packages.** Only the repositories that the platform names can publish, and only from their `main` branch. They can add files, and nothing else.
- **Nobody has a password.** A job signs in with the short-lived token that GitHub gives it. Pulp has no users.
- **Pulp answers only the pages that jobs need**: the lists and the upload. [`config/python/pages.py`](config/python/pages.py) closes the rest.
- **The lists come from Git.** Pulp makes them at every start, from [`config/setup.py`](config/setup.py).

## Repository contents

The following table describes the files and folders in this repository:

| Path | Description |
| --- | --- |
| [`Dockerfile`](Dockerfile) | Pulp's core and its Python part, on a small Alpine image. |
| [`requirements.in`](requirements.in) | The two versions that we choose. |
| [`requirements.txt`](requirements.txt) | Every package that those two need, each with its checksums. A tool writes this file. |
| [`config/`](config/) | Pulp's settings, its package lists, and the script for the daily snapshot. |
| [`tests/`](tests/) | The checks. `bash tests/check.sh` builds and tests the image, and needs Docker. `python3 tests/age.py` checks whether Pulp is too old. |

## Release an image

A merge to `main` builds the image, scans it, tests it, and uploads it. The run's summary shows the image's tag. No environment runs the image until `platform-config` names it.

To release an image, follow the steps in [Upgrade the package server](https://github.com/platform-factory/platform-config/tree/main/fleet/packages#upgrade-the-package-server).

## Upgrade Pulp

To move to another version of Pulp, do the following:

1. Read the [release notes for Pulp's core](https://pulpproject.org/pulpcore/changes/) and for its [Python part](https://pulpproject.org/pulp_python/changes/).
2. In `requirements.in`, change the versions.
3. Write the full list again:

   ```bash
   uv pip compile --universal --python-version 3.13 --generate-hashes \
     --no-annotate --no-header requirements.in -o requirements.txt
   ```

4. Run `bash tests/check.sh`, and open a pull request.

An upgrade can change the database, and Pulp has no way to change it back. To return to an earlier version after that, restore a snapshot.
