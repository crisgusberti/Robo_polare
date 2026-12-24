"""Tema visual, tipografia e helpers compartilhados da UI do Robô Polare."""

from __future__ import annotations

import ctypes
import re
import sys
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


def limpar_rotulo_plano(texto: str) -> str:
    """Remove sufixo legado '(Código XXXX)' de rótulos de Plano Individual."""
    return re.sub(r"\s*\(C[óo]digo\s+\d+\)\s*$", "", (texto or "").strip()).strip()


def aplicar_barra_titulo_escura(window: tk.Misc) -> None:
    """Força barra de título escura no Windows (inclusive em janelas CTkToplevel)."""
    if not sys.platform.startswith("win"):
        return

    def _aplicar() -> None:
        try:
            if not window.winfo_exists():
                return
            wid = window.winfo_id()
            hwnd = ctypes.windll.user32.GetAncestor(wid, 2)  # GA_ROOT = 2
            if not hwnd:
                hwnd = ctypes.windll.user32.GetParent(wid) or wid

            dwmapi = ctypes.windll.dwmapi
            dark_val = ctypes.c_int(1)
            # DWMWA_USE_IMMERSIVE_DARK_MODE = 20 (fallback 19 para builds antigos do Win10)
            res = dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(dark_val), ctypes.sizeof(dark_val)
            )
            if res != 0:
                dwmapi.DwmSetWindowAttribute(
                    hwnd, 19, ctypes.byref(dark_val), ctypes.sizeof(dark_val)
                )

            # DWMWA_CAPTION_COLOR = 35 (Win11): #1e293b em BGR = 0x003B291E
            caption_color = ctypes.c_int(0x003B291E)
            dwmapi.DwmSetWindowAttribute(
                hwnd, 35, ctypes.byref(caption_color), ctypes.sizeof(caption_color)
            )
        except Exception:
            pass

    try:
        window.update_idletasks()
    except Exception:
        pass
    _aplicar()
    try:
        window.after(60, _aplicar)
        window.after(220, _aplicar)
    except Exception:
        pass


def aplicar_icone(window: tk.Misc) -> None:
    """Aplica assets/icon.ico com segurança em janelas CTk / CTkToplevel."""
    try:
        icone = get_resource_path("assets/icon.ico")
        if icone.exists():
            window.iconbitmap(str(icone))
    except Exception:
        pass


class _WinRect(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


def obter_area_util_tela(window: tk.Misc) -> tuple[int, int, int, int, float]:
    """Retorna ``(x, y, largura_fisica, altura_fisica, escala_ctk)`` da área útil do monitor."""
    escala = 1.0
    try:
        fn_escala = getattr(window, "_get_window_scaling", None)
        if callable(fn_escala):
            escala = float(fn_escala() or 1.0)
    except Exception:
        escala = 1.0
    if escala <= 0.2:
        escala = 1.0

    if sys.platform.startswith("win"):
        try:
            rect = _WinRect()
            # SPI_GETWORKAREA = 48 (desconta automaticamente a barra de tarefas do Windows)
            ok = ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)
            w = int(rect.right - rect.left)
            h = int(rect.bottom - rect.top)
            if ok and w >= 400 and h >= 300:
                return (int(rect.left), int(rect.top), w, h, escala)
        except Exception:
            pass

    sw = max(640, int(window.winfo_screenwidth()))
    sh = max(480, int(window.winfo_screenheight()) - 48)
    return (0, 0, sw, sh, escala)


def ajustar_minsize_seguro(window: tk.Wm, min_w: int, min_h: int) -> None:
    """Define ``minsize`` limitado à área útil lógica do monitor (compatível com HighDPI)."""
    try:
        _wx, _wy, work_w, work_h, escala = obter_area_util_tela(window)  # type: ignore[arg-type]
        max_log_w = max(420, int((work_w - 24) / escala))
        max_log_h = max(320, int((work_h - 48) / escala))
        window.minsize(min(min_w, max_log_w), min(min_h, max_log_h))
    except Exception:
        try:
            window.minsize(min_w, min_h)
        except Exception:
            pass


def maximizar_janela(window: tk.Wm) -> None:
    """Maximiza a janela no Windows para ocupar toda a largura e área útil do monitor."""
    def _aplicar() -> None:
        try:
            window.state("zoomed")
        except Exception:
            pass

    try:
        window.state("zoomed")
    except Exception:
        pass
    try:
        if hasattr(window, "after"):
            window.after(60, _aplicar)  # type: ignore[attr-defined]
    except Exception:
        pass


def centralizar_janela(
    window: tk.Wm,
    largura: int,
    altura: int,
    parent: tk.Misc | None = None,
    ocupar_largura: bool = False,
    margem_h: int = 24,
    margem_v: int = 48,
) -> None:
    """Dimensiona e centraliza uma janela respeitando a escala DPI do CustomTkinter e os limites do monitor."""
    try:
        window.update_idletasks()
        work_x, work_y, work_w, work_h, escala = obter_area_util_tela(window)  # type: ignore[arg-type]

        # CustomTkinter multiplica width/height por `escala`, mas mantém +x+y em pixels físicos.
        max_log_w = max(420, int((work_w - margem_h) / escala))
        max_log_h = max(320, int((work_h - margem_v) / escala))

        largura_efetiva = max_log_w if ocupar_largura else min(largura, max_log_w)
        altura_efetiva = min(altura, max_log_h)

        phys_w = round(largura_efetiva * escala)
        phys_h = round(altura_efetiva * escala)

        if not ocupar_largura and parent is not None and parent.winfo_exists():
            px = parent.winfo_rootx()
            py = parent.winfo_rooty()
            pw = parent.winfo_width()
            ph = parent.winfo_height()
            x = px + (pw - phys_w) // 2
            y = py + (ph - phys_h) // 2
        else:
            x = work_x + (work_w - phys_w) // 2
            y = work_y + max(4, (work_h - phys_h) // 2 - 8)

        # Garante que nenhuma borda da janela ultrapasse a área visível do monitor
        x_max = work_x + max(0, work_w - phys_w)
        y_max = work_y + max(0, work_h - phys_h)
        x = max(work_x, min(x, x_max))
        y = max(work_y, min(y, y_max))

        window.geometry(f"{largura_efetiva}x{altura_efetiva}+{x}+{y}")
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
    aplicar_barra_titulo_escura(dialog)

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
