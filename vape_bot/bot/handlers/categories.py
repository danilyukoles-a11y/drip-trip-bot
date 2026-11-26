"""Хендлер категорій: кореневі → підкатегорії → товари → картка товару."""

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from vape_bot.bot.keyboards.inline import (
    after_add_cart_kb,
    categories_kb,
    category_callback,
    category_kb,
    modifications_kb,
    product_card_kb,
    products_kb,
    stocked_children,
)
from vape_bot.config.settings import PRODUCTS_PER_PAGE
from vape_bot.database.cart import add_to_cart, get_cart_total
from vape_bot.database.users import get_or_create_user
from vape_bot.services.poster import poster_cache

router = Router()


def _breadcrumb(category_id: int, suffix: str = "") -> str:
    """Побудувати деревоподібний breadcrumb для категорії.

    Приклад: 📁 Pod-системи
             ╰── 📁 Vaporesso (Стор. 1/5):
    """
    path = poster_cache.categories.path(category_id)
    lines = [f"📁 {path[0]}"]
    for i, name in enumerate(path[1:], 1):
        indent = "    " * (i - 1)
        lines.append(f"{indent}╰── 📁 {name}")
    lines[-1] += suffix
    return "\n".join(lines)


def _product_breadcrumb(category_id: int, product_name: str) -> str:
    """Breadcrumb з назвою товару на кінці.

    Приклад: 📁 Pod-системи
             ╰── 📁 Vaporesso
                 ╰── Vaporesso Xros 5 Mini
    """
    path = poster_cache.categories.path(category_id)
    lines = [f"📁 {path[0]}"]
    for i, name in enumerate(path[1:], 1):
        indent = "    " * (i - 1)
        lines.append(f"{indent}╰── 📁 {name}")
    indent = "    " * len(path[1:])
    lines.append(f"{indent}╰── {product_name}")
    return "\n".join(lines)


@router.message(F.text == "📁 Категорії")
async def show_categories(message: Message):
    """Показати кореневі категорії."""
    await message.answer("Оберіть категорію:", reply_markup=categories_kb())


@router.callback_query(F.data == "back_categories")
async def back_to_categories(callback: CallbackQuery):
    """Повернутись до кореневих категорій."""
    await callback.message.edit_text("Оберіть категорію:", reply_markup=categories_kb())
    await callback.answer()


async def _show_missing_category(callback: CallbackQuery):
    """Стара кнопка категорії, якої вже нема: алерт і актуальне меню."""
    await callback.answer("Цієї категорії вже немає", show_alert=True)
    await callback.message.edit_text("Оберіть категорію:", reply_markup=categories_kb())


async def _show_products(callback: CallbackQuery, category_id: int, page: int):
    """Список товарів, прив'язаних прямо до категорії (тільки в наявності)."""
    if not poster_cache.categories.exists(category_id):
        await _show_missing_category(callback)
        return

    products = [
        p for p in poster_cache.get_products_by_category(category_id)
        if p.get("stock", 0) > 0
    ]

    # Список з "Інше" повертає на екран самої категорії, інші — на рівень вище
    if stocked_children(category_id):
        back = category_callback(category_id)
    else:
        back = category_callback(poster_cache.categories.parent(category_id))

    if not products:
        await callback.message.edit_text(
            _breadcrumb(category_id) + "\n\nТоварів не знайдено.",
            reply_markup=products_kb([], 0, category_id, back),
        )
        await callback.answer()
        return

    total_pages = (len(products) + PRODUCTS_PER_PAGE - 1) // PRODUCTS_PER_PAGE
    page = min(page, total_pages - 1)
    await callback.message.edit_text(
        _breadcrumb(category_id, f" (Стор. {page + 1}/{total_pages}):"),
        reply_markup=products_kb(products, page, category_id, back),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("root_") | F.data.startswith("sub_"))
async def open_category(callback: CallbackQuery):
    """Відкрити категорію: підкатегорії, а якщо їх з наявністю нема — товари."""
    category_id = int(callback.data.split("_")[1])
    poster_cache.ensure_cache()

    if not poster_cache.categories.exists(category_id):
        await _show_missing_category(callback)
        return

    keyboard = category_kb(category_id)
    if keyboard is None:
        await _show_products(callback, category_id, 0)
        return

    await callback.message.edit_text(
        _breadcrumb(category_id) + "\nОберіть підкатегорію:",
        reply_markup=keyboard,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("other_"))
async def show_other_products(callback: CallbackQuery):
    """Кнопка "🗂 Інше": товари прямо в категорії, яка має підкатегорії."""
    await _show_products(callback, int(callback.data.split("_")[1]), 0)


@router.callback_query(F.data.startswith("page_"))
async def paginate_products(callback: CallbackQuery):
    """Пагінація товарів."""
    _, category_id, page = callback.data.split("_")
    await _show_products(callback, int(category_id), int(page))


