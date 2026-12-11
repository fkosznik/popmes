"""Shoper e-commerce adapter.

Core MES rules stay in services and models. This module talks to one shop
provider and maps its identifiers onto Order.source / Variant.shoper_* fields.
Other storefronts should get their own adapter modules later.
"""

import json
import re
from datetime import datetime, timedelta
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Customer, Label, Order, Variant
from .serializers import CustomerSerializer
from . import services as s


def fetch_shop_order(number):
    base = (settings.SHOPER_BASE_URL or "").rstrip("/")
    token = settings.SHOPER_TOKEN or ""
    if not base or not token:
        raise ValidationError("Brak konfiguracji odczytu Shopera.")
    order = _get(base, token, f"/webapi/rest/orders/{number}")
    if order.get("error"):
        raise ValidationError("Nie udało się odczytać zamówienia ze sklepu.")
    lines = []
    page = 1
    pages = 1
    filters = quote(json.dumps({"order_id": {"=": str(number)}}))
    while page <= pages:
        payload = _get(
            base,
            token,
            f"/webapi/rest/order-products?limit=50&page={page}&filters={filters}",
        )
        if payload.get("error"):
            raise ValidationError("Nie udało się odczytać pozycji zamówienia ze sklepu.")
        lines.extend(payload.get("list") or [])
        pages = int(payload.get("pages") or 1)
        page += 1
    return _normalize(order, lines)


def list_shop_order_ids(newer_than):
    """Newest shop order ids above the watermark. Stops when an older id appears."""
    base = (settings.SHOPER_BASE_URL or "").rstrip("/")
    token = settings.SHOPER_TOKEN or ""
    if not base or not token:
        raise ValidationError("Brak konfiguracji odczytu Shopera.")
    found = []
    page = 1
    pages = 1
    while page <= pages and page <= 20:
        payload = _get(
            base,
            token,
            "/webapi/rest/orders?limit=50&page="
            + str(page)
            + "&order="
            + quote("order_id desc"),
        )
        if payload.get("error"):
            raise ValidationError("Nie udało się odczytać listy zamówień ze sklepu.")
        rows = payload.get("list") or []
        if not rows:
            break
        reached_older = False
        for row in rows:
            raw = str(row.get("order_id") or "").strip()
            if not raw.isdigit():
                continue
            number = int(raw)
            if number <= newer_than:
                reached_older = True
                continue
            if number not in found:
                found.append(number)
        if reached_older:
            break
        pages = int(payload.get("pages") or 1)
        page += 1
    return found


def import_newer_orders(user):
    """Import shop orders newer than the newest one already stored.

    An empty POPMES does not pull history. The first order stays a manual import,
    and that number becomes the watermark.
    """
    stored = Order.objects.filter(source="shoper").values_list("external_id", flat=True)
    numbers = [int(value) for value in stored if str(value).isdigit()]
    if not numbers:
        return {"imported": [], "errors": [], "watermark": None}
    floor = max(numbers)
    imported = []
    errors = []
    for number in list_shop_order_ids(floor):
        try:
            imported.append(import_shop_order(user, str(number)))
        except ValidationError as exc:
            errors.append({"number": str(number), "detail": _error_text(exc)})
    return {"imported": imported, "errors": errors, "watermark": floor}


def import_shop_order(user, number):
    remote = fetch_shop_order(number)
    with transaction.atomic():
        order = _find(number)
        pairs = _variants(remote["lines"])
        before = _quantities(order) if order else {}
        after = {variant.pk: qty for variant, qty in pairs}
        differences = _differences(before, after, {variant.pk: variant for variant, _qty in pairs})
        if order and (order.confirmed_at or order.cancelled_at or order.issued_at):
            _remember(order, number)
            return _result(order, created=False, applied=False, differences=differences)
        if order and Label.objects.filter(item__order=order).exists() and differences:
            _remember(order, number)
            return _result(order, created=False, applied=False, differences=differences)
        created = order is None
        if created or differences:
            order = _apply(user, order, number, remote, pairs)
            return _result(
                order,
                created=created,
                applied=True,
                differences=differences,
                freshly_confirmed=order.confirmed_at is not None,
            )
        _remember(order, number)
        was_confirmed = order.confirmed_at is not None
        order = _confirm_imported(order, user, remote)
        return _result(
            order,
            created=False,
            applied=False,
            differences=[],
            freshly_confirmed=not was_confirmed and order.confirmed_at is not None,
        )


