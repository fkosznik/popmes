---
description: Użyj przy szukaniu, dodawaniu lub zmianie produktów, wariantów, stanów magazynowych i zamówień w Shoperze popme.pl.
---

# Katalog popme.pl

1. Odczytaj aktualny rekord przez `shoper_read`, zanim ułożysz zmianę.
2. Nie wymyślaj identyfikatorów. Bierz je z odczytu.
3. Lista przyjmuje `limit`, `page` i `filters`. Wartość `filters` to JSON w query, na przykład `/webapi/rest/products?limit=50&page=1`.
4. Ścieżki, których używa ten sklep:
   - `/webapi/rest/products` i `/webapi/rest/products/<id>`
   - `/webapi/rest/product-stocks` i `/webapi/rest/product-stocks/<id>`
   - `/webapi/rest/orders` i `/webapi/rest/orders/<id>`
   - `/webapi/rest/order-products`
5. Przy zmianie produktu najpierw odczytaj ten produkt i oprzyj ciało żądania na polach, które sklep już zwraca.
6. W odpowiedzi po polsku podaj metodę, ścieżkę i skutek, a potem jedno wywołanie `shoper_write`.
7. Nie ogłaszaj zapisu, zanim narzędzie zwróci `ok: true`.
8. Tokenu nie ma w odpowiedzi.
