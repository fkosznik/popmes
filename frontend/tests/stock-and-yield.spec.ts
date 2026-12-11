import { test, expect } from "@playwright/test";

async function login(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page
    .getByLabel("Login", { exact: true })
    .fill(process.env.POP_TEST_USER || "admin");
  await page
    .getByLabel("Hasło", { exact: true })
    .fill(process.env.POP_TEST_PASSWORD || "Local-test-Only-925!");
  await page.getByRole("button", { name: "Zaloguj się" }).click();
  await expect(page.getByRole("heading", { name: /Cześć/ })).toBeVisible();
}

test("magazyn sortuje kolumny, a przyjęcie szuka produktu", async ({ page }) => {
  await login(page);
  await page.getByRole("button", { name: "Magazyn", exact: true }).click();
  const weight = page.getByRole("columnheader", { name: "Gramatura" }).first();
  await weight.getByRole("button").click();
  await expect(weight).toHaveAttribute("aria-sort", "ascending");
  await weight.getByRole("button").click();
  await expect(weight).toHaveAttribute("aria-sort", "descending");
  await page.getByRole("columnheader", { name: "Pozycja" }).first().getByRole("button").click();
  await page.getByRole("button", { name: "Przyjęcie towaru" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByLabel("Szukaj produktu")).toBeVisible();
  await expect(dialog.getByRole("combobox")).toHaveCount(0);
  await dialog.getByLabel("Szukaj produktu").fill("cuk");
  await expect(dialog.getByRole("listbox")).toBeVisible();
});

test("zgłoszenie produkcji nie ogranicza ilości do zamówienia", async ({
  page,
}) => {
  await login(page);
  await page
    .getByRole("button", { name: "Zamówienia", exact: false })
    .first()
    .click();
  await page
    .getByRole("button", { name: "Nowe zamówienie", exact: true })
    .click();
  const customer = page.getByRole("combobox", { name: "Klient", exact: true });
  const cid = await customer
    .locator("option")
    .filter({ hasText: "E2E ·" })
    .last()
    .getAttribute("value");
  await customer.selectOption(cid!);
  await page.getByLabel("Sposób odbioru").selectOption("courier");
  const address = page.getByRole("combobox", { name: /Adres dostawy/ });
  const addressId = await address
    .locator("option")
    .filter({ hasText: "Sklep" })
    .first()
    .getAttribute("value");
  await address.selectOption(addressId!);
  await page.getByLabel("Termin gotowości").fill("2026-12-01T15:00");
  await page.getByRole("button", { name: "30 g", exact: true }).click();
  await page
    .getByRole("combobox", { name: "Produkt 1", exact: true })
    .selectOption({ label: "Produkt testowy A" });
  await page.getByLabel("Ilość 1").fill("100");
  await page
    .getByRole("button", { name: "Zatwierdź do realizacji", exact: true })
    .click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await page.getByRole("button", { name: "Zamknij szczegóły" }).click();
  await page.getByRole("button", { name: /^Produkcja/ }).click();
  const report = page
    .getByRole("button", { name: "Zgłoś opakowania", disabled: false })
    .first();
  await expect(report).toBeVisible();
  await report.click();
  const units = page.getByRole("dialog").getByLabel("Wyprodukowane opakowania");
  await expect(units).toBeVisible();
  await expect(units).not.toHaveAttribute("max", /.+/);
  await units.fill("9999");
  await expect(units).toHaveValue("9999");
});
