# Stan wersji 0.1

Wersja jest przygotowana do uruchomienia i przeglądu procesu produkcyjnego. Specyfikacja pozostaje punktem odniesienia; poniżej jawnie opisano uproszczenia pierwszej implementacji.

## Działający zakres

Logowanie i role, katalog/klienci/zespół, szkice, automatyczne zlecenia, częściowa produkcja, częściowe pakowanie, FIFO lub wskazana partia, wersje i zatwierdzanie etykiet, chronione pliki, start/pauza, wstrzymanie, anulowanie, wydanie, korekty, produkcja uzupełniająca, transfer/rozchód partii, historia oraz uruchamianie przez Docker Compose.

## Uproszczenia i kolejne iteracje

- Formularz zatwierdzonego zamówienia zmienia ilości istniejących pozycji, termin, priorytet i uwagi. Dodanie nowego produktu po rozpoczęciu pracy obsługujemy na razie oddzielnym zamówieniem; rozbudowa struktury takiego zamówienia wymaga dalszego formularza i rozliczenia historii.
- Szkic z już wgranymi etykietami nie pozwala przebudować pozycji; można go zatwierdzić i zmienić ilości z historią. Najwygodniej dodawać pliki po ustaleniu listy pozycji.
- Widok produkcji sumuje ten sam wariant i rodzaj etykiety. Raport dzieli sztuki na zamówienia według terminu. Osobnej tabeli przydziałów nie ma.
- Korekta cofa cały raport, po czym można dopisać poprawny. Częściowa korekta jednego raportu wymaga osobnego rozbudowania mechanizmu.
- Transfer przenosi całą dostępną pozostałość partii. Rozdzielenie pozostałości między kilka zamówień wymaga rozszerzenia modelu przydziałów. Kilka partii w jednym raporcie jest obsługiwane przez FIFO i API; ręczny formularz wybiera jedną partię albo FIFO.
- Etykiety można pobierać; podgląd PDF/obrazu w aplikacji i wskazywanie dowolnej innej grafiki niż etykieta są rozszerzeniami.
- Kopie mają skrypty oraz instrukcję crona i odtworzenia. Zewnętrzny cel kopii i harmonogram trzeba skonfigurować na rzeczywistym serwerze.
- Pulpit pokazuje postęp, terminy, braki i blokady. Rozbudowane raporty wydajności, historia wykresów, plan obciążenia i optymalizacja są etapem kolejnym.
- Brak pełnego trybu offline: aplikacja sygnalizuje problem i zachowuje otwarty formularz. Odświeżenie/zamknięcie strony usuwa niezapisany formularz.
- Snapshot obejmuje całą historię zamówień. Dla większej instalacji należy dodać paginację, filtry serwerowe i optymalizację zapytań.
- Limit logowania DRF jest podstawowy i liczony lokalnie w procesie. Publiczne wdrożenie warto uzupełnić o wspólny limiter reverse proxy lub cache.

Receptury tworzysz przy wariancie w katalogu. Zgłoszenie produkcji zmniejsza stan składników. Surowiec może mieć dostawcę. Kliknięcie surowca albo produktu otwiera szczegóły; nazwę, kategorię i dostawcę zmieniasz w edycji. Wyrób gotowy edytujesz w katalogu. Nowe zamówienia Shopera są pobierane i zatwierdzane. Numer to numer sklepu z końcówką -S. Produkt personalizowany dostaje końcówkę -L i czeka na akceptację w zakładce Logo. Status nie wraca jeszcze do sklepu. Zestaw w katalogu ma skład z gotowych wyrobów; na produkcję wchodzą te wyroby, a wysyłka zostaje przy zestawie. Tablica zadań ma kolumny do zrobienia, w trakcie i zrobione; kartę przypisujesz osobie z zespołu i przesuwasz, gdy praca ruszy albo się skończy. Partie surowców, planowanie wsadów, InvenTree, MQTT oraz fizyczna waga/czujnik nie należą do tej implementacji.

## Weryfikacja

Testy backendu pokrywają przepływ częściowy, grupowanie produktu, zamrożenie gramatury, idempotencję, etykiety, deficyt po stratach, korekty, transfery, anulowanie i blokady, role oraz CSRF. Oddzielny test PostgreSQL uruchamia dwóch pracowników próbujących równocześnie zużyć tę samą masę.

Test Playwright przechodzi w interfejsie: logowanie → klient → zamówienie → produkcja → wysyłka całego zamówienia → zrealizowanie → wydanie. Sprawdza również szerokość widoku mobilnego.

Workflow GitHub Actions buduje cały zestaw Docker, wykonuje testy PostgreSQL, test przeglądarkowy i porównanie danych po backup/restore. Wynik uruchomienia należy sprawdzić w zakładce Actions; obecność pliku workflow nie jest sama w sobie dowodem przejścia tych testów.

## Zmiany 12 października 2026

- Nowy klient jest zawsze aktywny; później można go archiwizować.
- Klient ma wiele nazwanych lokalizacji, wybieranych przy zamówieniu.
- Formularz pozycji „z logo” pozwala dołączyć PDF/PNG/JPG przed zapisem.
- Ilość sztuk może być chwilowo pusta podczas edycji, bez dopisywania zera z przodu.
- Produkcja podpowiada pozostałą masę; dodatkowa masa jest osobnym polem. Pole odpadu produkcyjnego usunięto z formularza, historyczne raporty zachowują dane.
- Wolny magazyn jest rozdzielony od rezerwacji. Przy zatwierdzaniu zamówienia system najpierw przydziela wolne partie FIFO, a następnie planuje brakującą produkcję. Pełne pokrycie magazynem daje zamknięte zadanie produkcyjne o celu 0 kg i otwarte pakowanie.
- Nadwyżka produkcji jest dzielona na wolną partię z zachowaniem pochodzenia i bilansu ruchów. Anulowanie i zmniejszenie zamówienia uwalnia niewymaganą masę.
- Korekta raportu produkcji, którego masa została już podzielona/przydzielona do innych partii, wymaga rozliczenia ruchów. Automatyczne odwrócenie całego łańcucha przydziałów nie jest obsługiwane.
- Zakładka magazynu pokazuje wyrób luzem w kg według produktu; ewidencja gotowych zapakowanych SKU pozostaje oddzielnym przyszłym modułem.

## Obieg opakowań i przesyłek

Produkcja kończy się gotowymi opakowaniami wyrobu. Postęp zlecenia to liczba opakowań, nie kilogramy. Widok produkcji pokazuje sumę opakowań tego samego wariantu. Każde zamówienie ma własne zlecenie, a jedno zgłoszenie rozdziela sztuki od najbliższego terminu.

Zamówienie pokazuje, czy jest w trakcie produkcji, czy czeka na wysyłkę. Zakładka Wysyłka pokazuje całe zamówienie: ilości każdego wyrobu, adres, e-mail i telefon. Przycisk Wysłano oznacza całą przesyłkę naraz, gdy wszystkie pozycje są gotowe. Więcej szczegółów otwiera pełne dane zamówienia. Zamówienie jest zrealizowane po oznaczeniu wysyłki, także przy odbiorze osobistym.

Karta Magazyn ma kategorie i produkty dodawane przez kierownika oraz przycisk Przyjęcie towaru. Produkty z katalogu pojawiają się w magazynie same. Przy zatwierdzeniu zamówienia wolny stan schodzi na to zamówienie, a na produkcję trafia tylko brak.
