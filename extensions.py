"""Flask eklentileri."""

from flask_wtf.csrf import CSRFProtect

# Her POST formunda gizli csrf_token alani zorunlu olur (sahte istek korumasi).
csrf = CSRFProtect()


def eklentileri_baslat(app):
    csrf.init_app(app)