@router.callback_query(F.data.startswith("prod_"))
async def show_product(callback: CallbackQuery):
    """Картка товару або список модифікацій."""
    parts = callback.data.split("_")
    product_id = parts[1]
    cat_id = int(parts[2]) if len(parts) > 2 else 0
    page = int(parts[3]) if len(parts) > 3 else 0
    product = poster_cache.get_product_by_id(product_id)

    if not product:
        await callback.answer("Товар не знайдено", show_alert=True)
        return

    # Категорії з кнопки може вже не бути — тоді беремо поточну категорію товару
    effective_cat = (
        cat_id if poster_cache.categories.exists(cat_id)
        else int(product["category_id"])
    )
    if not poster_cache.categories.exists(effective_cat):
        await _show_missing_category(callback)
        return

    # Product with modifications
    if product.get("has_modifications"):
        if product.get("stock", 0) <= 0:
            await callback.answer("Немає в наявності", show_alert=True)
            return

        mods = [
            m for m in product.get("modifications", [])
            if m.get("stock", 0) > 0
        ]
        if not mods:
            await callback.answer("Немає в наявності", show_alert=True)
            return
        await callback.message.edit_text(
            _product_breadcrumb(effective_cat, product["name"]) + "\nОберіть варіант:",
            reply_markup=modifications_kb(
                product_id, effective_cat, mods, page
            ),
        )
        await callback.answer()
        return

    # Regular product — out of stock
    if product.get("stock", 0) <= 0:
        await callback.answer("Немає в наявності", show_alert=True)
        return

    # Regular product — in stock
    stock_val = product.get("stock", 0)

    text = (
        _product_breadcrumb(effective_cat, product["name"])
        + f"\n\n💰 Ціна: {product['price']:.0f} грн\n"
        f"📦 Статус: ✅ В наявності ({stock_val:.0f} шт.)"
    )

    await callback.message.edit_text(
        text,
        reply_markup=product_card_kb(product_id, effective_cat, page),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("mod_"))
async def select_modification(callback: CallbackQuery):
    """Вибір модифікації — одразу додає в кошик."""
    parts = callback.data.split("_")
    parent_id = parts[1]
    mod_id = parts[2]
    cat_id = parts[3] if len(parts) > 3 else ""
    page = parts[4] if len(parts) > 4 else "0"

    product = poster_cache.get_product_by_id(parent_id)
    if not product:
        await callback.answer("Товар не знайдено", show_alert=True)
        return

    # Find the specific modification
    mod = None
    for m in product.get("modifications", []):
        if m["mod_id"] == mod_id:
            mod = m
            break

    if not mod:
        await callback.answer("Варіант не знайдено", show_alert=True)
        return

    if mod.get("stock", 0) <= 0:
        await callback.answer("Немає в наявності", show_alert=True)
        return

    # Add to cart with composite ID
    get_or_create_user(callback.from_user.id, callback.from_user.username)
    cart_product_id = f"{parent_id}_{mod_id}"
    cart_product_name = f"{product['name']} — {mod['name']}"
    add_to_cart(
        user_id=callback.from_user.id,
        product_id=cart_product_id,
        product_name=cart_product_name,
        price=mod["price"],
    )
    total = get_cart_total(callback.from_user.id)

    back_cb = f"page_{cat_id}_{page}" if cat_id else "back_categories"
    await callback.message.edit_text(
        f"✅ {cart_product_name} додано в кошик!\n"
        f"💰 Поточна сума кошика: {total:.2f} грн",
        reply_markup=after_add_cart_kb(back_cb),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("addcart_"))
async def add_to_cart_handler(callback: CallbackQuery):
    """Додати товар в кошик."""
    parts = callback.data.split("_")
    product_id = parts[1]
    cat_id = parts[2] if len(parts) > 2 else ""
    page = parts[3] if len(parts) > 3 else "0"
    product = poster_cache.get_product_by_id(product_id)

    if not product:
        await callback.answer("Товар не знайдено", show_alert=True)
        return

    if product.get("stock", 0) <= 0:
        await callback.answer("Немає в наявності", show_alert=True)
        return

    get_or_create_user(callback.from_user.id, callback.from_user.username)
    add_to_cart(
        user_id=callback.from_user.id,
        product_id=product_id,
        product_name=product["name"],
        price=product["price"],
    )
    total = get_cart_total(callback.from_user.id)

    back_cb = f"page_{cat_id}_{page}" if cat_id else "back_categories"
    await callback.message.edit_text(
        f"✅ {product['name']} додано в кошик!\n"
        f"💰 Поточна сума кошика: {total:.2f} грн",
        reply_markup=after_add_cart_kb(back_cb),
    )
    await callback.answer()
