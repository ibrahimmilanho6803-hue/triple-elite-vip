"""Configuration commune des tests : aucun accès réseau, aucun secret, données jetables."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Dossier de données jetable, défini AVANT l'import de config (qui lit DATA_DIR).
_DATA = tempfile.mkdtemp(prefix="tev_tests_")
os.environ["DATA_DIR"] = _DATA
os.environ["TEV_NO_DOTENV"] = "1"       # jamais le .env d'un développeur pendant les tests
os.environ["PAIEMENT_MANUEL"] = "0"       # le parcours PayDunya est testé tel quel ; le mode manuel a ses propres tests
for var in ("ODDS_API_KEY", "ANTHROPIC_API_KEY", "DATABASE_URL", "PAYDUNYA_MASTER_KEY",
            "PAYDUNYA_PRIVATE_KEY", "PAYDUNYA_TOKEN", "PAYDUNYA_MODE", "PAYDUNYA_TEST_MASTER_KEY",
            "PAYDUNYA_TEST_PRIVATE_KEY", "PAYDUNYA_TEST_TOKEN", "PAYDUNYA_TEST_EMAILS", "GMAIL_MDP", "GMAIL_EMAIL",
            "EMAIL_SENDER", "BREVO_API_KEY", "SECRET_KEY", "SMTP_HOST", "SMTP_PORT", "MIN_LEG_ODDS", "GENRE_REPEAT_PENALTY", "AI_SEES_MARKET", "ODDS_BOOKMAKER"):
    os.environ.pop(var, None)
os.environ.setdefault("LOG_LEVEL", "WARNING")


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _aucun_appel_a_thesportsdb(monkeypatch):
    """Aucun test n'interroge TheSportsDB. Un GenerationService créé sans source de matchs injectée (matchday_source) ne
    trouve rien, au lieu d'aller sur le réseau : refresh_matchday le prend pour une panne et n'en conclut rien."""
    import generation_service

    def refuse():
        raise RuntimeError("accès réseau interdit pendant les tests")

    monkeypatch.setattr(generation_service.GenerationService, "_real_matchday", staticmethod(refuse))
