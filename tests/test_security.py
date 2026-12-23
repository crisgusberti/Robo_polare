"""Testes unitários para criptografia DPAPI em robo_polare.security."""

from __future__ import annotations

import unittest

from robo_polare.security import DPAPI_PREFIX, desproteger_segredo, proteger_segredo


class TestSecurityDPAPI(unittest.TestCase):
    def test_roundtrip_dpapi(self) -> None:
        segredo = "S3nh@-Sup3r_Segura!#çãé"
        cifrado = proteger_segredo(segredo)
        self.assertTrue(cifrado.startswith(DPAPI_PREFIX))
        self.assertNotIn(segredo, cifrado)
        self.assertEqual(desproteger_segredo(cifrado), segredo)

    def test_empty_strings(self) -> None:
        self.assertEqual(proteger_segredo(""), "")
        self.assertEqual(desproteger_segredo(""), "")

    def test_proteger_idempotency(self) -> None:
        cifrado = proteger_segredo("minha_api_key_123")
        cifrado_novamente = proteger_segredo(cifrado)
        self.assertEqual(cifrado, cifrado_novamente)
        self.assertEqual(desproteger_segredo(cifrado_novamente), "minha_api_key_123")

    def test_plaintext_fallback_migration(self) -> None:
        texto_legado = "senha_em_texto_plano"
        self.assertEqual(desproteger_segredo(texto_legado), texto_legado)

    def test_corrupted_dpapi_returns_empty(self) -> None:
        self.assertEqual(desproteger_segredo(DPAPI_PREFIX + "!!!invalido!!!"), "")


if __name__ == "__main__":
    unittest.main()
