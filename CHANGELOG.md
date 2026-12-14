# Historia zmian

## Unreleased

- Licznik „Do wysyłki” na pulpicie i przy pozycji menu pokazuje liczbę zamówień, nie sumę sztuk.
- Django jest podniesiony do 5.2.20, bo audyt zależności zgłaszał podatności w 5.2.18.
- Tablica zadań ma trzy kolumny: do zrobienia, w trakcie i zrobione. Kartę można przypisać osobie i przeciągnąć między kolumnami.
- Interfejs, komunikaty, testy i dokumentacja używają neutralnej terminologii MES (produkt, wyrób, personalizacja) zamiast słownictwa branżowego. Nazwa aplikacji pozostaje POPMES.
- Magazyn wyrobów gotowych używa grupy `finished_goods`. Nowe kody mają prefiks `FG-`; istniejące kody magazynowe nie są zmieniane. Migracja `0021` przenosi legacy `popcorn` → `finished_goods`.
- Wariant ma `unit_of_measure` (domyślnie `g`). Pole `weight_g` zostaje na razie dla kompatybilności. Domyślne opakowanie jest puste.
- Organizacja ma `process_profile=order_make_pack_ship`. Adapter Shopera jest opisany jako warstwa poza core; przykładowy URL sklepu w `.env.example` jest neutralny.
- Program nie tworzy przykładowego katalogu, surowców ani zamówień demonstracyjnych. Oferta i stany są tylko w bazie.
- Import zamówienia Shopera po numerze zatwierdza je od razu: wolne opakowania schodzą z magazynu, a brak idzie na produkcję. Drugi odczyt zatwierdzonego zamówienia nie zmienia ilości.
- Zamówienie ze Shopera dostaje numer sklepu z końcówką -S, na przykład 317-S. Produkt personalizowany dostaje końcówkę -L, na przykład 317-L, i czeka w zakładce Logo na akceptację. Mail zostaje po stronie sklepu.
- W edycji wariantu można wpisać numer stanu i numer produktu ze Shopera. Bez numeru stanu linia schodzi po SKU.
- W katalogu jest sekcja Zestawy. Skład to gotowe wyroby. Nowe zamówienie wysyła na produkcję te wyroby, a zestaw zostaje jedną pozycją wysyłki.
- Usługa `shop-import` co minutę pobiera zamówienia Shopera nowsze niż ostatnie zapisane. Pusta baza nie ściąga historii; pierwsze zamówienie pobiera się ręcznie.
- Widok produkcji sumuje ten sam wariant, wielkość i rodzaj etykiety. Kilka zamówień tego samego wariantu widać jako jedną pozycję. Zgłoszenie dzieli sztuki od najbliższego terminu. Personalizacja i inna wielkość zostają osobno.
- Przykładowy adres sklepu w `.env.example` używa example.invalid. Skan śledzonych plików odrzuca klucze, dumpy i pliki `.env` inne niż szablon.
- pypdf jest podniesiony do 6.21.4, bo audyt zależności zgłaszał podatności w 6.21.2.
- Obraz strony bierze nginx z Alpine, bo pakiet z nginx.org zostaje przy podatnej wersji 1.28.3-r1.
- Test przeglądarki grafiki wraca z katalogu na listę zamówień i zakłada wariant z etykietą. Test zgłoszenia produkcji sam tworzy otwarte zlecenie i zamyka szczegóły zamówienia, bo świeża baza nie ma już zamówień demonstracyjnych, a otwarta szuflada zasłania menu.
- Próba odtworzenia z rolami sama zakłada zwykły stan magazynu. Świeża baza nie ma już przykładowego katalogu, więc ćwiczenie nie miało czego zapisać.

Kolejne zmiany trafiają tutaj, zanim dostaną numer wydania.

## 0.1.3 — 2026-10-29

- Aktualizacja jedną komendą zostawia lokalny `Caddyfile` i nie czeka, gdy test dla tego wydania jest już zielony. Bez tagu pokazuje wydania z GitHuba i proponuje najnowsze.
- Usunięty klient, produkt, wariant i surowiec trafiają do archiwum i można je przywrócić.
- Przycisk Cofnij oraz Ctrl+Z cofają ostatnie przyjęcie towaru albo ostatnie przeniesienie do archiwum.

Aktualizacja istniejącej instalacji, po zielonych kontrolach `quality` i `application` dla tego commita:

```bash
bash scripts/update.sh v0.1.3 --verified
```

## 0.1.2 — 2026-10-29

