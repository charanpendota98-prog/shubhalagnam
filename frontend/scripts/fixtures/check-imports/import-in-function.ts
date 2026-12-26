/* An import inside a function body: the anchor git picks does not have to be a named
 * import next time, so the rule is bracket depth and not "the register case". */
export function loadBloodGroups() {
  import { BLOOD_GROUPS } from "./register-options.mjs";
  return BLOOD_GROUPS;
}