def _get(base, token, path):
    request = Request(
        base + path,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ValidationError("Nie udało się odczytać zamówienia ze sklepu.") from exc


def _normalize(order, lines):
    delivery = order.get("delivery_address") or order.get("billing_address") or {}
    billing = order.get("billing_address") or {}
    street, house = _street(delivery.get("street1"))
    person = " ".join(
        part.strip()
        for part in (delivery.get("firstname"), delivery.get("lastname"))
        if part and str(part).strip()
    )
    company = (delivery.get("company") or billing.get("company") or "").strip()
    return {
        "external_id": str(order.get("order_id") or ""),
        "email": (order.get("email") or "").strip(),
        "name": (company or person or "Klient ze sklepu")[:180],
        "phone": str(delivery.get("phone") or billing.get("phone") or "")[:50],
        "tax_id": str(billing.get("tax_identification_number") or "")[:30],
        "due": _due(order.get("delivery_date") or order.get("date")),
        "address": {
            "postal_code": str(delivery.get("postcode") or "").strip(),
            "city": str(delivery.get("city") or "").strip(),
            "street": street[:120],
            "house_number": house[:20],
            "apartment": str(delivery.get("street2") or "").strip()[:20],
        },
        "lines": [
            {
                "product_id": str(line.get("product_id") or ""),
                "stock_id": str(line.get("stock_id") or ""),
                "code": str(line.get("code") or ""),
                "name": str(line.get("name") or "Pozycja"),
                "quantity": line.get("quantity"),
            }
            for line in lines
        ],
    }


def _due(value):
    text = str(value or "").strip()
    if not text or text.startswith("0000"):
        return None
    parsed = None
    for size, fmt in ((19, "%Y-%m-%d %H:%M:%S"), (10, "%Y-%m-%d")):
        try:
            parsed = datetime.strptime(text[:size], fmt)
            break
        except ValueError:
            continue
    if parsed is None:
        return None
    if timezone.is_naive(parsed):
        return timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _error_text(exc):
    detail = getattr(exc, "detail", exc)
    if isinstance(detail, (list, tuple)):
        return "; ".join(str(item) for item in detail)
    return str(detail)


def _street(value):
    text = str(value or "").strip()
    parts = text.rsplit(" ", 1)
    if len(parts) == 2 and parts[1][:1].isdigit():
        return parts[0], parts[1]
    return text or "Adres", "-"


def _marked(notes, number):
    return (
        re.search(rf"(?<![0-9])SHOPER:{re.escape(str(number))}(?![0-9])", notes or "")
        is not None
    )


def _find(number):
    order = Order.objects.select_for_update().filter(source="shoper", external_id=number).first()
    if order:
        return order
    marked = (
        Order.objects.select_for_update()
        .filter(internal_notes__contains=f"SHOPER:{number}")
        .order_by("id")
    )
    return next((item for item in marked if _marked(item.internal_notes, number)), None)


def _variants(lines):
    if not lines:
        raise ValidationError("Zamówienie w sklepie nie ma pozycji.")
    totals = {}
    variants = {}
    for line in lines:
        variant = _variant(line)
        qty = s.integer(line["quantity"])
        totals[variant.pk] = totals.get(variant.pk, 0) + qty
        variants[variant.pk] = variant
    return [(variants[key], totals[key]) for key in totals]


def _variant(line):
    stock = line["stock_id"]
    product = line["product_id"]
    code = line["code"]
    found = None
    if stock:
        found = Variant.objects.filter(
            shoper_stock_id=stock, active=True, product__active=True
        ).first()
    if found is None and product:
        found = Variant.objects.filter(
            shoper_product_id=product, active=True, product__active=True
        ).first()
    if found is None:
        for key in (code, product):
            if not key:
                continue
            found = Variant.objects.filter(sku=key, active=True, product__active=True).first()
            if found:
                break
    if found is None:
        raise ValidationError(
            f"Brak wariantu POPMES dla pozycji {line['name']} "
            f"(produkt {product or '-'}, stan {stock or '-'})."
        )
    return found


def _quantities(order):
    return {item.variant_id: item.quantity for item in order.items.all()}


def _differences(before, after, variants):
    rows = []
    for variant_id in sorted(set(before) | set(after)):
        old = before.get(variant_id, 0)
        new = after.get(variant_id, 0)
        if old == new:
            continue
        variant = variants.get(variant_id) or Variant.objects.filter(pk=variant_id).first()
        kind = "quantity"
        if old == 0:
            kind = "added"
        elif new == 0:
            kind = "removed"
        rows.append(
            {
                "kind": kind,
                "variant_id": variant_id,
                "sku": variant.sku if variant else "",
                "name": variant.name if variant else "",
                "before": old,
                "after": new,
            }
        )
    return rows


def _remember(order, number):
    order.source = "shoper"
    order.external_id = number
    if not _marked(order.internal_notes, number):
        note = (order.internal_notes or "").strip()
        order.internal_notes = (note + "\n" if note else "") + f"SHOPER:{number}"
    order.save(update_fields=["source", "external_id", "internal_notes"])


def _apply(user, order, number, remote, pairs):
    customer = _customer(remote, number, order)
    address_id = f"shoper-{number}"
    address = next(item for item in customer.delivery_addresses if item["id"] == address_id)
    created = order is None
    if created:
        order = Order.objects.create(
            created_by=user,
            workspace=s.current_workspace(user),
            source="shoper",
            external_id=number,
        )
    else:
        order.items.all().delete()
        order.source = "shoper"
        order.external_id = number
    order.customer = customer
    order.delivery = "courier"
    order.delivery_address_id = address_id
    order.address = address["name"] + "\n" + address["address"]
    order.priority = "normal"
    order.due_at = order.due_at or remote.get("due") or (timezone.now() + timedelta(days=2))
    notes = (order.internal_notes or "").replace(
        "Szkic ze sklepu. Niezatwierdzony.", "Ze sklepu."
    )
    if not _marked(notes, number):
        notes = f"SHOPER:{number}\nZe sklepu."
    order.internal_notes = notes
    if created:
        order.production_notes = f"Shoper {number}"
    try:
        order.save()
    except IntegrityError as exc:
        raise ValidationError("To zamówienie sklepu jest już zapisane.") from exc
    for variant, qty in pairs:
        item = order.items.model(order=order, variant=variant, quantity=qty)
        s.snapshot_item(item, variant)
        item.save()
    s.event(
        order,
        user,
        "Zaimportowano zamówienie ze sklepu"
        if created
        else "Zaktualizowano zamówienie ze sklepu",
        source="shoper",
        external_id=number,
    )
    return _confirm_imported(order, user, remote)


def _has_logo(order):
    return any(item.custom_label for item in order.items.all())


def _confirm_imported(order, user, remote):
    if not order.due_at:
        order.due_at = remote.get("due") or (timezone.now() + timedelta(days=2))
    order.internal_notes = (order.internal_notes or "").replace(
        "Szkic ze sklepu. Niezatwierdzony.", "Ze sklepu."
    )
    if _has_logo(order):
        if "Czeka na akceptację logo." not in (order.internal_notes or ""):
            note = (order.internal_notes or "").strip()
            order.internal_notes = (
                note + "\n" if note else ""
            ) + "Czeka na akceptację logo."
            s.event(
                order,
                user,
                "Zapytanie z logo czeka na akceptację",
                source="shoper",
                external_id=order.external_id,
            )
        order.save()
        return order
    order.save()
    if not order.confirmed_at:
        s.confirm(order, user)
    return order


def _customer(remote, number, current):
    address_id = f"shoper-{number}"
    address = {"id": address_id, "name": "Dostawa", **remote["address"]}
    email = remote["email"]
    customer = Customer.objects.filter(email__iexact=email).first() if email else None
    if customer is None and current is not None and current.customer_id and not email:
        customer = current.customer
    if customer is None:
        form = CustomerSerializer(
            data={
                "name": remote["name"],
                "contact": "",
                "email": email,
                "phone": remote["phone"],
                "tax_id": remote["tax_id"],
                "address": "",
                "active": True,
                "delivery_addresses": [address],
            }
        )
    else:
        addresses = [
            item for item in (customer.delivery_addresses or []) if item.get("id") != address_id
        ]
        addresses.append(address)
        form = CustomerSerializer(
            customer,
            data={
                "name": customer.name or remote["name"],
                "active": True,
                "delivery_addresses": addresses,
            },
            partial=True,
        )
    form.is_valid(raise_exception=True)
    return form.save()


def _result(order, created, applied, differences, freshly_confirmed=False):
    items = list(order.items.all())
    return {
        "id": order.pk,
        "number": order.number,
        "created": created,
        "applied": applied,
        "confirmed": order.confirmed_at is not None,
        "freshly_confirmed": freshly_confirmed,
        "allocated": sum(item.allocated for item in items),
        "to_produce": sum(s.to_produce(item) for item in items),
        "awaiting_acceptance": any(item.custom_label for item in items)
        and order.confirmed_at is None,
        "differences": differences,
    }
