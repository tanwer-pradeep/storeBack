"""API models. JSON is camelCase (matches the existing frontend data shape)."""
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# ---------- catalog ----------
class Color(CamelModel):
    name: str
    hex: Optional[str] = None


class Product(CamelModel):
    id: str
    title: str
    category: str
    vibe: Optional[str] = None
    price: int
    original_price: Optional[int] = None
    discount_percent: int = 0
    badge: Optional[str] = None
    badge_type: Optional[str] = None
    is_new: bool = False
    on_sale: bool = False
    plus_size: bool = False
    flash_deal: bool = False
    in_stock: bool = True
    images: List[str]
    colors: List[Color] = []
    sizes: List[str]
    fabric: Optional[str] = None
    fit_notes: Optional[str] = None
    styling_tip: Optional[str] = None
    description: Optional[str] = None
    size_chart_url: Optional[str] = None


class ProductList(CamelModel):
    items: List[Product]
    total: int
    page: int
    page_size: int


class CategoryOut(CamelModel):
    name: str
    count: int
    image: Optional[str] = None


class SizeChartRow(CamelModel):
    size: str
    shoulder: str
    bust: str
    waist: str
    hip: str


class FlashSale(CamelModel):
    ends_at: str
    seconds_left: int
    products: List[Product]


class StoreConfig(CamelModel):
    currency: str
    free_shipping_threshold: int
    shipping_fee: int
    max_qty_per_line: int
    sizes: List[str]
    promo_messages: List[str]


# ---------- cart ----------
class ProductSummary(CamelModel):
    id: str
    title: str
    category: str
    price: int
    original_price: Optional[int] = None
    image: Optional[str] = None
    size_chart_url: Optional[str] = None


class CartLine(CamelModel):
    id: int
    product: ProductSummary
    size: str
    color: str
    quantity: int
    line_total: int


class CartOut(CamelModel):
    items: List[CartLine]
    item_count: int
    subtotal: int
    promo_code: Optional[str] = None
    discount: int
    shipping: int
    total: int
    free_shipping_threshold: int
    amount_for_free_shipping: int


class CartItemIn(CamelModel):
    product_id: str
    size: str
    color: Optional[str] = None
    quantity: int = Field(1, ge=1, le=10)


class CartQtyIn(CamelModel):
    quantity: int = Field(..., ge=0, le=10)


class PromoIn(CamelModel):
    code: str = Field(..., min_length=1, max_length=40)


class PromoCheckIn(CamelModel):
    code: str = Field(..., min_length=1, max_length=40)
    subtotal: int = Field(0, ge=0)


class PromoOut(CamelModel):
    code: str
    valid: bool
    label: Optional[str] = None
    discount: int = 0
    message: str


# ---------- wishlist ----------
class WishlistOut(CamelModel):
    product_ids: List[str]
    items: List[Product]


class WishlistToggleOut(CamelModel):
    product_id: str
    saved: bool


# ---------- orders ----------
class CustomerIn(CamelModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(..., pattern=r"^\+?[0-9]{10,13}$")
    address_line1: str = Field(..., min_length=3, max_length=200)
    address_line2: Optional[str] = Field(None, max_length=200)
    city: str = Field(..., min_length=2, max_length=80)
    state: str = Field(..., min_length=2, max_length=80)
    pincode: str = Field(..., pattern=r"^[0-9]{6}$")


class CheckoutIn(CamelModel):
    customer: CustomerIn
    payment_method: str = Field("COD", pattern="^COD$")


class OrderItem(CamelModel):
    product_id: str
    title: str
    image: Optional[str] = None
    size: str
    color: str
    quantity: int
    unit_price: int
    line_total: int


class OrderOut(CamelModel):
    id: str
    status: str
    items: List[OrderItem]
    subtotal: int
    discount: int
    shipping: int
    total: int
    promo_code: Optional[str] = None
    payment_method: str
    customer: CustomerIn
    created_at: str


# ---------- newsletter ----------
class NewsletterIn(CamelModel):
    email: EmailStr


class NewsletterOut(CamelModel):
    message: str
    promo_code: str
