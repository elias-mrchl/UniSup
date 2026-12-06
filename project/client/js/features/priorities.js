// Turns "themes that matter to me" (criteria groups A-H) into C-engine preferences.
// Works for any criterion added later: it only relies on value_type and higher_is_better.
import { store } from "../core/store.js";

export const WEIGHTS = { low: 0.5, normal: 1, high: 2 };

function prefsForCriterion(criterion, weight) {
  if (criterion.value_type === "boolean") return { code: criterion.code, target_bool: true, weight };
  if (criterion.value_type === "numeric" && Number(criterion.higher_is_better) !== 0) {
    return { code: criterion.code, weight };
  }
  return null;
}

/**
 * @param {Set<string>|Map<string, number>} groups group codes (weight 2) or code -> weight
 * @returns {Array<object>} preferences payload for /api/search or /api/preferences
 */
export function preferencesForGroups(groups) {
  const weights = groups instanceof Map ? groups : new Map([...groups].map((code) => [code, WEIGHTS.high]));
  const prefs = [];
  store.groups.forEach((group) => {
    const weight = weights.get(group.code);
    if (!weight) return;
    group.criteria.forEach((criterion) => {
      const pref = prefsForCriterion(criterion, weight);
      if (pref) prefs.push(pref);
    });
  });
  return prefs;
}

function groupOfCriterion() {
  const map = new Map();
  store.groups.forEach((group) => group.criteria.forEach((c) => map.set(c.code, group.code)));
  return map;
}

/** Saved weight level per group code: "low" | "normal" | "high". */
export function savedGroupLevels() {
  const levels = new Map(store.groups.map((g) => [g.code, "normal"]));
  const owner = groupOfCriterion();
  (store.preferences?.preferences || []).forEach((pref) => {
    const code = owner.get(pref.code);
    if (!code) return;
    if (pref.weight >= 1.5) levels.set(code, "high");
    else if (pref.weight < 1) levels.set(code, "low");
  });
  return levels;
}

/** Groups the signed-in student marked as mattering a lot. */
export function savedPriorityGroups() {
  const result = new Set();
  savedGroupLevels().forEach((level, code) => {
    if (level === "high") result.add(code);
  });
  return result;
}
