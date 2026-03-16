from django.core.mail import send_mail
from django.conf import settings


def send_email(user_email: str, subject: str, message: str) -> bool:
    """
    Send an email using Django's email backend.
    
    :param user_email: Recipient email address
    :param subject: Email subject
    :param message: Email body
    :return: True if email sent successfully, False otherwise
    """
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user_email],
            fail_silently=False,
        )
        return True
    except Exception as e:
        print(f"Email sending failed: {e}")
        return False


def registration_email_template(username: str, email: str, password: str, login_link: str) -> tuple[str, str]:
    """
    Generate registration email template to notify admin of a new user.
    
    :return: Tuple of (subject, message)
    """
    subject = f"New User Registration: {username}"

    message = f"""
Hello Admin,

A new user has registered in the system. Details are as follows:

👤 Username: {username}
📧 Email: {email}
🔑 Password: {password}

Login link: {login_link}

Please review and ensure the user updates their password after first login.

— Automated System Notification
"""

    return subject, message
