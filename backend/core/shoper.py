import json
import re
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from django.conf import settings
from django.db import IntegrityError, transaction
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
        if order and not differences:
            _remember(order, number)
            return _result(order, created=False, applied=False, differences=[])
        created = order is None
        order = _apply(user, order, number, remote, pairs)
        return _result(order, created=created, applied=True, differences=differences)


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
    if not _marked(order.internal_notes, number):
        order.internal_notes = f"SHOPER:{number}\nSzkic ze sklepu. Niezatwierdzony."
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
        "Zaimportowano zamówienie ze sklepu" if created else "Zaktualizowano szkic ze sklepu",
        source="shoper",
        external_id=number,
    )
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


def _result(order, created, applied, differences):
    return {
        "id": order.pk,
        "number": order.number,
        "created": created,
        "applied": applied,
        "differences": differences,
    }
