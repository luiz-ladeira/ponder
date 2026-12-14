"""Single source of truth for product identity (name, version, links, contact).

Ponder is the application; PonderDB is its local DuckDB datastore. Keep these
values in one place so reports, the docs page, and the API all stay in sync.
"""

from __future__ import annotations

APP_NAME = "Ponder"
DB_NAME = "PonderDB"
APP_VERSION = "0.3.0.dev0"
GITHUB_URL = "https://github.com/luiz-ladeira/ponder"
CONTACT_EMAIL = "lcladeira@uliege.be"

# Convenience strings used across renderers.
APP_TAGLINE = "Causal relationship assessment helper for adverse outcome pathways"
APP_VERSIONED = f"{APP_NAME} v{APP_VERSION}"
