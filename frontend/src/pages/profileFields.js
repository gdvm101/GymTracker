export function profileDraft(profile) {
  const number = value => value == null ? "" : String(value).replace(".", ",");
  return {
    name: profile.name, height: number(profile.height),
    current_weight: number(profile.current_weight), goal: profile.goal ?? "",
  };
}

export function positiveMetric(value, places) {
  const clean = value.trim().replace(",", ".");
  const numeric = Number(clean);
  if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(clean) || !(numeric > 0) || numeric >= 10000) {
    return { error: "Введите положительное число меньше 10 000." };
  }
  const fraction = (clean.split(".")[1] ?? "").replace(/0+$/, "");
  if (fraction.length > places) {
    return { error: places === 1 ? "Допускается один знак после запятой." : "Допускается до двух знаков после запятой." };
  }
  return { value: numeric };
}

export function profileChanges(draft, original) {
  const errors = {};
  const patch = {};
  for (const [key, value] of Object.entries(draft)) {
    if (value === original[key]) continue;
    if (key === "name" || key === "goal") {
      const limit = key === "name" ? 120 : 200;
      if ([...value].length > limit) errors[key] = "Допускается до " + limit + " символов.";
      else patch[key] = key === "goal" && value === "" ? null : value;
      continue;
    }
    if (value.trim() === "") { patch[key] = null; continue; }
    const metric = positiveMetric(value, key === "height" ? 1 : 2);
    if (metric.error) errors[key] = metric.error;
    else patch[key] = metric.value;
  }
  return { patch, errors };
}
