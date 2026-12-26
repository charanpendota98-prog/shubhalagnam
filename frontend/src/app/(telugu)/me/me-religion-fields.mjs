/**
 * Which religion-specific profile fields /me may show.
 *
 * Cherry's registration rule: religion is asked first, a Muslim member never sees
 * Hindu-only fields, and the mirror of that is that a Hindu member must not be
 * asked for a sect or a church. The biodata page gates its panel on
 * `religion === "Muslim"` / `"Christian"`; /me had no gate at all and rendered all
 * five religion fields for every member.
 *
 * A saved value is always shown even when the religion does not match, because
 * hiding a field that already holds text would strand it: the member could not
 * see, correct or clear it. Absent value plus a different religion means hidden.
 */

export const MUSLIM_FIELDS = ["islamic_sect", "islamic_jamath", "namaz_status"];
export const CHRISTIAN_FIELDS = ["christian_denomination", "church_name", "baptism_status"];

const filled = (values, key) => String((values || {})[key] ?? "").trim() !== "";

export function religionFieldsVisible(religion, values = {}) {
  const r = String(religion ?? "").trim().toLowerCase();
  return {
    muslim: r === "muslim" || MUSLIM_FIELDS.some((key) => filled(values, key)),
    christian: r === "christian" || CHRISTIAN_FIELDS.some((key) => filled(values, key)),
  };
}
