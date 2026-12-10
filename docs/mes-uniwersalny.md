# POPMES jako uniwersalny MES

POPMES pozostaje nazwą produktu. Dane konkretnego przedsiębiorstwa (nazwa organizacji, katalog, receptury, tokeny sklepu) zostają w lokalnej bazie i konfiguracji serwera.

## Stan po migracji 0021

- Grupa magazynowa wyrobów gotowych: `finished_goods` (dawniej `popcorn`).
- Nowe kody magazynowe zwykłych wyrobów: prefiks `FG-`. Istniejące kody `POP-…` nie są zmieniane.
- Domyślne opakowanie wariantu jest puste; brak sztywnego „Doypack kraft”.
- Wariant ma `unit_of_measure` (domyślnie `g`). Pole `weight_g` zostaje na razie jako ilość w tej jednostce dla kompatybilności API.
- Organizacja ma `process_profile=order_make_pack_ship` — obecny przepływ zamówienie → produkcja → pakowanie/wysyłka.
- Adapter Shopera zostaje w `backend/core/shoper.py`. Adres sklepu i token są tylko w `.env` serwera.

## Świadomie odłożone

- Pełny silnik procesów (montaż, QC, obróbka) bez sztywnego pakowania.
- Pełna wymiana pól `*_g` na `quantity` / `unit_of_measure` we wszystkich tabelach.
- Generyczna tabela mapowań zewnętrznych zamiast kolumn `shoper_*`.
- Squash migracji usuwający historyczne seedy `POPME` z `0010`.

## Aktualizacja istniejącej instalacji

1. Kopia zapasowa (`bash scripts/backup.sh`).
2. Aktualizacja kodu z repozytorium.
3. `bash scripts/migrate.sh` — migracja `0021_universal_mes_defaults`.
4. Sprawdzenie katalogu, magazynu i jednego zamówienia testowego.
5. Rollback: przywrócenie wolumenów i bazy z kopii; migracja ma odwrotną ścieżkę tylko dla grupy magazynowej.
