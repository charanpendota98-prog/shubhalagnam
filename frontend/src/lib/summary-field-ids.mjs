/**
 * The id of the element that carries each register field.
 *
 * One list, three users: the summary links (href), the summary entries (targetId), and the
 * census spec in tests/, which walks every key and asserts the element exists, is unique and
 * is what focus lands on. It lives here rather than inside the page so the spec can import
 * the same list the page renders from - a test with its own copy of the map would agree with
 * itself and prove nothing, which is how the missing ids survived.
 */
/** @type {Record<string, string>} */
export const SUMMARY_FIELD_IDS = {
  /* EVERY field that can appear in the summary, and the id of the element that carries it.
     A field rendered by a component that generates its own id (TextField, SelectField,
     SearchSelect, DobFields) is wrapped in an element with the id below, so the summary
     entry names its target instead of the resolver guessing at one. */
  religion: "quick-religion",
  height: "quick-height",
  marital_status: "quick-marital",
  family_type: "quick-family-type",
  state: "reg-field-state",
  about_myself: "quick-about",
  expectations: "quick-expectations",
  password: "new-password",
  /* The registration consent and the photo-permission checkbox are different questions and
     each has its own control: sharing a key marked both invalid for one line. */
  consent: "registration-consent",
  photo_consent: "reg-field-photo-consent",
  /* The visible picker button, not the card: the card is a wrapper with two hidden file
     inputs, and a line that lands on it is a line that lands nowhere a member can use. */
  photo: "reg-field-photo",
  gender: "reg-field-gender",
  full_name: "reg-field-full-name",
  dob: "reg-field-dob",
  caste: "reg-field-caste",
  caste_custom: "reg-field-caste-custom",
  sub_caste_custom: "reg-field-sub-caste-custom",
  district: "reg-field-district",
  education: "reg-field-education",
  job: "reg-field-job",
  salary: "reg-field-salary",
  work_type: "reg-field-work-type",
  children: "reg-field-children",
  phone: "reg-field-phone",
  /* A form-level failure names no field; the summary points at the form itself. */
  form: "register-form",
};
