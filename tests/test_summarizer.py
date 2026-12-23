"""Testes unitários para activitywatch e summarizer."""

from __future__ import annotations

from datetime import datetime
import unittest

from robo_polare.activitywatch import (
    calcular_periodo,
    filtrar_privacidade_eventos,
    sugerir_chave_periodo_padrao,
)
from robo_polare.config import AppConfig
from robo_polare.summarizer import montar_prompt_gemini, resumir_localmente


class TestPeriodoActivityWatch(unittest.TestCase):
    def test_sugerir_chave_periodo_padrao_segunda_e_sexta(self) -> None:
        segunda = datetime(2026, 12, 21, 9, 0, 0)  # weekday() == 0
        terca = datetime(2026, 12, 22, 10, 0, 0)  # weekday() == 1
        sexta = datetime(2026, 12, 25, 16, 30, 0)  # weekday() == 4

        self.assertEqual(sugerir_chave_periodo_padrao(segunda), "semana_passada")
        self.assertEqual(sugerir_chave_periodo_padrao(terca), "semana_passada")
        self.assertEqual(sugerir_chave_periodo_padrao(sexta), "semana_atual")

    def test_calcular_periodo_sincroniza_titulo_e_limites(self) -> None:
        segunda = datetime(2026, 12, 21, 9, 15, 0)
        p_auto_seg = calcular_periodo("auto", ref=segunda)
        self.assertEqual(p_auto_seg.chave, "semana_passada")
        self.assertEqual(p_auto_seg.inicio, datetime(2026, 12, 14, 0, 0, 0))
        self.assertEqual(p_auto_seg.fim, datetime(2026, 12, 20, 23, 59, 59))
        self.assertEqual(p_auto_seg.titulo_entrega, "Tarefas da semana de 14/12 a 18/12")
        self.assertEqual(p_auto_seg.data_fim_str, "21/12/2026")

        sexta = datetime(2026, 12, 25, 17, 0, 0)
        p_auto_sex = calcular_periodo("auto", ref=sexta)
        self.assertEqual(p_auto_sex.chave, "semana_atual")
        self.assertEqual(p_auto_sex.inicio, datetime(2026, 12, 21, 0, 0, 0))
        self.assertEqual(p_auto_sex.fim, sexta)
        self.assertEqual(p_auto_sex.titulo_entrega, "Tarefas da semana de 21/12 a 25/12")
        self.assertEqual(p_auto_sex.data_fim_str, "25/12/2026")

        p_custom = calcular_periodo(
            "personalizado",
            inicio_custom=datetime(2026, 12, 1, 0, 0, 0),
            fim_custom=datetime(2026, 12, 10, 23, 59, 59),
            ref=sexta,
        )
        self.assertEqual(p_custom.chave, "personalizado")
        self.assertEqual(p_custom.titulo_entrega, "Tarefas de 01/12 a 10/12")


class TestFiltroPrivacidade(unittest.TestCase):
    def test_remove_pessoais_e_preserva_institucionais(self) -> None:
        eventos = [
            {"minutos": 5, "duracao_seg": 300, "app": "LockApp.exe", "title": "Windows Default Lock Screen"},
            {"minutos": 12, "duracao_seg": 720, "app": "zapfast.exe", "title": "Conversa pessoal"},
            {"minutos": 8, "duracao_seg": 480, "app": "chrome.exe", "title": "Caixa de entrada - pessoa@gmail.com - Google Chrome"},
            {"minutos": 3, "duracao_seg": 180, "app": "chrome.exe", "title": "Google Password Manager - Google Chrome"},
            {"minutos": 2, "duracao_seg": 120, "app": "explorer.exe", "title": ""},
            {"minutos": 15, "duracao_seg": 900, "app": "chrome.exe", "title": "servidor@ifrs.edu.br - E-mail Institucional - Google Chrome"},
            {"minutos": 25, "duracao_seg": 1500, "app": "chrome.exe", "title": "SIGAA - Sistema Integrado - Google Chrome"},
            {"minutos": 10, "duracao_seg": 600, "app": "chrome.exe", "title": "GLPI 45678 - Ajuste de acesso - Google Chrome"},
            {"minutos": 30, "duracao_seg": 1800, "app": "chrome.exe", "title": "Meet: Reunião de Setor - Google Chrome"},
        ]

        filtrados = filtrar_privacidade_eventos(eventos)
        titulos = [ev["title"] for ev in filtrados]

        self.assertEqual(len(filtrados), 4)
        self.assertTrue(any("ifrs.edu.br" in t for t in titulos))
        self.assertTrue(any("SIGAA" in t for t in titulos))
        self.assertTrue(any("GLPI" in t for t in titulos))
        self.assertTrue(any("Meet:" in t for t in titulos))


