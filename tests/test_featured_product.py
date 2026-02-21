from decimal import Decimal

from app.schemas.product import ProductCreate, ProductUpdate


def test_is_featured_default_false():
    product = ProductCreate(
        sku="TEST-SKU",
        name="Test Product",
        slug="test-product",
        price=Decimal("100.00"),
    )
    assert product.is_featured is False


def test_is_featured_set_true():
    product = ProductCreate(
        sku="TEST-SKU2",
        name="Test Product 2",
        slug="test-product-2",
        price=Decimal("150.00"),
        is_featured=True,
    )
    assert product.is_featured is True


def test_product_update_feature_flag():
    update = ProductUpdate(is_featured=True)
    assert update.is_featured is True
