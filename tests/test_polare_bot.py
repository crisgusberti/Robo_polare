"""Testes unitários para robo_polare.polare_bot."""

from __future__ import annotations

import pathlib
import unittest
from unittest.mock import MagicMock, patch

from selenium.common.exceptions import WebDriverException

from robo_polare import polare_bot


class TestCriarDriver(unittest.TestCase):
    def test_auto_faz_fallback_para_edge_quando_chrome_falha(self) -> None:
        mock_edge_driver = MagicMock(name="edge_driver")
        logs: list[str] = []

        with (
            patch("robo_polare.polare_bot.webdriver.Chrome") as mock_chrome,
            patch(
                "robo_polare.polare_bot.webdriver.Edge",
                return_value=mock_edge_driver,
            ) as mock_edge,
        ):
            mock_chrome.side_effect = WebDriverException("Chrome não encontrado")
            driver = polare_bot.criar_driver("auto", log_cb=logs.append)

        self.assertIs(driver, mock_edge_driver)
        mock_chrome.assert_called_once()
        mock_edge.assert_called_once()
        self.assertTrue(any("Edge" in msg for msg in logs))


class TestFazerLoginSSO(unittest.TestCase):
    def _preparar_driver_sso(self) -> MagicMock:
        driver = MagicMock()
        driver.current_url = "https://polare.ifrs.edu.br/polare/dashboard"
        driver.find_element.return_value = MagicMock()
        return driver

    def test_detecta_multiplos_vinculos(self) -> None:
        driver = self._preparar_driver_sso()
        driver.execute_script.return_value = [
            {
                "texto": "Servidor - Campus Bento",
                "href": "https://polare.ifrs.edu.br/polare/vinculos/uuid-1",
            },
            {
                "texto": "Coordenador - Curso X",
                "href": "https://polare.ifrs.edu.br/polare/vinculos/uuid-2",
            },
        ]

        with (
            patch("robo_polare.polare_bot.WebDriverWait") as mock_wait_cls,
            patch("robo_polare.polare_bot.time.sleep"),
        ):
            mock_wait_cls.return_value.until.return_value = MagicMock()
            resultado = polare_bot.fazer_login_sso(
                driver,
                url_polare="https://polare.ifrs.edu.br/polare/",
                usuario="servidor.teste",
                senha="segredo",
            )

        self.assertFalse(resultado.vinculo_unico)
        self.assertEqual(len(resultado.vinculos), 2)
        self.assertEqual(resultado.vinculos[0].texto, "Servidor - Campus Bento")
        self.assertEqual(
            resultado.vinculos[1].href,
            "https://polare.ifrs.edu.br/polare/vinculos/uuid-2",
        )

    def test_detecta_vinculo_unico_dashboard(self) -> None:
        driver = self._preparar_driver_sso()
        driver.execute_script.side_effect = [[], True]
        driver.find_elements.return_value = []

        with (
            patch("robo_polare.polare_bot.WebDriverWait") as mock_wait_cls,
            patch("robo_polare.polare_bot.time.sleep"),
        ):
            mock_wait_cls.return_value.until.return_value = MagicMock()
            resultado = polare_bot.fazer_login_sso(
                driver,
                url_polare="https://polare.ifrs.edu.br/polare/",
                usuario="servidor.teste",
                senha="segredo",
            )

        self.assertTrue(resultado.vinculo_unico)
        self.assertEqual(resultado.vinculos, [])

    def test_detecta_credenciais_invalidas_no_sso(self) -> None:
        driver = MagicMock()
        driver.current_url = "https://sso.ifrs.edu.br/login"
        driver.find_element.return_value = MagicMock()
        driver.execute_script.return_value = True

        with (
            patch("robo_polare.polare_bot.WebDriverWait") as mock_wait_cls,
            patch("robo_polare.polare_bot.time.sleep"),
        ):
            mock_wait_cls.return_value.until.return_value = MagicMock()
            with self.assertRaises(RuntimeError) as ctx:
                polare_bot.fazer_login_sso(
                    driver,
                    url_polare="https://polare.ifrs.edu.br/polare/",
                    usuario="servidor.teste",
                    senha="errada",
                )

        self.assertIn("incorretos", str(ctx.exception).lower())

    def test_detecta_erro_500_no_servidor_sso(self) -> None:
        driver = MagicMock()
        driver.current_url = "https://autenticacao.ifrs.edu.br/authz-server/login/cas?ticket=ST-1"
        driver.title = "HTTP Status 500 – Internal Server Error"
        driver.page_source = "<h1>HTTP Status 500 – Internal Server Error</h1>"
        driver.find_element.return_value = MagicMock()
        driver.execute_script.return_value = False

        with (
            patch("robo_polare.polare_bot.WebDriverWait") as mock_wait_cls,
            patch("robo_polare.polare_bot.time.sleep"),
        ):
            mock_wait_cls.return_value.until.return_value = MagicMock()
            with self.assertRaises(RuntimeError) as ctx:
                polare_bot.fazer_login_sso(
                    driver,
                    url_polare="https://polare.ifrs.edu.br/polare/",
                    usuario="servidor.teste",
                    senha="correta",
                )

        self.assertIn("erro 500", str(ctx.exception).lower())


class TestNavegarParaNovaEntrega(unittest.TestCase):
    def test_lanca_erro_claro_quando_nao_ha_plano_ativo(self) -> None:
        driver = MagicMock()
        driver.find_elements.return_value = []
        wait = MagicMock()

        with self.assertRaises(RuntimeError) as ctx:
            polare_bot.navegar_para_nova_entrega(driver, wait)

        mensagem = str(ctx.exception)
        self.assertIn("Nenhum Plano Individual ativo", mensagem)
        self.assertIn("+ Cadastrar entrega", mensagem)


class TestSemDadosPessoaisHardcoded(unittest.TestCase):
    def test_polare_bot_nao_contem_identificadores_pessoais(self) -> None:
        caminho = pathlib.Path(polare_bot.__file__)
        conteudo = caminho.read_text(encoding="utf-8")
        for identificador in ("2011656", "1569", "5438", "21127"):
            self.assertNotIn(
                identificador,
                conteudo,
                f"Identificador pessoal hardcoded encontrado em polare_bot.py: {identificador}",
            )


if __name__ == "__main__":
    unittest.main()
