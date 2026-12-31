"""Make the package lists, at every start. Whatever is already right stays as it is."""
import django

django.setup()

from pulpcore.app.models import RBACContentGuard  # noqa: E402
from pulp_python.app.models import PythonDistribution, PythonRemote, PythonRepository  # noqa: E402


def make(kind, name, **settings):
    item, new = kind.objects.update_or_create(name=name, defaults=settings)
    print("made" if new else "kept", kind.__name__, name)
    return item


# When pypi.org does not answer, stop waiting soon and offer the copies we have. pip itself waits 15 seconds.
pypi = make(PythonRemote, "pypi", url="https://pypi.org/", policy="on_demand", connect_timeout=2, sock_connect_timeout=2,
            sock_read_timeout=10)
# Copies of public packages, fetched the first time that someone asks.
make(PythonDistribution, "python-proxy", base_path="python-proxy", remote=pypi, allow_uploads=False,
     repository=make(PythonRepository, "python-proxy"))
# Our own packages. The guard covers the files. The names in the list are readable by any runner job.
make(PythonDistribution, "python-own", base_path="python-own", remote=None, allow_uploads=True,
     repository=make(PythonRepository, "python-own"), content_guard=make(RBACContentGuard, "own-files"))
