import { apiRequest } from "./apiClient";
import { toSessionShape } from "./normalizers";

export async function getAccountSummary() {
  const response = await apiRequest("/account/summary");

  return toSessionShape({
    ...(response?.account || {}),
    plan_code: response?.plan?.code || response?.account?.plan_code,
    plan: response?.plan?.name || response?.account?.plan_code,
    company_name: response?.account?.company_name,
    remaining_generations: response?.remaining_generations,
  });
}

export async function getPlans() {
  const response = await apiRequest("/plans", { requiresAuth: false });

  return (response?.items || []).map((plan) => ({
    id: plan.code,
    code: plan.code,
    name: plan.name,
    generations: plan.included_generations,
    monthlyPrice: plan.price_rub,
    extraPrice: plan.overage_price_rub,
    isActive: plan.is_active,
  }));
}