- Każdy użytkownik ma własny filtr listy zamówień. Wybrany status zostaje po ponownym wejściu w zamówienia.
- Na liście zamówień jest widok „W trakcie realizacji”: wszystkie zamówienia oprócz zrealizowanych.
- W menu Produkcja widać, ile opakowań zostało do wyprodukowania, a w menu Wysyłka, ile zostało do wysłania.
- Z katalogu można usunąć nieużywany produkt, wariant, klienta i surowiec. Pozycja użyta w zamówieniu, magazynie albo recepturze zostaje, a komunikat mówi dlaczego.
- Komunikaty błędów podają po polsku, które pole trzeba poprawić.
- Obraz strony podnosi bibliotekę brotli, bo skan obrazu zgłaszał w niej podatność.

Aktualizacja istniejącej instalacji, po zielonych kontrolach `quality` i `application` dla tego commita:

```bash
bash scripts/update.sh v0.1.2 --verified
```

## 0.1.1 — 2026-10-26

- Z otwartego zamówienia, także z przeglądu, można zgłosić produkcję i oznaczyć wysyłkę. Nie trzeba najpierw wchodzić w zakładki Produkcja ani Wysyłka.
- Nowy klient wymaga adresu dostawy. Adres jest rozbity na kod pocztowy, miasto, ulicę i numer domu. Numer lokalu jest opcjonalny. Adresy zapisane wcześniej jedną linijką nadal działają.
- Zgłoszenie produkcji może być mniejsze albo większe niż ilość na zamówieniu. Nadwyżka trafia do magazynu i nie jest zarezerwowana pod to zamówienie.
- Magazyn sortuje się po nazwie, gramaturze, stanie, dostępnej ilości i dostawcy.
- Przyjęcie towaru szuka produktu po nazwie lub kodzie.
- Pillow i pypdf są podniesione do wersji bez zgłoszonych podatności z audytu zależności.

Aktualizacja istniejącej instalacji, po zielonych kontrolach `quality` i `application` dla tego commita:

```bash
bash scripts/update.sh v0.1.1 --verified
```

## 0.1.0 — 2026-10-13

Pierwsze wydanie POPMES. Aplikacja jest na wczesnym etapie: obsługuje codzienną pracę przy zamówieniach, produkcji gotowych opakowań i wysyłce, ale nie jest deklarowana jako w pełni stabilna.

Działa w kodzie tego wydania:

- zamówienie, produkcja gotowych opakowań w sztukach i wysyłka przesyłki do klienta;
- katalog produktów i wariantów, klienci, szkice i zamówienia wielopozycyjne;
- grafika z logo przypisana do partii opakowań, z zatwierdzeniem kolejnej wersji bez zmiany już wyprodukowanych sztuk;
- konta, role, sesja, limit logowania za zaufanym proxy;
- przestrzenie robocze w jednej organizacji;
- kopie lokalne i opcjonalny restic, monitoring oraz aktualizacja wskazanej rewizji albo tagu.

Znane ograniczenia:

- wydanie na GitHubie nie aktualizuje aplikacji na maszynie wirtualnej;
- role PostgreSQL, restic, cron i HTTPS trzeba włączyć osobno na hoście;
- zielone CI nie jest przeglądem bezpieczeństwa produkcji;
- nie ma sklepu, odczytu urządzeń ani automatycznego łączenia zamówień różnych klientów w jedną produkcję.

Instalacja od zera: `python3 scripts/setup.py`, potem `docker compose up -d --build`. Aktualizacja istniejącej instalacji do tego tagu, po zielonych kontrolach `quality` i `application` dla tego commita:

```bash
bash scripts/update.sh v0.1.0 --verified
```

Skrypt przyjmuje tag, bo `git fetch --tags` i `rev-parse` zamieniają go na commit. Nie odtwarza bazy i nie podnosi głównej wersji PostgreSQL.

## Kolejne wydania

Źródłem numeru jest plik `VERSION` w katalogu głównym. `frontend/package.json` ma tę samą wartość; po zmianie `VERSION` uruchom `bash scripts/sync-version.sh`.

- `0.1.4` — poprawki błędów;
- `0.2.0` — kolejny zestaw funkcji;
- zmień `VERSION`, zsynchronizuj package.json, dopisz changelog, uruchom testy, scal zmiany do `main` i poczekaj na zielone kontrole dokładnego commita;
- utwórz tag `vX.Y.Z` wskazujący ten commit i opublikuj GitHub Release;
- raz opublikowanego tagu nie przesuwamy; poprawka dostaje nowy numer.

GitHub Release nie wdraża aplikacji na VM. Na hoście aktualizację robi `bash scripts/update.sh vX.Y.Z --verified`.
