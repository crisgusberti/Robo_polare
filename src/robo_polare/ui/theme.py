"""Tema visual, tipografia e helpers compartilhados da UI do Robô Polare."""

from __future__ import annotations

import tkinter as tk
from typing import Any

import customtkinter as ctk

from robo_polare.paths import get_resource_path

# Paleta moderna inspirada no IFRS (slate/navy + emerald + sky)
BG_APP = "#0f172a"
BG_CARD = "#1e293b"
BG_CARD_ALT = "#263449"
BG_INPUT = "#0b1220"
BORDER_SUBTLE = "#334155"
BORDER_STRONG = "#475569"

TEXT_PRIMARY = "#f8fafc"
TEXT_SECONDARY = "#cbd5e1"
TEXT_MUTED = "#94a3b8"

PRIMARY = "#059669"
PRIMARY_HOVER = "#047857"
PRIMARY_BRIGHT = "#10b981"

SECONDARY = "#0284c7"
SECONDARY_HOVER = "#0369a1"
SECONDARY_BRIGHT = "#38bdf8"

WARNING = "#f59e0b"
WARNING_BG = "#422006"
ERROR = "#e11d48"
ERROR_HOVER = "#be123c"
ERROR_BG = "#4c0519"
SUCCESS_BG = "#064e3b"

NEUTRAL_BTN = "#334155"
NEUTRAL_BTN_HOVER = "#475569"

FONT_FAMILY = "Segoe UI"


def configurar_tema() -> None:
    """Configura o tema global escuro do CustomTkinter."""
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("green")


def fonte(tamanho: int = 13, peso: str = "normal") -> ctk.CTkFont:
    """Cria uma fonte Segoe UI padronizada."""
    return ctk.CTkFont(family=FONT_FAMILY, size=tamanho, weight=peso)


def aplicar_icone(window: tk.Misc) -> None:
    """Aplica assets/icon.ico com segurança em janelas CTk / CTkToplevel."""
    try:
        icone = get_resource_path("assets/icon.ico")
        if icone.exists():
            window.iconbitmap(str(icone))
    except Exception:
        pass


def centralizar_janela(
    window: tk.Wm,
    largura: int,
    altura: int,
    parent: tk.Misc | None = None,
) -> None:
    """Centraliza uma janela na tela ou em relação à janela pai."""
    try:
        window.update_idletasks()
        if parent is not None and parent.winfo_exists():
            px = parent.winfo_rootx()
            py = parent.winfo_rooty()
            pw = parent.winfo_width()
            ph = parent.winfo_height()
            x = max(0, px + (pw - largura) // 2)
            y = max(0, py + (ph - altura) // 2)
        else:
            sw = window.winfo_screenwidth()
            sh = window.winfo_screenheight()
            x = max(0, (sw - largura) // 2)
            y = max(0, (sh - altura) // 2)
        window.geometry(f"{largura}x{altura}+{x}+{y}")
    except Exception:
        window.geometry(f"{largura}x{altura}")


def criar_card(parent: Any, **kwargs: Any) -> ctk.CTkFrame:
    """Cria um card visual padronizado com borda sutil."""
    defaults: dict[str, Any] = {
        "fg_color": BG_CARD,
        "corner_radius": 14,
        "border_width": 1,
        "border_color": BORDER_SUBTLE,
    }
    defaults.update(kwargs)
    return ctk.CTkFrame(parent, **defaults)


def mostrar_modal_2fa(parent: tk.Misc, mensagem: str) -> bool:
    """Exibe modal bloqueante (no main thread) para confirmação de 2FA/verificação."""
    confirmado = [False]
    dialog = ctk.CTkToplevel(parent)
    dialog.title("Verificação Adicional (2FA)")
    dialog.configure(fg_color=BG_APP)
    dialog.resizable(False, False)
    aplicar_icone(dialog)
    dialog.transient(parent)
    dialog.grab_set()
    centralizar_janela(dialog, 520, 270, parent)

    card = criar_card(dialog)
    card.pack(fill="both", expand=True, padx=18, pady=18)

    ctk.CTkLabel(
        card,
        text="🔐  Verificação de segurança solicitada",
        font=fonte(16, "bold"),
        text_color=WARNING,
        anchor="w",
    ).pack(fill="x", padx=20, pady=(18, 8))

    ctk.CTkLabel(
        card,
        text=mensagem,
        font=fonte(13),
        text_color=TEXT_SECONDARY,
        justify="left",
        wraplength=440,
        anchor="w",
    ).pack(fill="x", padx=20, pady=(0, 18))

    btn_row = ctk.CTkFrame(card, fg_color="transparent")
    btn_row.pack(fill="x", padx=20, pady=(4, 18))

    def _confirmar() -> None:
        confirmado[0] = True
        dialog.destroy()

    def _cancelar() -> None:
        confirmado[0] = False
        dialog.destroy()

    dialog.protocol("WM_DELETE_WINDOW", _cancelar)

    ctk.CTkButton(
        btn_row,
        text="Cancelar",
        width=110,
        height=38,
        fg_color=NEUTRAL_BTN,
        hover_color=NEUTRAL_BTN_HOVER,
        font=fonte(13),
        command=_cancelar,
    ).pack(side="left")

    ctk.CTkButton(
        btn_row,
        text="Já concluí a verificação, continuar!",
        height=38,
        fg_color=PRIMARY,
        hover_color=PRIMARY_HOVER,
        font=fonte(13, "bold"),
        command=_confirmar,
    ).pack(side="right")

    dialog.focus_force()
    parent.wait_window(dialog)
    return confirmado[0]
