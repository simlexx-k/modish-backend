"""
Seed demo categories and products for Modish Mix backend.
Safe to run multiple times (idempotent on skus/slugs).
Usage (from repo root):
  docker compose -f backend/docker-compose.yml exec app python scripts/seed_demo_data.py
"""

import asyncio
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import AsyncSessionLocal
from app.models.product import Category, Product, InventoryStatus
from app.models.product_media import ProductMedia, MediaType, ImageFormat, MediaStatus


CATEGORIES = [
    {"name": "Sneakers", "slug": "sneakers", "description": "Lifestyle and running shoes"},
    {"name": "Jackets", "slug": "jackets", "description": "Outerwear for all seasons"},
    {"name": "Accessories", "slug": "accessories", "description": "Belts, caps, and more"},
    {"name": "Shirts", "slug": "shirts", "description": "Casual and formal shirts"},
    {"name": "Pants", "slug": "pants", "description": "Jeans and chinos"},
    {"name": "Watches", "slug": "watches", "description": "Analog and digital watches"},
    {"name": "Bags", "slug": "bags", "description": "Backpacks and totes"},
    {"name": "Hoodies", "slug": "hoodies", "description": "Cozy hoodies for everyday wear"},
]

PRODUCTS = [
    {
        "sku": "SNK-001",
        "name": "Air Runner",
        "slug": "air-runner",
        "description": "Breathable running sneakers for daily miles",
        "price": Decimal("7499.00"),
        "currency": "KES",
        "category": "sneakers",
        "brand": "Modish",
        "stock_quantity": 50,
        "is_featured": True,
    },
    {
        "sku": "SNK-002",
        "name": "Urban Street",
        "slug": "urban-street",
        "description": "Casual sneakers with cushioned sole",
        "price": Decimal("6699.00"),
        "currency": "KES",
        "category": "sneakers",
        "brand": "Modish",
        "stock_quantity": 35,
    },
    {
        "sku": "JKT-001",
        "name": "All-Weather Parka",
        "slug": "all-weather-parka",
        "description": "Water-resistant parka with adjustable hood",
        "price": Decimal("11999.00"),
        "currency": "KES",
        "category": "jackets",
        "brand": "NorthPeak",
        "stock_quantity": 20,
        "is_featured": True,
    },
    {
        "sku": "JKT-002",
        "name": "Light Puffer",
        "slug": "light-puffer",
        "description": "Lightweight puffer jacket with warm fill",
        "price": Decimal("9999.00"),
        "currency": "KES",
        "category": "jackets",
        "brand": "NorthPeak",
        "stock_quantity": 28,
    },
    {
        "sku": "ACC-001",
        "name": "Classic Belt",
        "slug": "classic-belt",
        "description": "Genuine leather belt with metal buckle",
        "price": Decimal("1999.00"),
        "currency": "KES",
        "category": "accessories",
        "brand": "Heritage",
        "stock_quantity": 100,
    },
    {
        "sku": "ACC-002",
        "name": "Sport Cap",
        "slug": "sport-cap",
        "description": "Adjustable cap with breathable fabric",
        "price": Decimal("1499.00"),
        "currency": "KES",
        "category": "accessories",
        "brand": "Heritage",
        "stock_quantity": 80,
    },
    # More sneakers
    {
        "sku": "SNK-003",
        "name": "Trail Pro",
        "slug": "trail-pro",
        "description": "Durable trail-running shoes with grip",
        "price": Decimal("8999.00"),
        "currency": "KES",
        "category": "sneakers",
        "brand": "WildStep",
        "stock_quantity": 22,
    },
    {
        "sku": "SNK-004",
        "name": "Court Master",
        "slug": "court-master",
        "description": "Tennis-inspired lifestyle sneakers",
        "price": Decimal("7199.00"),
        "currency": "KES",
        "category": "sneakers",
        "brand": "Ace",
        "stock_quantity": 40,
        "is_featured": True,
    },
    # Shirts
    {
        "sku": "SHI-001",
        "name": "Oxford Classic",
        "slug": "oxford-classic",
        "description": "Button-down oxford shirt",
        "price": Decimal("3499.00"),
        "currency": "KES",
        "category": "shirts",
        "brand": "CottonCo",
        "stock_quantity": 60,
    },
    {
        "sku": "SHI-002",
        "name": "Linen Breeze",
        "slug": "linen-breeze",
        "description": "Light linen shirt for warm days",
        "price": Decimal("4299.00"),
        "currency": "KES",
        "category": "shirts",
        "brand": "CottonCo",
        "stock_quantity": 35,
    },
    {
        "sku": "SHI-003",
        "name": "Plaid Weekend",
        "slug": "plaid-weekend",
        "description": "Soft plaid casual shirt",
        "price": Decimal("2999.00"),
        "currency": "KES",
        "category": "shirts",
        "brand": "FieldWear",
        "stock_quantity": 42,
    },
    {
        "sku": "SHI-004",
        "name": "Chambray Light",
        "slug": "chambray-light",
        "description": "Chambray shirt with washed look",
        "price": Decimal("3199.00"),
        "currency": "KES",
        "category": "shirts",
        "brand": "FieldWear",
        "stock_quantity": 38,
        "is_featured": True,
    },
    # Pants
    {
        "sku": "PNT-001",
        "name": "Indigo Slim Jeans",
        "slug": "indigo-slim-jeans",
        "description": "Stretch denim slim fit jeans",
        "price": Decimal("5599.00"),
        "currency": "KES",
        "category": "pants",
        "brand": "DenimWorks",
        "stock_quantity": 55,
    },
    {
        "sku": "PNT-002",
        "name": "Khaki Chino",
        "slug": "khaki-chino",
        "description": "Classic chino pants",
        "price": Decimal("4999.00"),
        "currency": "KES",
        "category": "pants",
        "brand": "DenimWorks",
        "stock_quantity": 47,
    },
    {
        "sku": "PNT-003",
        "name": "Black Tapered Jeans",
        "slug": "black-tapered-jeans",
        "description": "Tapered black denim",
        "price": Decimal("5799.00"),
        "currency": "KES",
        "category": "pants",
        "brand": "DenimWorks",
        "stock_quantity": 33,
    },
    {
        "sku": "PNT-004",
        "name": "Olive Cargo",
        "slug": "olive-cargo",
        "description": "Cargo pants with utility pockets",
        "price": Decimal("5399.00"),
        "currency": "KES",
        "category": "pants",
        "brand": "TrailWear",
        "stock_quantity": 29,
    },
    # Watches
    {
        "sku": "WTC-001",
        "name": "Metro Analog",
        "slug": "metro-analog",
        "description": "Minimal analog watch",
        "price": Decimal("8999.00"),
        "currency": "KES",
        "category": "watches",
        "brand": "Timekeep",
        "stock_quantity": 20,
    },
    {
        "sku": "WTC-002",
        "name": "Sport Digital",
        "slug": "sport-digital",
        "description": "Rugged digital watch",
        "price": Decimal("7699.00"),
        "currency": "KES",
        "category": "watches",
        "brand": "Timekeep",
        "stock_quantity": 24,
        "is_featured": True,
    },
    {
        "sku": "WTC-003",
        "name": "Steel Chrono",
        "slug": "steel-chrono",
        "description": "Chronograph watch with steel band",
        "price": Decimal("12999.00"),
        "currency": "KES",
        "category": "watches",
        "brand": "Crown",
        "stock_quantity": 12,
    },
    # Bags
    {
        "sku": "BAG-001",
        "name": "City Backpack",
        "slug": "city-backpack",
        "description": "Everyday backpack with laptop sleeve",
        "price": Decimal("5999.00"),
        "currency": "KES",
        "category": "bags",
        "brand": "CarryAll",
        "stock_quantity": 48,
    },
    {
        "sku": "BAG-002",
        "name": "Weekend Duffel",
        "slug": "weekend-duffel",
        "description": "Spacious duffel for short trips",
        "price": Decimal("7499.00"),
        "currency": "KES",
        "category": "bags",
        "brand": "CarryAll",
        "stock_quantity": 26,
    },
    {
        "sku": "BAG-003",
        "name": "Canvas Tote",
        "slug": "canvas-tote",
        "description": "Sturdy canvas tote bag",
        "price": Decimal("2499.00"),
        "currency": "KES",
        "category": "bags",
        "brand": "CarryAll",
        "stock_quantity": 70,
    },
    # Hoodies
    {
        "sku": "HDY-001",
        "name": "Fleece Hoodie",
        "slug": "fleece-hoodie",
        "description": "Warm fleece-lined hoodie",
        "price": Decimal("4599.00"),
        "currency": "KES",
        "category": "hoodies",
        "brand": "ComfortWear",
        "stock_quantity": 52,
    },
    {
        "sku": "HDY-002",
        "name": "Zip Hoodie",
        "slug": "zip-hoodie",
        "description": "Full-zip cotton hoodie",
        "price": Decimal("4899.00"),
        "currency": "KES",
        "category": "hoodies",
        "brand": "ComfortWear",
        "stock_quantity": 44,
    },
]


