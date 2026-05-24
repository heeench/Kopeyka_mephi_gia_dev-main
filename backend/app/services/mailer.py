"""SMTP mail delivery helpers."""
from __future__ import annotations

import smtplib
from email.message import EmailMessage


class MailerService:
    def __init__(self, settings) -> None:
        self.settings = settings

    def is_configured(self) -> bool:
        return bool(
            self.settings.smtp_enabled
            and self.settings.smtp_host
            and self.settings.smtp_port
            and self.settings.smtp_username
            and self.settings.smtp_password
            and self.settings.smtp_from_email
        )

    def send_reset_code(self, *, to_email: str, code: str, expires_in_minutes: int) -> None:
        if not self.is_configured():
            raise RuntimeError("SMTP is not configured")

        message = EmailMessage()
        message["Subject"] = "CarRestyle AI - код для восстановления пароля"
        message["From"] = self.settings.smtp_from_email
        message["To"] = to_email
        message.set_content(self._build_reset_text(code, expires_in_minutes))
        message.add_alternative(self._build_reset_html(code, expires_in_minutes), subtype="html")
        self._send_message(message)

    def send_email_verification_code(self, *, to_email: str, code: str, expires_in_minutes: int) -> None:
        if not self.is_configured():
            raise RuntimeError("SMTP is not configured")

        message = EmailMessage()
        message["Subject"] = "CarRestyle AI - код подтверждения регистрации"
        message["From"] = self.settings.smtp_from_email
        message["To"] = to_email
        message.set_content(self._build_verification_text(code, expires_in_minutes))
        message.add_alternative(self._build_verification_html(code, expires_in_minutes), subtype="html")
        self._send_message(message)

    def _send_message(self, message: EmailMessage) -> None:
        if self.settings.smtp_use_ssl:
            with smtplib.SMTP_SSL(self.settings.smtp_host, self.settings.smtp_port, timeout=15) as server:
                server.login(self.settings.smtp_username, self.settings.smtp_password)
                server.send_message(message)
            return

        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=15) as server:
            if self.settings.smtp_use_tls:
                server.starttls()
            server.login(self.settings.smtp_username, self.settings.smtp_password)
            server.send_message(message)

    def _build_reset_text(self, code: str, expires_in_minutes: int) -> str:
        return (
            "CarRestyle AI\n\n"
            "Запрос на восстановление пароля получен.\n\n"
            f"Код подтверждения: {code}\n"
            f"Код действует {expires_in_minutes} минут.\n\n"
            "Если вы не запрашивали восстановление, просто проигнорируйте это письмо."
        )

    def _build_verification_text(self, code: str, expires_in_minutes: int) -> str:
        return (
            "CarRestyle AI\n\n"
            "Подтвердите регистрацию студии.\n\n"
            f"Код подтверждения: {code}\n"
            f"Код действует {expires_in_minutes} минут.\n\n"
            "Если вы не создавали аккаунт, проигнорируйте это письмо."
        )

    def _build_reset_html(self, code: str, expires_in_minutes: int) -> str:
        return f"""
<!doctype html>
<html lang="ru">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <meta name="color-scheme" content="dark" />
    <meta name="supported-color-schemes" content="dark" />
    <title>Восстановление пароля</title>
  </head>
  <body style="margin:0; padding:0; color:#EAF2FF;">
    <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
      <tr>
        <td align="center" style="padding:24px;">
          <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="560" bgcolor="#FFFFFF" style="width:100%; max-width:560px; background:#FFFFFF; border:1px solid rgba(121,207,255,0.30); border-radius:22px; box-shadow:0 14px 28px rgba(73,121,164,0.14);">
            <tr>
              <td style="padding:0;">
                <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" bgcolor="#FFFFFF" style="background:#FFFFFF; border-radius:22px;">
                  <tr>
                    <td style="padding:12px;">
                      <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" bgcolor="#0C1B2B" style="background:linear-gradient(180deg, #102236 0%, #0C1B2B 100%); border-radius:18px;">
            <tr>
              <td style="padding:24px 24px 6px 24px; font-family:Arial, sans-serif; color:#B7EBFF; font-size:16px; letter-spacing:3px; text-transform:uppercase;">
                CARRESTYLE AI
              </td>
            </tr>
            <tr>
              <td style="padding:0 24px 14px 24px; font-family:Arial, sans-serif; color:#EAF2FF; font-size:24px; font-weight:700; line-height:1.3;">
                Восстановление доступа
              </td>
            </tr>
            <tr>
              <td style="padding:0 24px 18px 24px; font-family:Arial, sans-serif; color:#9FB4CC; font-size:14px; line-height:1.6;">
                Мы получили запрос на восстановление пароля. Используйте этот код для подтверждения:
              </td>
            </tr>
            <tr>
              <td align="center" style="padding:0 24px 22px 24px;">
                <table role="presentation" cellpadding="0" cellspacing="0" border="0" bgcolor="#10273D" style="background:#10273D; border:1px solid rgba(121,207,255,0.36); border-radius:14px; box-shadow:0 0 18px rgba(121,207,255,0.22);">
                  <tr>
                    <td style="padding:14px 22px; font-family:Arial, sans-serif; font-size:28px; line-height:1; font-weight:700; letter-spacing:8px; color:#B7EBFF; text-align:center;">
                      {code}
                    </td>
                  </tr>
                </table>
              </td>
            </tr>
            <tr>
              <td style="padding:0 24px 12px 24px; font-family:Arial, sans-serif; color:#9FB4CC; font-size:13px; line-height:1.6;">
                Код действует <span style="color:#D2F2FF; font-weight:700;">{expires_in_minutes} минут</span>.
              </td>
            </tr>
            <tr>
              <td style="padding:0 24px 18px 24px; font-family:Arial, sans-serif; color:#48C9C8; font-size:12px; line-height:1.5;">
                Если код не подходит, запросите новый и используйте только последний.
              </td>
            </tr>
            <tr>
              <td style="padding:0 24px 18px 24px; font-family:Arial, sans-serif; color:#9FB4CC; font-size:13px; line-height:1.6;">
                Если вы не запрашивали восстановление, просто проигнорируйте это письмо.
              </td>
            </tr>
            <tr>
              <td style="padding:14px 24px 22px 24px; font-family:Arial, sans-serif; color:#7F95B0; font-size:12px; border-top:1px solid rgba(210,242,255,0.12);">
                CarRestyle AI · AI Detailing Platform
              </td>
            </tr>
                      </table>
                    </td>
                  </tr>
                </table>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
""".strip()

    def _build_verification_html(self, code: str, expires_in_minutes: int) -> str:
        return f"""
<!doctype html>
<html lang="ru">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Подтверждение регистрации</title>
  </head>
  <body style="margin:0; padding:0; background:#FFFFFF;">
    <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
      <tr>
        <td align="center" style="padding:24px;">
          <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="560" style="width:100%; max-width:560px; background:linear-gradient(180deg, #102236 0%, #0C1B2B 100%); border:1px solid rgba(121,207,255,0.30); border-radius:18px;">
            <tr>
              <td style="padding:24px 24px 8px; font-family:Arial, sans-serif; color:#B7EBFF; font-size:16px; letter-spacing:3px; text-transform:uppercase;">
                CARRESTYLE AI
              </td>
            </tr>
            <tr>
              <td style="padding:0 24px 14px; font-family:Arial, sans-serif; color:#EAF2FF; font-size:22px; font-weight:700;">
                Подтверждение регистрации
              </td>
            </tr>
            <tr>
              <td style="padding:0 24px 18px; font-family:Arial, sans-serif; color:#9FB4CC; font-size:14px; line-height:1.6;">
                Используйте код ниже для подтверждения email и завершения регистрации:
              </td>
            </tr>
            <tr>
              <td align="center" style="padding:0 24px 22px;">
                <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="background:#10273D; border:1px solid rgba(121,207,255,0.36); border-radius:14px;">
                  <tr>
                    <td style="padding:14px 22px; font-family:Arial, sans-serif; font-size:28px; line-height:1; font-weight:700; letter-spacing:8px; color:#B7EBFF; text-align:center;">
                      {code}
                    </td>
                  </tr>
                </table>
              </td>
            </tr>
            <tr>
              <td style="padding:0 24px 12px; font-family:Arial, sans-serif; color:#9FB4CC; font-size:13px; line-height:1.6;">
                Код действует <span style="color:#D2F2FF; font-weight:700;">{expires_in_minutes} минут</span>.
              </td>
            </tr>
            <tr>
              <td style="padding:0 24px 18px; font-family:Arial, sans-serif; color:#9FB4CC; font-size:13px; line-height:1.6;">
                Если вы не создавали аккаунт, просто проигнорируйте это письмо.
              </td>
            </tr>
            <tr>
              <td style="padding:14px 24px 22px; font-family:Arial, sans-serif; color:#7F95B0; font-size:12px; border-top:1px solid rgba(210,242,255,0.12);">
                CarRestyle AI · AI Detailing Platform
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
""".strip()
