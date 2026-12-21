"""SubsidySaathi - find the government schemes you can get, in your language. By Ibtidaa Tech."""

from pathlib import Path

APP_NAME = "SubsidySaathi"
APP_VERSION = "1.0.0"
REPO_URL = "https://github.com/khurramrashidd/1_subsidy-awareness-app"
APP_URL = "https://one-subsidy-awareness-app.onrender.com"

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
FONTS = ROOT / "assets" / "fonts"
STATIC = ROOT / "static"

COMPANY = {
    "name": "Ibtidaa Tech",
    "tagline": "From Beginning to Impact",
    "mission": "Ibtidaa Tech builds sustainable, AI-powered products as a service, "
    "turning meaningful ideas into real-world impact.",
    "website": "https://ibtidaatech.com",
    "email": "ibtidaatech@gmail.com",
    "linkedin": "https://www.linkedin.com/company/ibtidaatech/",
    "youtube": "https://www.youtube.com/@IbtidaaTech",
    "instagram": "https://www.instagram.com/ibtidaatech/",
    "whatsapp": "https://whatsapp.com/channel/0029Vb6R2Pq0wajovObeUw1d",
}
AUTHOR = {
    "name": "Khurram Rashid",
    "github": "https://github.com/khurramrashidd",
    "linkedin": "https://www.linkedin.com/in/khurramrashidd",
}


def create_app(test_config: dict | None = None):
    from .web import create_app as _create

    return _create(test_config)