async def get_or_create_category(session: AsyncSession, name: str, slug: str, description: str) -> Category:
    result = await session.execute(select(Category).where(Category.slug == slug))
    cat = result.scalar_one_or_none()
    if cat:
        return cat
    cat = Category(name=name, slug=slug, description=description)
    session.add(cat)
    await session.flush()
    return cat


async def get_or_create_product(
    session: AsyncSession,
    *,
    sku: str,
    name: str,
    slug: str,
    description: str,
    price: Decimal,
    currency: str,
    category: Category | None,
    brand: str | None = None,
    stock_quantity: int = 0,
    is_featured: bool = False,
) -> Product:
    result = await session.execute(select(Product).where(Product.sku == sku))
    prod = result.scalar_one_or_none()
    if prod:
        return prod
    prod = Product(
        sku=sku,
        name=name,
        slug=slug,
        description=description,
        price=price,
        currency=currency,
        category_id=category.id if category else None,
        brand=brand,
        stock_quantity=stock_quantity,
        is_featured=is_featured,
        inventory_status=InventoryStatus.IN_STOCK,
        is_active=True,
    )
    session.add(prod)
    await session.flush()
    return prod


async def main():
    async with AsyncSessionLocal() as session:
        # Seed categories
        slug_to_cat: dict[str, Category] = {}
        for c in CATEGORIES:
            cat = await get_or_create_category(session, c["name"], c["slug"], c.get("description", ""))
            slug_to_cat[c["slug"]] = cat

        # Seed products
        for p in PRODUCTS:
            cat = slug_to_cat.get(p["category"]) if p.get("category") else None
            await get_or_create_product(
                session,
                sku=p["sku"],
                name=p["name"],
                slug=p["slug"],
                description=p.get("description", ""),
                price=p["price"],
                currency=p.get("currency", "KES"),
                category=cat,
                brand=p.get("brand"),
                stock_quantity=p.get("stock_quantity", 0),
                is_featured=p.get("is_featured", False),
            )

        await session.commit()
        
        # Seed media (simple demo images from Unsplash placeholders)
        url_map = {
            "SNK-001": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?q=80&w=1200&auto=format&fit=crop",
            "SNK-002": "https://images.unsplash.com/photo-1528701800489-20be3c1b1e9b?q=80&w=1200&auto=format&fit=crop",
            "JKT-001": "https://images.unsplash.com/photo-1520975954732-35dd222996f2?q=80&w=1200&auto=format&fit=crop",
            "JKT-002": "https://images.unsplash.com/photo-1548883354-94bcfe321cce?q=80&w=1200&auto=format&fit=crop",
            "ACC-001": "https://images.unsplash.com/photo-1604176354204-926873782f16?q=80&w=1200&auto=format&fit=crop",
            "ACC-002": "https://images.unsplash.com/photo-1515378791036-0648a3ef77b2?q=80&w=1200&auto=format&fit=crop",
            "SNK-003": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?q=80&w=1200&auto=format&fit=crop",
            "SNK-004": "https://images.unsplash.com/photo-1528701800489-20be3c1b1e9b?q=80&w=1200&auto=format&fit=crop",
            "SHI-001": "https://images.unsplash.com/photo-1520975954732-35dd222996f2?q=80&w=1200&auto=format&fit=crop",
            "SHI-002": "https://images.unsplash.com/photo-1548883354-94bcfe321cce?q=80&w=1200&auto=format&fit=crop",
            "SHI-003": "https://images.unsplash.com/photo-1548883354-94bcfe321cce?q=80&w=1200&auto=format&fit=crop",
            "SHI-004": "https://images.unsplash.com/photo-1520975954732-35dd222996f2?q=80&w=1200&auto=format&fit=crop",
            "PNT-001": "https://images.unsplash.com/photo-1515378791036-0648a3ef77b2?q=80&w=1200&auto=format&fit=crop",
            "PNT-002": "https://images.unsplash.com/photo-1515378791036-0648a3ef77b2?q=80&w=1200&auto=format&fit=crop",
            "PNT-003": "https://images.unsplash.com/photo-1515378791036-0648a3ef77b2?q=80&w=1200&auto=format&fit=crop",
            "PNT-004": "https://images.unsplash.com/photo-1515378791036-0648a3ef77b2?q=80&w=1200&auto=format&fit=crop",
            "WTC-001": "https://images.unsplash.com/photo-1516116216624-53e697fedbea?q=80&w=1200&auto=format&fit=crop",
            "WTC-002": "https://images.unsplash.com/photo-1516116216624-53e697fedbea?q=80&w=1200&auto=format&fit=crop",
            "WTC-003": "https://images.unsplash.com/photo-1516116216624-53e697fedbea?q=80&w=1200&auto=format&fit=crop",
            "BAG-001": "https://images.unsplash.com/photo-1545670723-196ed0954981?q=80&w=1200&auto=format&fit=crop",
            "BAG-002": "https://images.unsplash.com/photo-1545670723-196ed0954981?q=80&w=1200&auto=format&fit=crop",
            "BAG-003": "https://images.unsplash.com/photo-1545670723-196ed0954981?q=80&w=1200&auto=format&fit=crop",
            "HDY-001": "https://images.unsplash.com/photo-1520975954732-35dd222996f2?q=80&w=1200&auto=format&fit=crop",
            "HDY-002": "https://images.unsplash.com/photo-1548883354-94bcfe321cce?q=80&w=1200&auto=format&fit=crop",
        }
        # Load products again to get IDs
        for sku, url in url_map.items():
            result = await session.execute(select(Product).where(Product.sku == sku))
            prod = result.scalar_one_or_none()
            if not prod:
                continue
            # Check if media exists
            existing = await session.execute(select(ProductMedia).where(ProductMedia.product_id == prod.id))
            if existing.scalars().first():
                continue
            # Pick URL from map or use a generic fallback
            url = url_map.get(sku) or "https://images.unsplash.com/photo-1512436991641-6745cdb1723f?q=80&w=1200&auto=format&fit=crop"
            media = ProductMedia(
                product_id=prod.id,
                media_type=MediaType.IMAGE,
                original_filename=f"{sku}.jpg",
                stored_filename=f"{sku.lower()}_demo.jpg",
                file_extension="jpg",
                mime_type="image/jpeg",
                file_size=12345,
                image_format=ImageFormat.JPEG,
                is_primary=True,
                alt_text=prod.name,
                caption=prod.description,
                status=MediaStatus.ACTIVE,
                storage_path=url,  # Using remote URL directly for demo
                storage_provider="remote",
                sort_order=0,
                is_active=True,
            )
            session.add(media)
        
        await session.commit()
        print("Seeded demo categories and products ✔")


if __name__ == "__main__":
    asyncio.run(main())
