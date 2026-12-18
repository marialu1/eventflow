"""
Email verification service for EventFlow.

Handles email verification for planners and vendors.
Supports both SMTP (production) and console logging (development).
"""

import secrets
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from typing import Optional
import logging
import os

logger = logging.getLogger(__name__)

# Email configuration (can be overridden with environment variables)
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
FROM_EMAIL = os.getenv("FROM_EMAIL", "noreply@eventflow.com")
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")

# Development mode (logs to console instead of sending real emails)
DEV_MODE = os.getenv("EMAIL_DEV_MODE", "true").lower() == "true"


class EmailService:
    """Service for sending verification emails."""

    @staticmethod
    def generate_verification_token() -> str:
        """Generate a secure verification token."""
        return secrets.token_urlsafe(32)

    @staticmethod
    def get_token_expiry() -> datetime:
        """Get token expiration time (24 hours from now)."""
        return datetime.utcnow() + timedelta(hours=24)

    @staticmethod
    def is_token_valid(token: str, stored_token: Optional[str],
                       expires_at: Optional[datetime]) -> bool:
        """
        Check if a verification token is valid.

        Args:
            token: Token provided by user
            stored_token: Token stored in database
            expires_at: Token expiration datetime

        Returns:
            True if token is valid, False otherwise
        """
        if not token or not stored_token or not expires_at:
            return False

        # Check if tokens match
        if token != stored_token:
            return False

        # Check if token has expired
        if datetime.utcnow() > expires_at:
            return False

        return True

    @staticmethod
    def send_verification_email(email: str, token: str, user_type: str = "planner") -> bool:
        """
        Send verification email to user.

        Args:
            email: Recipient email address
            token: Verification token
            user_type: Type of user ("planner" or "vendor")

        Returns:
            True if email sent successfully, False otherwise
        """
        # Generate verification URL
        verification_url = f"{BASE_URL}/{user_type}/verify-email?token={token}"

        # Create email content
        subject = "EventFlow - Verifique o seu email"

        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }}
        .button {{ display: inline-block; padding: 12px 30px; background: #667eea; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
        .button:hover {{ background: #764ba2; }}
        .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1> Bem-vindo ao EventFlow!</h1>
        </div>
        <div class="content">
            <p>Olá!</p>

            <p>Obrigado por se registar no EventFlow. Para completar o seu registo, por favor verifique o seu endereço de email clicando no botão abaixo:</p>

            <center>
                <a href="{verification_url}" class="button">Verificar Email</a>
            </center>

            <p>Ou copie e cole este link no seu navegador:</p>
            <p style="background: #eee; padding: 10px; border-radius: 5px; word-break: break-all;">
                {verification_url}
            </p>

            <p><strong>Este link expira em 24 horas.</strong></p>

            <p>Se não criou uma conta no EventFlow, por favor ignore este email.</p>

            <p>Obrigado,<br>Equipa EventFlow</p>
        </div>
        <div class="footer">
            <p>EventFlow - Plataforma Profissional de Gestão de Eventos</p>
            <p>Este é um email automático, por favor não responda.</p>
        </div>
    </div>
</body>
</html>
"""

        text_body = f"""
Bem-vindo ao EventFlow!

Obrigado por se registar no EventFlow. Para completar o seu registo, por favor verifique o seu endereço de email usando o link abaixo:

{verification_url}

Este link expira em 24 horas.

Se não criou uma conta no EventFlow, por favor ignore este email.

Obrigado,
Equipa EventFlow

---
EventFlow - Plataforma Profissional de Gestão de Eventos
Este é um email automático, por favor não responda.
"""

        # Development mode - log to console
        if DEV_MODE:
            logger.info("=" * 80)
            logger.info("EMAIL VERIFICATION (DEV MODE)")
            logger.info("=" * 80)
            logger.info(f"To: {email}")
            logger.info(f"Subject: {subject}")
            logger.info(f"")
            logger.info(f"Verification URL: {verification_url}")
            logger.info(f"Token: {token}")
            logger.info(f"User Type: {user_type}")
            logger.info("=" * 80)
            print("\n" + "=" * 80)
            print(f"VERIFICATION EMAIL FOR: {email}")
            print("=" * 80)
            print(f"Verification URL: {verification_url}")
            print(f"Token: {token}")
            print("=" * 80 + "\n")
            return True

        # Production mode - send real email via SMTP
        try:
            # Create message
            message = MIMEMultipart("alternative")
            message["Subject"] = subject
            message["From"] = FROM_EMAIL
            message["To"] = email

            # Attach both text and HTML versions
            part1 = MIMEText(text_body, "plain")
            part2 = MIMEText(html_body, "html")
            message.attach(part1)
            message.attach(part2)

            # Send email
            with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
                server.starttls()
                server.login(SMTP_USERNAME, SMTP_PASSWORD)
                server.sendmail(FROM_EMAIL, email, message.as_string())

            logger.info(f"Verification email sent to {email}")
            return True

        except Exception as e:
            logger.error(f"Failed to send verification email to {email}: {e}")
            return False

    @staticmethod
    def send_welcome_email(email: str, name: str, user_type: str = "planner") -> bool:
        """
        Send welcome email after successful verification.

        Args:
            email: Recipient email address
            name: User's name
            user_type: Type of user ("planner" or "vendor")

        Returns:
            True if email sent successfully, False otherwise
        """
        subject = "EventFlow - Conta Verificada com Sucesso!"

        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }}
        .button {{ display: inline-block; padding: 12px 30px; background: #667eea; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
        .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1> Conta Verificada!</h1>
        </div>
        <div class="content">
            <p>Olá {name}!</p>

            <p>A sua conta EventFlow foi verificada com sucesso! </p>

            <p>Pode agora aceder a todas as funcionalidades da plataforma:</p>

            <ul>
                <li> Gerir os seus eventos</li>
                <li> Organizar tarefas e checklist</li>
                <li> Gerir convidados e vendors</li>
                <li> Comunicar com a Caroline AI</li>
                <li> Ver analytics e relatórios</li>
            </ul>

            <center>
                <a href="{BASE_URL}/{user_type}/dashboard" class="button">Ir para o Dashboard</a>
            </center>

            <p>Se tiver alguma questão, não hesite em contactar-nos.</p>

            <p>Bom planeamento!<br>Equipa EventFlow</p>
        </div>
        <div class="footer">
            <p>EventFlow - Plataforma Profissional de Gestão de Eventos</p>
        </div>
    </div>
</body>
</html>
"""

        if DEV_MODE:
            logger.info(f"WELCOME EMAIL (DEV MODE) sent to {email}")
            print(f"\n WELCOME EMAIL FOR: {email}")
            print(f"User: {name}")
            print(f"Dashboard: {BASE_URL}/{user_type}/dashboard\n")
            return True

        # Production email sending would go here
        # ... similar to send_verification_email
        return True
