from __future__ import annotations
import unittest
from app.neural.privacy import DataSensitivity, classify_sensitivity, select_text_provider
from app.neural.providers import ModelUnavailableError

class Local:
    provider_id = "ollama"

class Remote:
    provider_id = "openai_compatible"
    def __init__(self, fallback=None): self.fallback = fallback

class PrivacyRoutingTests(unittest.TestCase):
    def test_public_keeps_remote(self):
        remote=Remote(Local()); self.assertIs(select_text_provider(remote,"Explique fotossíntese."),remote)
    def test_password_uses_local(self):
        local=Local(); self.assertIs(select_text_provider(Remote(local),"senha"),local)
    def test_api_key_uses_local(self):
        local=Local(); self.assertIs(select_text_provider(Remote(local),"minha API key"),local)
    def test_cpf_is_sensitive(self):
        self.assertEqual(classify_sensitivity("proteger meu CPF"),DataSensitivity.SENSITIVE)
    def test_remote_only_fails_closed(self):
        with self.assertRaises(ModelUnavailableError): select_text_provider(Remote(),"meu token privado")
    def test_local_provider_remains_available(self):
        local=Local(); self.assertIs(select_text_provider(local,"senha e credencial"),local)
    def test_accents_are_normalized(self):
        self.assertEqual(classify_sensitivity("dados bancários"),DataSensitivity.SENSITIVE)

if __name__ == "__main__": unittest.main()
