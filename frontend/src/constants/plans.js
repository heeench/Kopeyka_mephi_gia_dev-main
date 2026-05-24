export const planCatalog = [
  {
    id: "base",
    code: "city_start",
    name: "City Start",
    generations: 200,
    monthlyPrice: 12000,
    extraPrice: 60,
  },
  {
    id: "standard",
    code: "street_pro",
    name: "Street Pro",
    generations: 400,
    monthlyPrice: 20000,
    extraPrice: 50,
  },
  {
    id: "max",
    code: "track_max",
    name: "Track Max",
    generations: 1000,
    monthlyPrice: 40000,
    extraPrice: 40,
  },
  {
    id: "trial",
    code: "trial",
    name: "Trial",
    generations: 5,
    monthlyPrice: 0,
    extraPrice: 0,
  },
  {
    id: "free",
    code: "free",
    name: "Free",
    generations: 5,
    monthlyPrice: 0,
    extraPrice: 0,
  },
];

export const connectablePlanCatalog = planCatalog.filter(
  (plan) => plan.monthlyPrice > 0 && plan.code !== "trial" && plan.code !== "free"
);

export function getPlanByName(name) {
  return planCatalog.find((plan) => plan.name === name) || planCatalog[0];
}

export function getPlanByCode(code) {
  return planCatalog.find((plan) => plan.code === code) || null;
}

export function getPlanByCodeOrName(value) {
  return getPlanByCode(value) || getPlanByName(value);
}

export function getPlanDisplayName(value) {
  return getPlanByCodeOrName(value)?.name || value || "Trial";
}

export function formatRub(value) {
  return `${new Intl.NumberFormat("ru-RU").format(value)} р`;
}
