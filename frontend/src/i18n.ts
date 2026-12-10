export type Lang = "pl" | "en";

export const zoneChoices = [
  { id: "Europe/Warsaw", pl: "Warszawa", en: "Warsaw" },
  { id: "Europe/Berlin", pl: "Berlin", en: "Berlin" },
  { id: "Europe/Prague", pl: "Praga", en: "Prague" },
  { id: "Europe/London", pl: "Londyn", en: "London" },
  { id: "UTC", pl: "UTC", en: "UTC" },
];

export const statusNames: Record<Lang, Record<string, string>> = {
  pl: {
    draft: "Szkic",
    queued: "Do realizacji",
    producing: "W trakcie produkcji",
    awaiting_shipment: "Czeka na wysyłkę",
    in_progress: "W realizacji",
    completed: "Zrealizowane",
    issued: "Wydane",
    cancelled: "Anulowane",
    ready: "Do wykonania",
    waiting: "Oczekujące",
    done: "Wykonane",
  },
  en: {
    draft: "Draft",
    queued: "To do",
    producing: "In production",
    awaiting_shipment: "Ready to ship",
    in_progress: "In progress",
    completed: "Completed",
    issued: "Issued",
    cancelled: "Cancelled",
    ready: "Ready",
    waiting: "Waiting",
    done: "Done",
  },
};

export const roleCopy: Record<Lang, Record<string, string>> = {
  pl: {
    sales: "Sprzedaż",
    production: "Produkcja",
    packing: "Wysyłka",
    manager: "Kierownik",
    admin: "Administrator",
  },
  en: {
    sales: "Sales",
    production: "Production",
    packing: "Shipping",
    manager: "Manager",
    admin: "Administrator",
  },
};

const ui = {
  pl: {
    overview: "Przegląd",
    board: "Tablica",
    blurbBoard:
      "Zadania dla zespołu. Przypisz osobę i przesuń kartę, gdy praca ruszy albo się skończy.",
    orders: "Zamówienia",
    logo: "Logo",
    production: "Produkcja",
    shipping: "Wysyłka",
    stock: "Magazyn",
    catalog: "Katalog produktów",
    customers: "Klienci",
    team: "Zespół",
    admin: "Administracja",
    settings: "Ustawienia",
    openSettings: "Otwórz ustawienia konta",
    logout: "Wyloguj",
    hello: "Cześć, {name}.",
    eyebrowHome: "WSZYSTKO NA SWOIM MIEJSCU",
    eyebrowOps: "POPME / OPERACJE",
    blurbDashboard: "Sprawdź plan, zadbaj o tempo i ruszamy z produkcją.",
    blurbProduction: "Zgłaszasz gotowe opakowania popcornu, nie kilogramy luzem.",
    blurbShipping:
      "Całe zamówienie z adresem i kontaktem. Jednym przyciskiem oznaczasz wysyłkę.",
    blurbOrders: "Od przyjęcia zamówienia do wysłanej przesyłki.",
    blurbLogo:
      "Zapytanie na popcorn z logo przychodzi mailem ze sklepu i czeka tutaj na akceptację.",
    blurbStock:
      "Kategorie, stany i przyjęcia towaru. Produkty z katalogu synchronizują się same.",
    blurbDefault: "Wspólne dane, które porządkują codzienną pracę.",
    blurbAdmin:
      "Organizacja, przestrzenie produkcyjne, wygląd i konta zespołu.",
    settingsLead:
      "Twoje dane, adres, język i hasło. Role konta zmienia administrator.",
    yourData: "Twoje dane",
    address: "Adres",
    preferences: "Aplikacja",
    passwordSection: "Hasło",
    name: "Imię / nazwa",
    email: "E-mail",
    phone: "Telefon",
    login: "Login",
    street: "Ulica i numer",
    postal: "Kod pocztowy",
    city: "Miasto",
    country: "Kraj",
    language: "Język",
    timezone: "Strefa czasowa",
    startPage: "Ekran po zalogowaniu",
    appearance: "Wygląd",
    light: "Jasny",
    dark: "Ciemny",
    save: "Zapisz ustawienia",
    currentPassword: "Obecne hasło",
    newPassword: "Nowe hasło",
    repeatPassword: "Powtórz nowe hasło",
    changePassword: "Zmień hasło",
    languageHint:
      "Język zmienia menu, daty, statusy i ten ekran. Formularze pracy zostają po polsku.",
    addressHint: "Adres jest Twoim adresem kontaktowym, nie adresem klienta.",
    passwordHint: "Minimum 10 znaków. Po zmianie zostajesz zalogowany.",
    saved: "Zapisano zmiany",
    newOrder: "Nowe zamówienie",
  },
  en: {
    overview: "Overview",
    board: "Board",
    blurbBoard:
      "Tasks for the team. Assign a person and move the card when work starts or finishes.",
    orders: "Orders",
    logo: "Logo",
    production: "Production",
    shipping: "Shipping",
    stock: "Warehouse",
    catalog: "Product catalog",
    customers: "Customers",
    team: "Team",
    admin: "Administration",
    settings: "Settings",
    openSettings: "Open account settings",
    logout: "Log out",
    hello: "Hello, {name}.",
    eyebrowHome: "EVERYTHING IN ITS PLACE",
    eyebrowOps: "POPME / OPERATIONS",
    blurbDashboard: "Check the plan, keep the pace, and start production.",
    blurbProduction: "You report finished popcorn packs, not loose kilograms.",
    blurbShipping:
      "The whole order, with address and contact. One button marks it shipped.",
    blurbOrders: "From a new order to a shipped delivery.",
    blurbLogo:
      "A logo popcorn request arrives by shop email and waits here for acceptance.",
    blurbStock:
      "Categories, quantities and goods receipts. Catalog products stay in sync.",
    blurbDefault: "Shared records that keep the day in order.",
    blurbAdmin: "Organization, production spaces, appearance and team accounts.",
    settingsLead:
      "Your details, address, language and password. An administrator changes roles.",
    yourData: "Your details",
    address: "Address",
    preferences: "Application",
    passwordSection: "Password",
    name: "Name",
    email: "Email",
    phone: "Phone",
    login: "Username",
    street: "Street and number",
    postal: "Postal code",
    city: "City",
    country: "Country",
    language: "Language",
    timezone: "Time zone",
    startPage: "Screen after login",
    appearance: "Appearance",
    light: "Light",
    dark: "Dark",
    save: "Save settings",
    currentPassword: "Current password",
    newPassword: "New password",
    repeatPassword: "Repeat new password",
    changePassword: "Change password",
    languageHint:
      "Language changes the menu, dates, statuses and this screen. Work forms stay in Polish.",
    addressHint: "This is your contact address, not a customer delivery address.",
    passwordHint: "At least 10 characters. You stay signed in after the change.",
    saved: "Changes saved",
    newOrder: "New order",
  },
} as const;

export type UiKey = keyof typeof ui.pl;

export function t(lang: Lang, key: UiKey) {
  return ui[lang][key];
}
