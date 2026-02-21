"""
Main API router for version 1 endpoints
"""

from fastapi import APIRouter
from app.api.v1.endpoints import (
    auth, users, products, orders, payments, currencies,
    reviews, notifications, wishlist, search, inventory, coupons,
    product_variants, product_media, analytics, health, personalization,
    ab_testing, tenants, cart
)

# Main API router
api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(tenants.router, prefix="/tenants", tags=["Tenants"])
api_router.include_router(products.router, prefix="/products", tags=["Products"])
api_router.include_router(orders.router, prefix="/orders", tags=["Orders"])
api_router.include_router(payments.router, prefix="/payments", tags=["Payments"])
api_router.include_router(currencies.router, prefix="/currencies", tags=["Currencies"])
api_router.include_router(reviews.router, prefix="/reviews", tags=["Reviews"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["Notifications"])
api_router.include_router(wishlist.router, prefix="/wishlist", tags=["Wishlist"])
api_router.include_router(search.router, prefix="/search", tags=["Search"])
api_router.include_router(inventory.router, prefix="/inventory", tags=["Inventory"])
api_router.include_router(coupons.router, prefix="/coupons", tags=["Coupons"])
api_router.include_router(cart.router, prefix="/cart", tags=["Cart"])
api_router.include_router(product_variants.router, prefix="/product-variants", tags=["Product Variants"])
api_router.include_router(product_media.router, prefix="/product-media", tags=["Product Media"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Analytics"])
api_router.include_router(health.router, prefix="/health", tags=["Health & Monitoring"])
api_router.include_router(personalization.router, prefix="/personalization", tags=["Personalization"])
api_router.include_router(ab_testing.router, prefix="/ab-testing", tags=["A/B Testing"])

# Admin API router
admin_router = APIRouter()

# Include admin endpoint routers
admin_router.include_router(users.admin_router, prefix="/users", tags=["Admin - Users"])
admin_router.include_router(tenants.router, prefix="/tenants", tags=["Admin - Tenants"])
admin_router.include_router(products.admin_router, prefix="/products", tags=["Admin - Products"])
admin_router.include_router(orders.admin_router, prefix="/orders", tags=["Admin - Orders"])
admin_router.include_router(payments.admin_router, prefix="/payments", tags=["Admin - Payments"])
admin_router.include_router(currencies.admin_router, prefix="/currencies", tags=["Admin - Currencies"])
admin_router.include_router(reviews.admin_router, prefix="/reviews", tags=["Admin - Reviews"])
admin_router.include_router(notifications.admin_router, prefix="/notifications", tags=["Admin - Notifications"])
admin_router.include_router(wishlist.admin_router, prefix="/wishlist", tags=["Admin - Wishlist"])
admin_router.include_router(search.admin_router, prefix="/search", tags=["Admin - Search"])
admin_router.include_router(inventory.admin_router, prefix="/inventory", tags=["Admin - Inventory"])
admin_router.include_router(coupons.admin_router, prefix="/coupons", tags=["Admin - Coupons"])
admin_router.include_router(product_variants.admin_router, prefix="/product-variants", tags=["Admin - Product Variants"])
admin_router.include_router(product_media.admin_router, prefix="/product-media", tags=["Admin - Product Media"])
