"""The only pages that Pulp answers on its index port. Pulp has many more, and some are open to anyone who signed in."""
import re

from django.http import HttpResponseNotFound

# "status" is for Kubernetes. pip and uv read "simple", and Twine uploads to "legacy".
OPEN = re.compile(r"/pulp/api/v3/status/|/pypi/python-(proxy|own)/(simple/([\w.-]+/?)?|legacy/)", re.ASCII)


class OnlyThesePages:
    def __init__(self, answer):
        self.answer = answer

    def __call__(self, request):
        # This runs before anything reads the request, so an upload to another page never reaches the disk.
        return self.answer(request) if OPEN.fullmatch(request.path_info) else HttpResponseNotFound()
