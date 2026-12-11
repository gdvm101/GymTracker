const kilograms = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 });

export const formatWeight = value => kilograms.format(value);
