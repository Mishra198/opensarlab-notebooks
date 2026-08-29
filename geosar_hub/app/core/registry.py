"""Plugin registry.

Every capability of GeoSAR Hub is a plugin: data sources, storage backends,
processors, and analysis modules. A plugin is a Python module inside
app/plugins/<kind>/ that defines a module-level PLUGIN object. Deleting the
file removes the feature; the registry simply won't find it at startup.

A plugin that fails to import (e.g. an optional dependency is missing) is
recorded as unavailable with its error message instead of crashing the server,
so one broken plugin never takes the platform down.
"""

import importlib
import pkgutil
from dataclasses import dataclass, field


@dataclass
class CredentialRequirement:
    """A credential provider a plugin needs, rendered as a form in Settings."""

    provider: str          # e.g. "earthdata"
    title: str             # e.g. "NASA Earthdata Login"
    signup_url: str
    help_text: str
    fields: list[dict]     # [{"key","label","secret":bool}, ...]


@dataclass
class PluginInfo:
    id: str
    name: str
    kind: str              # datasource | storage | processor | analysis
    description: str
    phase: int = 1
    available: bool = True
    error: str | None = None
    credential_requirements: list[CredentialRequirement] = field(default_factory=list)
    instance: object | None = None


class PluginRegistry:
    KINDS = ("datasources", "storage", "processors", "analysis")

    def __init__(self):
        self._plugins: dict[str, PluginInfo] = {}

    def discover(self) -> None:
        self._plugins.clear()
        import app.plugins as plugins_pkg

        for kind in self.KINDS:
            try:
                kind_pkg = importlib.import_module(f"app.plugins.{kind}")
            except ModuleNotFoundError:
                continue
            for mod_info in pkgutil.iter_modules(kind_pkg.__path__):
                mod_name = f"app.plugins.{kind}.{mod_info.name}"
                try:
                    module = importlib.import_module(mod_name)
                    plugin = getattr(module, "PLUGIN", None)
                    if plugin is None:
                        continue
                    info = plugin.info()
                    info.instance = plugin
                    self._plugins[info.id] = info
                except Exception as exc:  # broken plugin: register as unavailable
                    self._plugins[mod_info.name] = PluginInfo(
                        id=mod_info.name,
                        name=mod_info.name,
                        kind=kind.rstrip("s"),
                        description="",
                        available=False,
                        error=f"{type(exc).__name__}: {exc}",
                    )

    def all(self) -> list[PluginInfo]:
        return sorted(self._plugins.values(), key=lambda p: (p.kind, p.id))

    def by_kind(self, kind: str) -> list[PluginInfo]:
        return [p for p in self.all() if p.kind == kind and p.available]

    def get(self, plugin_id: str) -> PluginInfo | None:
        return self._plugins.get(plugin_id)

    def credential_requirements(self) -> list[CredentialRequirement]:
        """Aggregate every credential the installed plugins need, deduplicated
        by provider — this drives the Settings page."""
        seen: dict[str, CredentialRequirement] = {}
        for p in self.all():
            for req in p.credential_requirements:
                seen.setdefault(req.provider, req)
        return list(seen.values())


registry = PluginRegistry()
