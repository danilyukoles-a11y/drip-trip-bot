"""Inline keyboards: категорії, товари, кошик."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from vape_bot.config.settings import PRODUCTS_PER_PAGE
from vape_bot.services.category_tree import ROOT_ID
from vape_bot.services.poster import poster_cache


def stocked_children(category_id: int) -> list[int]:
    """Підкатегорії, в гілці яких є товар у наявності (порядок з Poster)."""
    return [
        child for child in poster_cache.categories.children(category_id)
        if poster_cache.branch_in_stock(child)
    ]


def category_callback(category_id: int) -> str:
    """callback_data, що відкриває категорію (ROOT_ID — головне меню)."""
    if category_id == ROOT_ID:
        return "back_categories"
    is_root = poster_cache.categories.parent(category_id) == ROOT_ID
    return f"{'root' if is_root else 'sub'}_{category_id}"


def _category_button(category_id: int) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=poster_cache.categories.name(category_id),
        callback_data=category_callback(category_id),
    )


def categories_kb() -> InlineKeyboardMarkup:
    """Кореневі категорії — тільки з товарами в наявності.

    Якщо кеш застарів, запускає фонове оновлення: меню будується зі старої копії.
    """
    poster_cache.ensure_cache()
    return InlineKeyboardMarkup(
        inline_keyboard=[[_category_button(c)] for c in stocked_children(ROOT_ID)]
    )


def category_kb(category_id: int) -> InlineKeyboardMarkup | None:
    """Екран категорії з підкатегоріями. None — показувати одразу товари.

    "🗂 Інше" — товари, прив'язані в Poster прямо до цієї категорії.
    """
    children = stocked_children(category_id)
    if not children:
        return None
    buttons = [[_category_button(c)] for c in children]
    if poster_cache.has_in_stock(category_id):
        buttons.append([InlineKeyboardButton(text="🗂 Інше", callback_data=f"other_{category_id}")])
    parent_id = poster_cache.categories.parent(category_id)
    back_text = "⬅️ Назад до категорій" if parent_id == ROOT_ID else "⬅️ Назад"
    buttons.append([InlineKeyboardButton(text=back_text, callback_data=category_callback(parent_id))])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def products_kb(products: list[dict], page: int, category_id: int, parent_callback: str) -> InlineKeyboardMarkup:
    """Список товарів з пагінацією та індикаторами наявності."""
    total = len(products)
    total_pages = max(1, (total + PRODUCTS_PER_PAGE - 1) // PRODUCTS_PER_PAGE)
    start = page * PRODUCTS_PER_PAGE
    end = start + PRODUCTS_PER_PAGE
    page_products = products[start:end]

    buttons = []
    for p in page_products:
        if p.get("has_modifications"):
            price_min = p.get("price_min", 0)
            price_max = p.get("price_max", 0)
            if price_min == price_max:
                price_str = f"{price_min:.0f} грн"
            else:
                price_str = f"від {price_min:.0f} до {price_max:.0f} грн"
            text = f"✅ {p['name']} — {price_str}"
        else:
            text = f"✅ {p['name']} — {p['price']:.0f} грн"
        buttons.append([InlineKeyboardButton(
            text=text, callback_data=f"prod_{p['id']}_{category_id}_{page}",
        )])

    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(
            text=f"⬅️ Стор. {page}/{total_pages}",
            callback_data=f"page_{category_id}_{page - 1}",
        ))
    if end < total:
        nav.append(InlineKeyboardButton(
            text=f"Стор. {page + 2}/{total_pages} ➡️",
            callback_data=f"page_{category_id}_{page + 1}",
        ))
    if nav:
        buttons.append(nav)

    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data=parent_callback)])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def modifications_kb(product_id: str, category_id: int, modifications: list[dict], page: int = 0) -> InlineKeyboardMarkup:
    """Список модифікацій товару для вибору."""
    buttons = []
    for m in modifications:
        text = f"✅ {m['name']} — {m['price']:.0f} грн"
        buttons.append([InlineKeyboardButton(
            text=text,
            callback_data=f"mod_{product_id}_{m['mod_id']}_{category_id}_{page}",
        )])
    buttons.append([InlineKeyboardButton(
        text="⬅️ Назад до списку",
        callback_data=f"page_{category_id}_{page}",
    )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def product_card_kb(product_id: str, category_id: int, page: int = 0) -> InlineKeyboardMarkup:
    """Кнопки картки товару."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛒 Додати в кошик", callback_data=f"addcart_{product_id}_{category_id}_{page}")],
        [InlineKeyboardButton(text="⬅️ Назад до списку", callback_data=f"page_{category_id}_{page}")],
    ])


def after_add_cart_kb(back_callback: str = "back_categories") -> InlineKeyboardMarkup:
    """Кнопки після додавання в кошик."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛒 Перейти до кошика", callback_data="go_cart")],
        [InlineKeyboardButton(text="🛍 Продовжити покупки", callback_data=back_callback)],
    ])


def cart_kb() -> InlineKeyboardMarkup:
    """Кнопки кошика."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Оформити замовлення", callback_data="checkout")],
        [InlineKeyboardButton(text="🧹 Очистити кошик", callback_data="clear_cart")],
    ])


def quick_order_kb() -> InlineKeyboardMarkup:
    """Кнопки швидкого замовлення (повторне)."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Використати ці дані", callback_data="quick_order")],
        [InlineKeyboardButton(text="📦 Ввести нові дані", callback_data="new_order")],
    ])
