import os
from dotenv import load_dotenv

# load .env variables
load_dotenv()

def obfuscate_email(email: str) -> str:
    """
    Obfuscate email address for development.
    Example:
      john.doe@example.com -> john.doe+example.com@dev.local
    """
    domain = "dev.local"
    if "@" not in email:
        raise ValueError(f"Invalid email: {email}")
    local, _, orig_domain = email.partition("@")
    return f"{local}+{orig_domain}@{domain}"
