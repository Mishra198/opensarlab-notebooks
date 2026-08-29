"""Shared singletons wired at server startup."""

from .catalog import Catalog
from .credentials import CredentialStore
from .jobs import jobs  # re-export
from .registry import registry  # re-export

catalog: Catalog | None = None
credentials: CredentialStore | None = None


def init() -> None:
    global catalog, credentials
    registry.discover()
    catalog = Catalog()
    credentials = CredentialStore()
