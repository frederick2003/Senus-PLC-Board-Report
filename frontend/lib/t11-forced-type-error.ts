// DO NOT MERGE: spec 002 T11 (AC-16). A deliberate type error, so the Frontend stage fails at
// `tsc` and the `Jenkins` check must name that stage. A second commit fixes it, and the check
// must turn green. This branch and PR are deleted afterwards.
export const t11ForcedTypeError: number = "not a number";
