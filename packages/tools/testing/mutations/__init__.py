"""対象別に定義した変異ケースを集める。"""

from . import (
    architecture,
    backend,
    backend_routes,
    database,
    delivery,
    design,
    frontend,
    frontend_views,
    infra,
    services,
)
from ._case import Mutation as Mutation

CATALOGS = (
    architecture,
    backend,
    backend_routes,
    database,
    delivery,
    design,
    frontend,
    frontend_views,
    infra,
    services,
)
MUTATIONS = tuple(case for catalog in CATALOGS for case in catalog.MUTATIONS)
