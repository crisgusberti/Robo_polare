"""Ponto de entrada principal do Robô Polare (GUI e modo silencioso agendado)."""

from __future__ import annotations

import argparse
import sys

from robo_polare.config import carregar_config
from robo_polare.paths import APP_NAME, APP_VERSION, registrar_log
from robo_polare.scheduler import enviar_notificacao_windows
from robo_polare.summarizer import executar_coleta_e_resumo


def executar_modo_silencioso() -> int:
    """Executa coleta e resumo automáticos sem abrir a interface gráfica."""
    registrar_log("=== Iniciando coleta semanal automática (modo silencioso) ===")
    try:
        cfg = carregar_config()
        periodo, linhas = executar_coleta_e_resumo(
            cfg,
            chave_periodo="auto",
            log_cb=registrar_log,
        )
        total = len(linhas)
        msg = (
            f"{total} tarefas consolidadas ({periodo.titulo_entrega})! "
            "Abra o Robô Polare para revisar e lançar."
        )
        registrar_log(msg)
        enviar_notificacao_windows("Robô Polare — Tarefas Prontas!", msg)
        return 0
    except Exception as exc:
        erro_msg = f"Falha na coleta automática: {exc}"
        registrar_log(erro_msg)
        try:
            enviar_notificacao_windows(
                "Robô Polare — Atenção na Coleta",
                f"Não foi possível concluir a coleta automática: {exc}",
            )
        except Exception:
            pass
        return 1


def main(argv: list[str] | None = None) -> int:
    """Analisa argumentos CLI e inicia o modo apropriado."""
    parser = argparse.ArgumentParser(
        prog=APP_NAME,
        description="Robô Polare — Automação de Entregas IFRS",
    )
    parser.add_argument(
        "--exportar-silencioso",
        action="store_true",
        help="Executa coleta e resumo do ActivityWatch em segundo plano e notifica no Windows.",
    )
    parser.add_argument(
        "--versao",
        action="store_true",
        help="Exibe a versão atual do aplicativo e encerra.",
    )
    parser.add_argument(
        "--testar-navegador",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args(argv)

    if args.versao:
        if sys.stdout is not None:
            print(f"{APP_NAME} {APP_VERSION}")
        return 0

    if args.testar_navegador:
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options as ChromeOptions

            opts = ChromeOptions()
            opts.add_argument("--headless=new")
            drv = webdriver.Chrome(options=opts)
            nome = drv.capabilities.get("browserName", "chrome")
            drv.get("about:blank")
            drv.quit()
            registrar_log(f"TESTE_NAVEGADOR_OK: {nome}")
            return 0
        except Exception as exc:
            registrar_log(f"TESTE_NAVEGADOR_ERRO: {exc}")
            return 1

    if args.exportar_silencioso:
        return executar_modo_silencioso()

    from robo_polare.ui.app import AppRoboPolare

    app = AppRoboPolare()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
