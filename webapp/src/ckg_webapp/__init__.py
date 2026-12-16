"""The CKG webapp: links the sources' databases and serves the API and the website.

- ``ckg_webapp.config``: ``Settings`` and ``load_settings`` read the
  config file that says where each store lives.
- ``ckg_webapp.stores``: ``Database``, one DuckDB connection with every
  configured DuckDB store attached read-only under its name.
- ``ckg_webapp.main``: ``create_app`` builds the FastAPI app; ``run``
  serves it.
- ``ckg_webapp.api``, ``.models``, ``.services``: routes, request and
  response models, and the work behind them, one module per area.
"""
