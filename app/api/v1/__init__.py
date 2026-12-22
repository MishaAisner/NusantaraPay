from fastapi import APIRouter

from app.api.v1 import banks, currencies, health, links, liquidity, nodes, pools, quotes, terms

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(banks.router)
api_router.include_router(currencies.router)
api_router.include_router(nodes.router)
api_router.include_router(links.router)
api_router.include_router(terms.router)
api_router.include_router(quotes.router)
api_router.include_router(pools.router)
api_router.include_router(liquidity.router)
