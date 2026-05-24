import { apiRequest } from "./apiClient";

export async function createBillingCheckout({ planCode, returnUrl }) {
  return apiRequest("/billing/checkout", {
    method: "POST",
    body: {
      plan_code: planCode,
      return_url: returnUrl,
    },
  });
}

export async function getBillingPaymentStatus(paymentId) {
  return apiRequest(`/billing/payments/${paymentId}`);
}
