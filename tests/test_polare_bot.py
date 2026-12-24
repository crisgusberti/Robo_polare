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
        driver.execute_script.return_value = []
        wait = MagicMock()

        with self.assertRaises(RuntimeError) as ctx:
            polare_bot.navegar_para_nova_entrega(driver, wait)

        mensagem = str(ctx.exception)
        self.assertIn("Nenhum Plano Individual ativo", mensagem)
        self.assertIn("+ Cadastrar entrega", mensagem)

    def test_navega_direto_para_plano_individual_escolhido(self) -> None:
        driver = MagicMock()
        driver.current_url = "https://polare.ifrs.edu.br/polare/home"
        driver.find_elements.return_value = []
        wait = MagicMock()

        polare_bot.navegar_para_nova_entrega(
            driver,
            wait,
            plano_id="8801",
            plano_texto="Plano 2026 — Homologado (Código 8801)",
        )

        driver.get.assert_called_once_with(
            "https://polare.ifrs.edu.br/polare/planos-individuais/8801/entregas/new?previousLink=meus-planos"
        )
        wait.until.assert_called_once()


class TestPlanosIndividuais(unittest.TestCase):
    def test_extrai_e_prioriza_planos_homologados(self) -> None:
        driver = MagicMock()
        driver.current_url = "https://polare.ifrs.edu.br/polare/planos-individuais/meus-planos"
        driver.execute_script.return_value = [
            {
                "id_plano": "701",
                "href": "https://polare.ifrs.edu.br/polare/planos-individuais/view/701?previousLink=meus-planos",
                "link_txt": "2024",
                "card_txt": "Finalizado 2024",
                "status": "Finalizado",
            },
            {
                "id_plano": "902",
                "href": "https://polare.ifrs.edu.br/polare/planos-individuais/view/902?previousLink=meus-planos",
                "link_txt": "2026",
                "card_txt": "Homologado 2026",
                "status": "Homologado",
            },
        ]

        planos = polare_bot.descobrir_planos_individuais(driver)
        self.assertEqual(len(planos), 2)
        self.assertEqual(planos[0].id_plano, "902")
        self.assertEqual(planos[0].texto, "Plano 2026 — Homologado")
        self.assertNotIn("Código", planos[0].texto)
        self.assertEqual(
            planos[0].href,
            "https://polare.ifrs.edu.br/polare/planos-individuais/902/entregas/new?previousLink=meus-planos",
        )
        self.assertEqual(planos[1].id_plano, "701")
        self.assertEqual(planos[1].texto, "Plano 2024 — Finalizado")

    def test_desambigua_planos_com_mesmo_rotulo_sem_codigo(self) -> None:
        driver = MagicMock()
        driver.current_url = "https://polare.ifrs.edu.br/polare/planos-individuais/meus-planos"
        driver.execute_script.return_value = [
            {
                "id_plano": "901",
                "href": "https://polare.ifrs.edu.br/polare/planos-individuais/view/901?previousLink=meus-planos",
                "link_txt": "2026",
                "card_txt": "Homologado 2026",
                "status": "Homologado",
            },
            {
                "id_plano": "902",
                "href": "https://polare.ifrs.edu.br/polare/planos-individuais/view/902?previousLink=meus-planos",
                "link_txt": "2026",
                "card_txt": "Homologado 2026",
                "status": "Homologado",
            },
        ]

        planos = polare_bot.descobrir_planos_individuais(driver)
        self.assertEqual(len(planos), 2)
        self.assertEqual(planos[0].texto, "Plano 2026 — Homologado")
        self.assertEqual(planos[1].texto, "Plano 2026 — Homologado (2)")
        self.assertNotIn("Código", planos[0].texto)
        self.assertNotIn("Código", planos[1].texto)

    def test_sessao_recarrega_ao_trocar_vinculo_e_plano(self) -> None:
        sessao = polare_bot.SessaoDescobertaPolare()
        sessao.driver = MagicMock()
        sessao.driver.current_url = "https://polare.ifrs.edu.br/polare/home"
        sessao.wait = MagicMock()
        sessao.resultado_login = polare_bot.ResultadoLoginPolare(
            vinculo_unico=False,
            vinculos=[
                polare_bot.VinculoPolare("Vínculo A", "https://polare.ifrs.edu.br/polare/vinculos/uuid-a"),
                polare_bot.VinculoPolare("Vínculo B", "https://polare.ifrs.edu.br/polare/vinculos/uuid-b"),
            ],
        )

        with (
            patch("robo_polare.polare_bot._selecionar_vinculo") as mock_sel_vinc,
            patch("robo_polare.polare_bot.descobrir_planos_individuais") as mock_desc_planos,
            patch("robo_polare.polare_bot.navegar_para_nova_entrega") as mock_nav_entrega,
            patch("robo_polare.polare_bot._ler_opcoes_select", return_value=[polare_bot.OpcaoSelect("10", "Proc A")]),
            patch("robo_polare.polare_bot.time.sleep"),
        ):
            mock_desc_planos.return_value = [
                polare_bot.PlanoPolare("801", "Plano 2026 — Homologado (Código 801)", "https://polare.ifrs.edu.br/polare/planos-individuais/801/entregas/new", "Homologado"),
                polare_bot.PlanoPolare("802", "Plano 2025 — Homologado (Código 802)", "https://polare.ifrs.edu.br/polare/planos-individuais/802/entregas/new", "Homologado"),
            ]
            sessao.carregar_planos("https://polare.ifrs.edu.br/polare/vinculos/uuid-a", "Vínculo A")
            sessao.carregar_processos(plano_id="801")
            # Troca para outro plano do mesmo vínculo: deve navegar novamente!
            sessao.carregar_processos(plano_id="802")
            # Troca para o segundo vínculo: deve selecionar o novo vínculo!
            sessao.carregar_planos("https://polare.ifrs.edu.br/polare/vinculos/uuid-b", "Vínculo B")

        self.assertEqual(mock_sel_vinc.call_count, 2)
        self.assertEqual(mock_nav_entrega.call_count, 2)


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
