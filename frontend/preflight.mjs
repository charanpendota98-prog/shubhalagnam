import { assertPortFree } from "./pixel_gate.mjs";
const port = Number(process.env.PORT || 3020);
const r = await assertPortFree(port);
if (!r.free) { console.error("PREFLIGHT FAILED: " + r.reason); process.exit(2); }
console.log("preflight ok: port " + port + " free");