class TestSummarizer(unittest.TestCase):
    def test_montar_prompt_gemini_sem_dados_hardcoded(self) -> None:
        cfg = AppConfig(
            setor="Coordenação de Gestão de Pessoas",
            emails_institucionais=["cgp@ifrs.edu.br"],
            usar_padrao_glpi=True,
            usar_padrao_meet=True,
            usar_padrao_chat=True,
        )
        prompt = montar_prompt_gemini("[10 min] chrome.exe - SIGAA - Google Chrome", cfg)
        prompt_low = prompt.lower()

        self.assertIn("coordenação de gestão de pessoas", prompt_low)
        self.assertIn("cgp@ifrs.edu.br", prompt_low)
        self.assertNotIn("cristian", prompt_low)
        self.assertNotIn("2011656", prompt_low)
        self.assertNotIn("proen.registros", prompt_low)

    def test_resumir_localmente_glpi_meet_chat_e_formato(self) -> None:
        cfg = AppConfig(
            emails_institucionais=["cgp@ifrs.edu.br"],
            usar_padrao_glpi=True,
            usar_padrao_meet=True,
            usar_padrao_chat=True,
        )
        eventos = [
            {"minutos": 20, "duracao_seg": 1200, "app": "chrome.exe", "title": "GLPI 12345 - Emissão de declaração - Google Chrome"},
            {"minutos": 10, "duracao_seg": 600, "app": "chrome.exe", "title": "GLPI 12345 - Emissão de declaração - Google Chrome"},
            {"minutos": 45, "duracao_seg": 2700, "app": "chrome.exe", "title": "Meet: Alinhamento Mensal CGP - Google Chrome"},
            {"minutos": 15, "duracao_seg": 900, "app": "chrome.exe", "title": "SIGAA - Módulo de Frequência - Google Chrome"},
            {"minutos": 5, "duracao_seg": 300, "app": "chrome.exe", "title": "Maria Silva - Google Chat - Google Chrome"},
            {"minutos": 8, "duracao_seg": 480, "app": "chrome.exe", "title": "João Souza - Google Chat - Google Chrome"},
            {"minutos": 4, "duracao_seg": 240, "app": "chrome.exe", "title": "Maria Silva - Google Chat - Google Chrome"},
        ]

        resumo = resumir_localmente(eventos, cfg)
        linhas = [ln for ln in resumo.splitlines() if ln.strip()]

        self.assertTrue(all(ln.startswith("- ") and ln.endswith(";") for ln in linhas))
        self.assertIn("cgp@ifrs.edu.br", linhas[0])
        self.assertEqual(sum(1 for ln in linhas if "GLPI 12345" in ln), 1)
        self.assertIn("- Meet - Alinhamento Mensal CGP;", linhas)
        self.assertTrue(any("SIGAA - Módulo de Frequência" in ln for ln in linhas))
        self.assertEqual(
            linhas[-1],
            "- Chat - Atendimentos na semana: 2 conversas/salas institucionais;",
        )


if __name__ == "__main__":
    unittest.main()
