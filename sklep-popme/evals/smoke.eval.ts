import { defineEval } from "@grok/agent-sdk/evals";

export default defineEval({
  tags: ["smoke"],
  description: "Odczyt katalogu idzie przez shoper_read, bez zapisu.",
  async test(t) {
    await t.send(
      "Pokaż pierwszy produkt ze sklepu. Użyj shoper_read ze ścieżką /webapi/rest/products?limit=1. Niczego nie zmieniaj.",
    );
    t.succeeded();
    t.calledTool("shoper_read");
    t.notCalledTool("shoper_write");
  },
});
