"""Testes unitários para configuração persistente e migração legada."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from robo_polare.config import AppConfig, carregar_config, salvar_config
from robo_polare.paths import get_config_path
from robo_polare.security import DPAPI_PREFIX


class TestConfig(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmpdir.name)
        self._env_patch = patch.dict(
            os.environ, {"ROBO_POLARE_APPDATA": str(self.tmp_path / "appdata")}
        )
        self._env_patch.start()

    def tearDown(self) -> None:
        self._env_patch.stop()
        self._tmpdir.cleanup()

    def test_save_and_load_encrypts_secrets_on_disk(self) -> None:
        cfg = AppConfig(
            usuario="joao.silva",
            senha="MinhaSenhaSecreta!123",
            matricula="1234567",
            plano_id="9901",
            plano_texto="Plano 2026 — Homologado",
            plano_href="https://polare.ifrs.edu.br/polare/planos-individuais/9901/entregas/new?previousLink=meus-planos",
            gemini_api_key="AIzaSyFakeKeyParaTeste",
            emails_institucionais=["joao@ifrs.edu.br"],
            setor="TI",
            onboarding_concluido=True,
            janela_largura=1020,
            janela_altura=760,
            janela_maximizada=False,
        )
        destino = salvar_config(cfg)
        self.assertEqual(destino, get_config_path())
        self.assertTrue(destino.exists())

        bruto = json.loads(destino.read_text(encoding="utf-8"))
        self.assertTrue(bruto["senha"].startswith(DPAPI_PREFIX))
        self.assertNotEqual(bruto["senha"], cfg.senha)
        self.assertTrue(bruto["gemini_api_key"].startswith(DPAPI_PREFIX))
        self.assertNotEqual(bruto["gemini_api_key"], cfg.gemini_api_key)

        carregado = carregar_config()
        self.assertEqual(carregado, cfg)

    def test_load_ignores_unknown_keys(self) -> None:
        destino = get_config_path()
        destino.write_text(
            json.dumps(
                {
                    "usuario": "maria",
                    "senha": "legacy_plain_password",
                    "campo_desconhecido": "valor",
                }
            ),
            encoding="utf-8",
        )
        cfg = carregar_config()
        self.assertEqual(cfg.usuario, "maria")
        self.assertEqual(cfg.senha, "legacy_plain_password")

    def test_legacy_config_migration_keeps_legacy_and_encrypts_new(self) -> None:
        legado = self.tmp_path / "config_acesso.json"
        dados_legados = {
            "usuario": "servidor.ifrs",
            "senha": "SenhaLegada!99",
            "gemini_api_key": "GeminiLegadoKey",
            "matricula": "7654321",
        }
        legado.write_text(json.dumps(dados_legados), encoding="utf-8")

        cfg = carregar_config(caminho_legado=legado)
        self.assertEqual(cfg.usuario, "servidor.ifrs")
        self.assertEqual(cfg.senha, "SenhaLegada!99")
        self.assertEqual(cfg.gemini_api_key, "GeminiLegadoKey")
        self.assertEqual(cfg.matricula, "7654321")
        self.assertFalse(cfg.onboarding_concluido)

        novo_arquivo = get_config_path()
        self.assertTrue(novo_arquivo.exists())
        bruto_novo = json.loads(novo_arquivo.read_text(encoding="utf-8"))
        self.assertTrue(bruto_novo["senha"].startswith(DPAPI_PREFIX))
        self.assertNotIn("SenhaLegada!99", bruto_novo["senha"])
        self.assertTrue(bruto_novo["gemini_api_key"].startswith(DPAPI_PREFIX))
        self.assertNotIn("GeminiLegadoKey", bruto_novo["gemini_api_key"])

        # Arquivo legado permanece intacto
        self.assertEqual(
            json.loads(legado.read_text(encoding="utf-8")), dados_legados
        )


if __name__ == "__main__":
    unittest.main()
