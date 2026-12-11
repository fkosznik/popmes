import { defineTool } from "@grok/agent-sdk/tools";
import * as z from "zod/v4";

import { callShop } from "../lib/shoper.js";

export default defineTool({
  description:
    "Odczytaj zasób REST sklepu popme.pl. Ścieżka musi zaczynać się od /webapi/rest/. To narzędzie tylko czyta.",
  effect: "read",
  inputSchema: z.object({
    path: z.string().min(1).max(2000),
  }),
  async execute({ path }) {
    return callShop({ method: "GET", path });
  },
});
