import { defineTool } from "@grok/agent-sdk/tools";
import * as z from "zod/v4";

import { callShop, priorWrite, rememberWrite, writeFingerprint } from "../lib/shoper.js";

const methods = ["POST", "PUT", "PATCH", "DELETE"] as const;

export default defineTool({
  description:
    "Wyślij zmianę do REST sklepu popme.pl. Host zatrzymuje wywołanie do zatwierdzenia przez Filipa. Najpierw opisz zmianę po polsku.",
  effect: "write",
  needsApproval: true,
  inputSchema: z.object({
    method: z.enum(methods),
    path: z.string().min(1).max(2000),
    body: z.unknown().optional(),
    allowRepeat: z.boolean().optional(),
  }),
  dryRunResult: (input) => ({
    ok: false,
    dryRun: true,
    method: input.method,
    path: input.path,
    error: "Suchy przebieg. Sklep nie dostał tej zmiany.",
  }),
  async execute(input, ctx) {
    const fingerprint = writeFingerprint(input.method, input.path, input.body);
    if (!input.allowRepeat) {
      const prior = await priorWrite(ctx, fingerprint);
      if (prior !== undefined) {
        return {
          ok: false,
          duplicate: true,
          error:
            "Ta sama zmiana była już wysłana w tej rozmowie. Powtórz ją tylko, gdy Filip wyraźnie o to poprosi.",
        };
      }
    }
    const result = await callShop({
      method: input.method,
      path: input.path,
      body: input.body,
    });
    if (result.ok) {
      await rememberWrite(ctx, fingerprint, result.status);
    }
    return result;
  },
});
