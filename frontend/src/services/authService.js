import { apiRequest, createApiError, getStoredToken, setStoredToken } from "./apiClient";
import { toSessionShape } from "./normalizers";

function extractSessionPayload(response) {
  if (!response || typeof response !== "object") {
    return null;
  }

  return response.session || response.data?.session || response.user || response;
}

function extractAccessToken(response) {
  if (!response || typeof response !== "object") {
    return "";
  }

  return response.accessToken || response.access_token || response.data?.accessToken || "";
}

export async function restoreSession() {
  if (!getStoredToken()) {
    return null;
  }

  try {
    const response = await apiRequest("/auth/session");
    return toSessionShape(response);
  } catch (error) {
    if (error.status === 401) {
      setStoredToken("");
      return null;
    }

    throw error;
  }
}

export async function signIn(payload) {
  const response = await apiRequest("/auth/login", {
    method: "POST",
    requiresAuth: false,
    body: {
      email: payload.email?.trim().toLowerCase(),
      password: payload.password,
    },
  });

  const token = extractAccessToken(response);
  const session = toSessionShape(extractSessionPayload(response));

  if (!token || !session?.userId) {
    throw createApiError("Сервер вернул неполные данные авторизации.", 500, "AUTH_RESPONSE_INVALID");
  }

  setStoredToken(token);
  return session;
}

export async function signUp(payload) {
  const response = await apiRequest("/auth/register", {
    method: "POST",
    requiresAuth: false,
    body: {
      first_name: payload.firstName?.trim(),
      last_name: payload.lastName?.trim(),
      company_name: payload.companyName?.trim(),
      email: payload.email?.trim().toLowerCase(),
      phone: payload.phone?.trim(),
      password: payload.password,
    },
  });

  if (response?.email_verification_required || response?.emailVerificationRequired) {
    return {
      verificationRequired: true,
      message: response.message || "Registration successful. Please verify your email.",
      email: payload.email?.trim().toLowerCase(),
      expiresInSeconds:
        response.expiresInSeconds ??
        response.expires_in_seconds ??
        900,
      account: response.account || null,
    };
  }

  const token = extractAccessToken(response);
  const session = toSessionShape(extractSessionPayload(response));

  if (!token || !session?.userId) {
    throw createApiError("Сервер вернул неполные данные регистрации.", 500, "AUTH_RESPONSE_INVALID");
  }

  setStoredToken(token);
  return session;
}

export async function requestEmailVerification(payload) {
  const response = await apiRequest("/auth/email/verify/request", {
    method: "POST",
    requiresAuth: false,
    body: {
      email: payload.email?.trim().toLowerCase(),
    },
  });

  return {
    message: response.message || "Verification code sent",
    expiresInSeconds:
      response.expiresInSeconds ??
      response.expires_in_seconds ??
      900,
    emailVerificationRequired:
      response.emailVerificationRequired ??
      response.email_verification_required ??
      true,
  };
}

export async function confirmEmailVerification(payload) {
  const response = await apiRequest("/auth/email/verify/confirm", {
    method: "POST",
    requiresAuth: false,
    body: {
      email: payload.email?.trim().toLowerCase(),
      code: payload.code?.trim(),
    },
  });

  const token = extractAccessToken(response);
  const session = toSessionShape(extractSessionPayload(response));

  if (!token || !session?.userId) {
    throw createApiError("Сервер вернул неполные данные подтверждения email.", 500, "AUTH_RESPONSE_INVALID");
  }

  setStoredToken(token);
  return {
    message: response.message || "Email verified",
    session,
  };
}

export async function signOut() {
  try {
    await apiRequest("/auth/logout", { method: "POST" });
  } catch (error) {
    if (error?.status !== 401) {
      throw error;
    }
  } finally {
    setStoredToken("");
  }
}

export async function requestPasswordReset(payload) {
  const response = await apiRequest("/auth/password/reset/request", {
    method: "POST",
    requiresAuth: false,
    body: {
      email: payload.email?.trim().toLowerCase(),
    },
  });

  return {
    debugCode: response.debugCode || response.debug_code || "",
    expiresInSeconds:
      response.expiresInSeconds ??
      response.expires_in_seconds ??
      0,
  };
}

export async function verifyPasswordResetCode(payload) {
  const response = await apiRequest("/auth/password/reset/verify", {
    method: "POST",
    requiresAuth: false,
    body: {
      email: payload.email?.trim().toLowerCase(),
      code: payload.code?.trim(),
    },
  });

  return {
    ok: true,
    resetToken: response.resetToken || response.reset_token || "",
    expiresInSeconds:
      response.expiresInSeconds ??
      response.expires_in_seconds ??
      0,
  };
}

export async function completePasswordReset(payload) {
  const nextPassword = payload.newPassword ?? payload.password;
  const nextPasswordConfirmation =
    payload.newPasswordConfirmation ?? payload.passwordConfirmation;

  if (nextPassword !== nextPasswordConfirmation) {
    throw createApiError("Подтверждение пароля не совпадает.", 422, "PASSWORD_CONFIRMATION_MISMATCH");
  }

  const body = {
    reset_token: payload.resetToken,
    password: nextPassword,
    password_confirmation: nextPasswordConfirmation,
  };

  return apiRequest("/auth/password/reset/confirm", {
    method: "POST",
    requiresAuth: false,
    body,
  });
}

export async function changePasswordWithCodeFlow(payload) {
  const email = payload.email?.trim().toLowerCase();
  const code = payload.code?.trim();

  if (!email) {
    throw createApiError("Не удалось определить email аккаунта.", 422, "EMAIL_REQUIRED");
  }

  const verification = await verifyPasswordResetCode({ email, code });

  return completePasswordReset({
    resetToken: verification.resetToken,
    newPassword: payload.newPassword ?? payload.password,
    newPasswordConfirmation:
      payload.newPasswordConfirmation ?? payload.passwordConfirmation,
  });
}

export async function changePassword(payload) {
  if (!payload.currentPassword?.trim()) {
    throw createApiError("Введите текущий пароль.", 422, "CURRENT_PASSWORD_REQUIRED");
  }

  if (payload.newPassword !== payload.newPasswordConfirmation) {
    throw createApiError("Подтверждение пароля не совпадает.", 422, "PASSWORD_CONFIRMATION_MISMATCH");
  }

  return apiRequest("/auth/password/change", {
    method: "POST",
    body: {
      current_password: payload.currentPassword,
      new_password: payload.newPassword,
      new_password_confirmation: payload.newPasswordConfirmation,
    },
  });
}
