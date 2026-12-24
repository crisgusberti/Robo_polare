"""Janela principal do Robô Polare (CustomTkinter)."""

from __future__ import annotations

import threading
from datetime import datetime
from tkinter import messagebox
from typing import Callable

import customtkinter as ctk

from robo_polare.activitywatch import (
    calcular_periodo,
    iniciar_activitywatch,
    sugerir_chave_periodo_padrao,
    verificar_status_aw,
)
from robo_polare.config import AppConfig, carregar_config, salvar_config
from robo_polare.paths import get_tasks_path, registrar_log
from robo_polare.polare_bot import lancar_entrega_polare
from robo_polare.summarizer import executar_coleta_e_resumo
from robo_polare.ui.settings import JanelaConfiguracoes
from robo_polare.ui.theme import (
    BG_APP,
    BG_CARD,
    BG_CARD_ALT,
    BG_INPUT,
    BORDER_SUBTLE,
    ERROR,
    ERROR_BG,
    NEUTRAL_BTN,
    NEUTRAL_BTN_HOVER,
    PRIMARY,
    PRIMARY_BRIGHT,
    PRIMARY_HOVER,
    SECONDARY,
    SECONDARY_BRIGHT,
    SECONDARY_HOVER,
    SUCCESS_BG,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
    WARNING_BG,
    ajustar_minsize_seguro,
    aplicar_barra_titulo_escura,
    aplicar_icone,
    centralizar_janela,
    configurar_tema,
    criar_card,
    fonte,
    limpar_rotulo_plano,
    maximizar_janela,
    mostrar_modal_2fa,
)
from robo_polare.ui.wizard import WizardConfiguracao

STATUS_MAP = {
    "Em execução": "status2",
    "Concluída": "status3",
}
STATUS_LABELS = {v: k for k, v in STATUS_MAP.items()}

MODO_LISTA = "📋 Lista Visual"
MODO_TEXTO = "📝 Editar em Texto Livre"


def _normalizar_linha_tarefa(texto: str) -> str:
    limpo = " ".join(texto.strip().splitlines()).strip()
    if not limpo:
        return ""
    if not limpo.startswith("- "):
        limpo = f"- {limpo.lstrip('-•* ').strip()}"
    if not limpo.endswith(";"):
        limpo = f"{limpo.rstrip('.;, ')};"
    return limpo


def _parse_data_br(texto: str) -> datetime | None:
    try:
        return datetime.strptime(texto.strip(), "%d/%m/%Y")
    except ValueError:
        return None


class AppRoboPolare(ctk.CTk):
    """Aplicação principal do Robô Polare — Automação de Entregas IFRS."""

    def __init__(self) -> None:
        configurar_tema()
        super().__init__()

        self.cfg: AppConfig = carregar_config()
        self._fechado = False
        self._ocupado = False
        self._log_visivel = False
        self._modo_editor_atual = MODO_LISTA
        self._tarefas: list[str] = []
        self._linhas_widgets: list[ctk.CTkEntry] = []
        self._aw_poll_id: str | None = None

        # Calcula opções dinâmicas de período
        self._periodo_atual = calcular_periodo("semana_atual")
        self._periodo_passado = calcular_periodo("semana_passada")
        self._label_atual = (
            f"Semana atual ({self._periodo_atual.segunda_ref:%d/%m} a "
            f"{self._periodo_atual.sexta_ref:%d/%m})"
        )
        self._label_passado = (
            f"Semana passada ({self._periodo_passado.segunda_ref:%d/%m} a "
            f"{self._periodo_passado.sexta_ref:%d/%m})"
        )
        self._label_custom = "Personalizado"
        self._map_periodo = {
            self._label_atual: "semana_atual",
            self._label_passado: "semana_passada",
            self._label_custom: "personalizado",
        }

        chave_padrao = sugerir_chave_periodo_padrao()
        label_padrao = (
            self._label_passado if chave_padrao == "semana_passada" else self._label_atual
        )
        periodo_inicial = calcular_periodo(chave_padrao)

        self.var_periodo = ctk.StringVar(value=label_padrao)
        self.var_inicio_custom = ctk.StringVar(
            value=periodo_inicial.segunda_ref.strftime("%d/%m/%Y")
        )
        self.var_fim_custom = ctk.StringVar(
            value=periodo_inicial.sexta_ref.strftime("%d/%m/%Y")
        )
        self.var_titulo_entrega = ctk.StringVar(value=periodo_inicial.titulo_entrega)
        self.var_data_fim = ctk.StringVar(value=periodo_inicial.data_fim_str)
        self.var_status_entrega = ctk.StringVar(
            value=STATUS_LABELS.get(self.cfg.status_padrao, "Em execução")
        )
        self.var_nova_tarefa = ctk.StringVar(value="")
        self.var_modo_editor = ctk.StringVar(value=MODO_LISTA)

        self.title("Robô Polare — Automação de Entregas IFRS")
        self.configure(fg_color=BG_APP)
        ajustar_minsize_seguro(self, 680, 500)
        aplicar_icone(self)
        largura_ini = self.cfg.janela_largura if self.cfg.janela_largura >= 640 else 940
        altura_ini = self.cfg.janela_altura if self.cfg.janela_altura >= 480 else 780
        centralizar_janela(self, largura_ini, altura_ini, ocupar_largura=False)
        if self.cfg.janela_maximizada:
            maximizar_janela(self)
        aplicar_barra_titulo_escura(self)
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)

        self._construir_ui()
        self._carregar_tarefas_disco()
        self._atualizar_cabecalho_e_alvo()
        self._iniciar_monitor_aw()

        if not self.cfg.onboarding_concluido:
            self.after(200, self._abrir_wizard)
        elif self.cfg.coleta_automatica_ao_abrir:
            self.after(600, self._verificar_coleta_automatica_abertura)

    # ------------------------------------------------------------------
    # Construção da Interface
    # ------------------------------------------------------------------
    def _construir_ui(self) -> None:
        self._construir_top_bar()

        self.body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=20, pady=(12, 16))

        self._construir_card_coleta(self.body)
        self._construir_card_editor(self.body)
        self._construir_card_lancamento(self.body)

    def _construir_top_bar(self) -> None:
        bar = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=0)
        bar.pack(fill="x")

        inner = ctk.CTkFrame(bar, fg_color="transparent")
        inner.pack(fill="x", padx=18, pady=10)

        # IMPORTANTE: empacota os botões da direita PRIMEIRO para que textos longos
        # de vínculo/plano/atividade à esquerda jamais empurrem os botões para fora da tela.
        right = ctk.CTkFrame(inner, fg_color="transparent")
        right.pack(side="right", padx=(12, 0))

        # Badge ao vivo do ActivityWatch
        self.aw_badge = ctk.CTkFrame(
            right,
            fg_color=BG_CARD_ALT,
            corner_radius=10,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        self.aw_badge.pack(side="left", padx=(0, 8))

        self.lbl_aw_badge = ctk.CTkLabel(
            self.aw_badge,
            text="⏳ Verificando AW...",
            font=fonte(11, "bold"),
            text_color=TEXT_SECONDARY,
        )
        self.lbl_aw_badge.pack(side="left", padx=(10, 6), pady=5)

        self.btn_aw_quick_start = ctk.CTkButton(
            self.aw_badge,
            text="Iniciar",
            width=56,
            height=24,
            fg_color=SECONDARY,
            hover_color=SECONDARY_HOVER,
            font=fonte(11, "bold"),
            command=self._iniciar_aw_rapido,
        )

        ctk.CTkButton(
            right,
            text="🧭 Assistente",
            width=108,
            height=34,
            fg_color=NEUTRAL_BTN,
            hover_color=NEUTRAL_BTN_HOVER,
            font=fonte(12, "bold"),
            command=self._abrir_wizard,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            right,
            text="⚙️ Configurações",
            width=124,
            height=34,
            fg_color=NEUTRAL_BTN,
            hover_color=NEUTRAL_BTN_HOVER,
            font=fonte(12, "bold"),
            command=self._abrir_configuracoes,
        ).pack(side="left")

        left = ctk.CTkFrame(inner, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)

        self.lbl_titulo_app = ctk.CTkLabel(
            left,
            text="🤖  Robô Polare — Automação de Entregas IFRS",
            font=fonte(17, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
            justify="left",
        )
        self.lbl_titulo_app.pack(fill="x")

        self.lbl_subtitulo = ctk.CTkLabel(
            left,
            text="",
            font=fonte(12),
            text_color=TEXT_MUTED,
            anchor="w",
            justify="left",
        )
        self.lbl_subtitulo.pack(fill="x", pady=(2, 0))

        def _ajustar_wrap_topo(event: object) -> None:
            largura = getattr(event, "width", 0)
            if isinstance(largura, int) and largura > 140:
                self.lbl_subtitulo.configure(wraplength=max(160, largura - 12))

        left.bind("<Configure>", _ajustar_wrap_topo)

    def _construir_card_coleta(self, parent: ctk.CTkFrame) -> None:
        card = criar_card(parent)
        card.pack(fill="x", pady=(0, 12))

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=20, pady=14)

        head = ctk.CTkFrame(inner, fg_color="transparent")
        head.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            head,
            text="1. Coletar Tarefas da Semana",
            font=fonte(15, "bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        self.lbl_modo_badge = ctk.CTkLabel(
            head,
            text="Modo: IA Gemini",
            font=fonte(11, "bold"),
            text_color=SECONDARY_BRIGHT,
            fg_color=BG_INPUT,
            corner_radius=8,
            padx=10,
            pady=3,
        )
        self.lbl_modo_badge.pack(side="right")

        row = ctk.CTkFrame(inner, fg_color="transparent")
        row.pack(fill="x")

        ctk.CTkLabel(
            row,
            text="Período:",
            font=fonte(12, "bold"),
            text_color=TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 8))

        self.opt_periodo = ctk.CTkOptionMenu(
            row,
            variable=self.var_periodo,
            values=[self._label_atual, self._label_passado, self._label_custom],
            width=265,
            height=36,
            fg_color=BG_INPUT,
            button_color=NEUTRAL_BTN,
            button_hover_color=NEUTRAL_BTN_HOVER,
            font=fonte(12),
            command=self._ao_mudar_periodo,
        )
        self.opt_periodo.pack(side="left", padx=(0, 12))

        self.btn_coletar = ctk.CTkButton(
            row,
            text="⚡ 1. Coletar Tarefas do ActivityWatch",
            height=38,
            fg_color=SECONDARY,
            hover_color=SECONDARY_HOVER,
            font=fonte(13, "bold"),
            command=self._iniciar_coleta_async,
        )
        self.btn_coletar.pack(side="right", fill="x", expand=True)

        # Campos de período personalizado (ocultos por padrão)
        self.frame_custom_periodo = ctk.CTkFrame(inner, fg_color="transparent")
        ctk.CTkLabel(
            self.frame_custom_periodo,
            text="Início (DD/MM/AAAA):",
            font=fonte(12),
            text_color=TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))
        ctk.CTkEntry(
            self.frame_custom_periodo,
            textvariable=self.var_inicio_custom,
            width=110,
            height=30,
            fg_color=BG_INPUT,
            justify="center",
        ).pack(side="left", padx=(0, 14))
        ctk.CTkLabel(
            self.frame_custom_periodo,
            text="Fim (DD/MM/AAAA):",
            font=fonte(12),
            text_color=TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))
        ctk.CTkEntry(
            self.frame_custom_periodo,
            textvariable=self.var_fim_custom,
            width=110,
            height=30,
            fg_color=BG_INPUT,
            justify="center",
        ).pack(side="left")

        self.lbl_coleta_status = ctk.CTkLabel(
            inner,
            text="",
            font=fonte(12),
            text_color=TEXT_MUTED,
            anchor="w",
        )
        self.lbl_coleta_status.pack(fill="x", pady=(6, 0))

    def _construir_card_editor(self, parent: ctk.CTkFrame) -> None:
        card = criar_card(parent)
        card.pack(fill="x", pady=(0, 12))

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=20, pady=14)

        head = ctk.CTkFrame(inner, fg_color="transparent")
        head.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            head,
            text="2. Revisar e Editar Entregas",
            font=fonte(15, "bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        self.lbl_contador = ctk.CTkLabel(
            head,
            text="Subtarefas prontas para lançamento: 0 itens",
            font=fonte(12, "bold"),
            text_color=PRIMARY_BRIGHT,
        )
        self.lbl_contador.pack(side="right")

        # Metadados da entrega
        meta = ctk.CTkFrame(inner, fg_color="transparent")
        meta.pack(fill="x", pady=(0, 10))
        meta.grid_columnconfigure(0, weight=3)
        meta.grid_columnconfigure(1, weight=1)
        meta.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(meta, text="Título e Assunto da Entrega:", font=fonte(12), text_color=TEXT_SECONDARY).grid(row=0, column=0, sticky="w", padx=(0, 8))
        ctk.CTkLabel(meta, text="Data Final (DD/MM/AAAA):", font=fonte(12), text_color=TEXT_SECONDARY).grid(row=0, column=1, sticky="w", padx=8)
        ctk.CTkLabel(meta, text="Status da Entrega:", font=fonte(12), text_color=TEXT_SECONDARY).grid(row=0, column=2, sticky="w", padx=(8, 0))

        ctk.CTkEntry(
            meta,
            textvariable=self.var_titulo_entrega,
            height=34,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            font=fonte(12),
        ).grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(3, 0))

        ctk.CTkEntry(
            meta,
            textvariable=self.var_data_fim,
            height=34,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            font=fonte(12),
            justify="center",
        ).grid(row=1, column=1, sticky="ew", padx=8, pady=(3, 0))

        ctk.CTkOptionMenu(
            meta,
            variable=self.var_status_entrega,
            values=list(STATUS_MAP.keys()),
            height=34,
            fg_color=BG_INPUT,
            button_color=NEUTRAL_BTN,
            font=fonte(12),
        ).grid(row=1, column=2, sticky="ew", padx=(8, 0), pady=(3, 0))

        # Barra de adição rápida + alternância de modo
        toolbar = ctk.CTkFrame(inner, fg_color="transparent")
        toolbar.pack(fill="x", pady=(4, 8))

        self.seg_editor = ctk.CTkSegmentedButton(
            toolbar,
            values=[MODO_LISTA, MODO_TEXTO],
            variable=self.var_modo_editor,
            height=34,
            font=fonte(11, "bold"),
            selected_color=SECONDARY,
            selected_hover_color=SECONDARY_HOVER,
            command=self._alternar_modo_editor,
        )
        self.seg_editor.pack(side="right")

        ctk.CTkButton(
            toolbar,
            text="Adicionar",
            width=96,
            height=34,
            fg_color=PRIMARY,
            hover_color=PRIMARY_HOVER,
            font=fonte(12, "bold"),
            command=self._adicionar_tarefa,
        ).pack(side="right", padx=(0, 10))

        self.entry_nova_tarefa = ctk.CTkEntry(
            toolbar,
            textvariable=self.var_nova_tarefa,
            placeholder_text="+ Adicionar nova tarefa manualmente...",
            height=34,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            font=fonte(12),
        )
        self.entry_nova_tarefa.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.entry_nova_tarefa.bind("<Return>", lambda _e: self._adicionar_tarefa())

        # Área da Lista Visual
        self.frame_lista_visual = ctk.CTkScrollableFrame(
            inner,
            height=220,
            fg_color=BG_INPUT,
            border_width=1,
            border_color=BORDER_SUBTLE,
            corner_radius=10,
        )
        self.frame_lista_visual.pack(fill="both", expand=True)

        # Área de Texto Livre
        self.txt_livre = ctk.CTkTextbox(
            inner,
            height=230,
            fg_color=BG_INPUT,
            border_width=1,
            border_color=BORDER_SUBTLE,
            corner_radius=10,
            font=fonte(12),
        )
        self.txt_livre.bind("<KeyRelease>", self._ao_editar_texto_livre)

    def _construir_card_lancamento(self, parent: ctk.CTkFrame) -> None:
        card = criar_card(parent)
        card.pack(fill="x", pady=(0, 6))

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=20, pady=14)

        ctk.CTkLabel(
            inner,
            text="3. Lançar no Polare",
            font=fonte(15, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        # Banner de aviso se faltar Processo/Atividade
        self.banner_alvo_incompleto = ctk.CTkFrame(
            inner,
            fg_color=WARNING_BG,
            corner_radius=10,
            border_width=1,
            border_color=WARNING,
        )
        ctk.CTkLabel(
            self.banner_alvo_incompleto,
            text="⚠️ Configure seu Processo e Atividade antes de lançar.",
            font=fonte(12, "bold"),
            text_color=WARNING,
        ).pack(side="left", padx=12, pady=8)
        ctk.CTkButton(
            self.banner_alvo_incompleto,
            text="Configurar agora",
            height=28,
            fg_color=WARNING,
            hover_color="#d97706",
            text_color="#0f172a",
            font=fonte(11, "bold"),
            command=self._abrir_configuracoes,
        ).pack(side="right", padx=10, pady=6)

        # Resumo do destino configurado
        self.lbl_alvo = ctk.CTkLabel(
            inner,
            text="",
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            anchor="w",
            justify="left",
        )
        self.lbl_alvo.pack(fill="x", pady=(0, 10))

        def _ajustar_wrap_alvo(event: object) -> None:
            largura = getattr(event, "width", 0)
            if isinstance(largura, int) and largura > 180:
                self.lbl_alvo.configure(wraplength=max(200, largura - 16))

        inner.bind("<Configure>", _ajustar_wrap_alvo)

        self.btn_lancar = ctk.CTkButton(
            inner,
            text="🚀 2. Lançar Entrega no Polare",
            height=46,
            fg_color=PRIMARY,
            hover_color=PRIMARY_HOVER,
            font=fonte(15, "bold"),
            command=self._iniciar_lancamento_async,
        )
        self.btn_lancar.pack(fill="x")

        self.progresso = ctk.CTkProgressBar(
            inner,
            height=8,
            progress_color=PRIMARY_BRIGHT,
            fg_color=BG_INPUT,
            corner_radius=4,
        )
        self.progresso.pack(fill="x", pady=(10, 4))
        self.progresso.set(0)

        self.lbl_status_lancamento = ctk.CTkLabel(
            inner,
            text="Pronto para coletar ou lançar suas tarefas.",
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            anchor="w",
        )
        self.lbl_status_lancamento.pack(fill="x", pady=(2, 4))

        # Log técnico colapsável (oculto por padrão)
        self.btn_toggle_log = ctk.CTkButton(
            inner,
            text="▸ Ver detalhes técnicos (log)",
            height=26,
            fg_color="transparent",
            hover_color=BG_CARD_ALT,
            text_color=TEXT_MUTED,
            anchor="w",
            font=fonte(11),
            command=self._toggle_log,
        )
        self.btn_toggle_log.pack(fill="x", pady=(2, 0))

        self.txt_log = ctk.CTkTextbox(
            inner,
            height=140,
            fg_color=BG_INPUT,
            border_width=1,
            border_color=BORDER_SUBTLE,
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT_SECONDARY,
        )

    # ------------------------------------------------------------------
    # Atualização de metadados e monitor do ActivityWatch
    # ------------------------------------------------------------------
    def _atualizar_cabecalho_e_alvo(self) -> None:
        usuario = self.cfg.usuario or "Não configurado"
        vinculo = (
            "Vínculo único"
            if self.cfg.vinculo_unico
            else (self.cfg.vinculo_texto or "Vínculo pendente")
        )
        if len(vinculo) > 44:
            vinculo = vinculo[:41] + "..."

        plano_curto = limpar_rotulo_plano(self.cfg.plano_texto) or (
            "Plano Individual configurado" if self.cfg.plano_id else ""
        )
        if len(plano_curto) > 36:
            plano_curto = plano_curto[:33] + "..."

        atividade_curta = self.cfg.atividade_texto or "Atividade pendente"
        if len(atividade_curta) > 42:
            atividade_curta = atividade_curta[:39] + "..."

        partes_sub = [usuario, vinculo]
        if plano_curto:
            partes_sub.append(plano_curto)
        partes_sub.append(atividade_curta)
        self.lbl_subtitulo.configure(text="  •  ".join(partes_sub))

        if self.cfg.modo_resumo == "gemini":
            self.lbl_modo_badge.configure(
                text="Modo: IA Gemini",
                text_color=SECONDARY_BRIGHT,
            )
        else:
            self.lbl_modo_badge.configure(
                text="Modo: Local sem IA",
                text_color=PRIMARY_BRIGHT,
            )

        self.var_status_entrega.set(
            STATUS_LABELS.get(self.cfg.status_padrao, "Em execução")
        )

        tem_alvo = bool(
            (self.cfg.processo_valor or self.cfg.processo_texto)
            and (self.cfg.atividade_valor or self.cfg.atividade_texto)
        )
        if tem_alvo:
            self.banner_alvo_incompleto.pack_forget()
            plano_txt = limpar_rotulo_plano(self.cfg.plano_texto) or (
                "Plano Individual configurado" if self.cfg.plano_id else "Automático (plano vigente)"
            )
            p_txt = self.cfg.processo_texto or self.cfg.processo_valor
            a_txt = self.cfg.atividade_texto or self.cfg.atividade_valor
            self.lbl_alvo.configure(
                text=f"Plano Individual: {plano_txt}  |  Processo: {p_txt}  |  Atividade: {a_txt}",
                text_color=TEXT_SECONDARY,
            )
            self.lbl_alvo.pack(fill="x", pady=(0, 10), before=self.btn_lancar)
        else:
            self.lbl_alvo.pack_forget()
            self.banner_alvo_incompleto.pack(fill="x", pady=(0, 10), before=self.btn_lancar)

    def _iniciar_monitor_aw(self) -> None:
        self._poll_aw()

    def _poll_aw(self) -> None:
        if self._fechado:
            return

        def _worker() -> None:
            ok, _msg = verificar_status_aw(timeout=1.5)
            self._ui(lambda: self._aplicar_status_aw_badge(ok))

        threading.Thread(target=_worker, daemon=True).start()
        self._aw_poll_id = self.after(15000, self._poll_aw)

    def _aplicar_status_aw_badge(self, ok: bool) -> None:
        if self._fechado:
            return
        if ok:
            self.lbl_aw_badge.configure(
                text="🟢 ActivityWatch Ativo",
                text_color=PRIMARY_BRIGHT,
            )
            self.aw_badge.configure(fg_color=SUCCESS_BG, border_color=PRIMARY)
            self.btn_aw_quick_start.pack_forget()
        else:
            self.lbl_aw_badge.configure(
                text="🔴 ActivityWatch Parado",
                text_color=ERROR,
            )
            self.aw_badge.configure(fg_color=ERROR_BG, border_color=ERROR)
            self.btn_aw_quick_start.pack(side="right", padx=(0, 6), pady=4)

    def _iniciar_aw_rapido(self) -> None:
        self.btn_aw_quick_start.configure(state="disabled", text="...")
        self.lbl_aw_badge.configure(text="⏳ Iniciando AW...", text_color=WARNING)

        def _worker() -> None:
            ok, msg = iniciar_activitywatch(aguardar_seg=10.0)
            self._log(msg)
            self._ui(
                lambda: (
                    self.btn_aw_quick_start.configure(state="normal", text="Iniciar"),
                    self._aplicar_status_aw_badge(ok),
                )
            )

        threading.Thread(target=_worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Período e Editor de Tarefas (Lista Visual <-> Texto Livre)
    # ------------------------------------------------------------------
    def _ao_mudar_periodo(self, label: str) -> None:
        chave = self._map_periodo.get(label, "semana_atual")
        if chave == "personalizado":
            self.frame_custom_periodo.pack(fill="x", pady=(8, 0), before=self.lbl_coleta_status)
            return
        self.frame_custom_periodo.pack_forget()
        periodo = calcular_periodo(chave)
        self.var_titulo_entrega.set(periodo.titulo_entrega)
        self.var_data_fim.set(periodo.data_fim_str)

    def _carregar_tarefas_disco(self) -> None:
        caminho = get_tasks_path()
        if caminho.exists():
            try:
                conteudo = caminho.read_text(encoding="utf-8")
                self._tarefas = [
                    _normalizar_linha_tarefa(linha)
                    for linha in conteudo.splitlines()
                    if linha.strip()
                ]
                self._tarefas = [t for t in self._tarefas if t]
            except Exception as exc:
                self._log(f"Erro ao ler tarefas salvas: {exc}")
                self._tarefas = []
        else:
            self._tarefas = []
        self._renderizar_lista_visual()
        self._sincronizar_texto_livre()
        self._atualizar_contador()

    def _salvar_tarefas_disco(self) -> None:
        try:
            caminho = get_tasks_path()
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text("\n".join(self._tarefas), encoding="utf-8")
        except Exception as exc:
            self._log(f"Erro ao salvar tarefas: {exc}")

    def _atualizar_contador(self) -> None:
        total = len(self._tarefas)
        sufixo = "item" if total == 1 else "itens"
        self.lbl_contador.configure(
            text=f"Subtarefas prontas para lançamento: {total} {sufixo}"
        )

    def _renderizar_lista_visual(self) -> None:
        for w in self.frame_lista_visual.winfo_children():
            w.destroy()
        self._linhas_widgets.clear()

        if not self._tarefas:
            ctk.CTkLabel(
                self.frame_lista_visual,
                text=(
                    "Nenhuma tarefa carregada ainda.\n"
                    "Clique em '⚡ 1. Coletar Tarefas do ActivityWatch' ou adicione manualmente acima."
                ),
                font=fonte(12),
                text_color=TEXT_MUTED,
                justify="center",
            ).pack(pady=46)
            return

        for idx, texto in enumerate(self._tarefas):
            row = ctk.CTkFrame(
                self.frame_lista_visual,
                fg_color=BG_CARD if idx % 2 == 0 else BG_CARD_ALT,
                corner_radius=8,
            )
            row.pack(fill="x", padx=6, pady=3)

            ctk.CTkLabel(
                row,
                text=f"{idx + 1}.",
                width=26,
                font=fonte(11, "bold"),
                text_color=TEXT_MUTED,
            ).pack(side="left", padx=(6, 2))

            entry = ctk.CTkEntry(
                row,
                height=30,
                fg_color="transparent",
                border_width=0,
                font=fonte(12),
                text_color=TEXT_PRIMARY,
            )
            entry.insert(0, texto)
            entry.pack(side="left", fill="x", expand=True, padx=2, pady=3)
            entry.bind("<FocusOut>", lambda _e, i=idx, ent=entry: self._atualizar_item_lista(i, ent.get()))
            entry.bind("<Return>", lambda _e, i=idx, ent=entry: self._atualizar_item_lista(i, ent.get()))
            self._linhas_widgets.append(entry)

            ctk.CTkButton(
                row,
                text="🗑️",
                width=30,
                height=26,
                fg_color="transparent",
                hover_color=ERROR_BG,
                text_color=ERROR,
                font=fonte(12),
                command=lambda i=idx: self._remover_tarefa(i),
            ).pack(side="right", padx=(2, 6), pady=3)

    def _sincronizar_texto_livre(self) -> None:
        self.txt_livre.delete("1.0", "end")
        if self._tarefas:
            self.txt_livre.insert("1.0", "\n".join(self._tarefas))

    def _ler_tarefas_atuais(self) -> list[str]:
        if self._modo_editor_atual == MODO_TEXTO:
            bruto = self.txt_livre.get("1.0", "end")
            linhas = [_normalizar_linha_tarefa(l) for l in bruto.splitlines() if l.strip()]
            self._tarefas = [l for l in linhas if l]
        else:
            if self._linhas_widgets:
                novas: list[str] = []
                for ent in self._linhas_widgets:
                    try:
                        val = _normalizar_linha_tarefa(ent.get())
                        if val:
                            novas.append(val)
                    except Exception:
                        pass
                if novas or not self._tarefas:
                    self._tarefas = novas
        self._salvar_tarefas_disco()
        self._atualizar_contador()
        return list(self._tarefas)

    def _atualizar_item_lista(self, idx: int, novo_texto: str) -> None:
        if 0 <= idx < len(self._tarefas):
            norm = _normalizar_linha_tarefa(novo_texto)
            if norm:
                self._tarefas[idx] = norm
            else:
                self._tarefas.pop(idx)
                self._renderizar_lista_visual()
            self._salvar_tarefas_disco()
            self._atualizar_contador()

    def _adicionar_tarefa(self) -> None:
        norm = _normalizar_linha_tarefa(self.var_nova_tarefa.get())
        if not norm:
            return
        self._ler_tarefas_atuais()
        self._tarefas.append(norm)
        self.var_nova_tarefa.set("")
        self._salvar_tarefas_disco()
        self._renderizar_lista_visual()
        self._sincronizar_texto_livre()
        self._atualizar_contador()

    def _remover_tarefa(self, idx: int) -> None:
        if 0 <= idx < len(self._tarefas):
            self._tarefas.pop(idx)
            self._salvar_tarefas_disco()
            self._renderizar_lista_visual()
            self._sincronizar_texto_livre()
            self._atualizar_contador()

    def _alternar_modo_editor(self, novo_modo: str) -> None:
        if novo_modo == self._modo_editor_atual:
            return
        self._ler_tarefas_atuais()
        self._modo_editor_atual = novo_modo
        if novo_modo == MODO_TEXTO:
            self.frame_lista_visual.pack_forget()
            self._sincronizar_texto_livre()
            self.txt_livre.pack(fill="both", expand=True)
        else:
            self.txt_livre.pack_forget()
            self._renderizar_lista_visual()
            self.frame_lista_visual.pack(fill="both", expand=True)

    def _ao_editar_texto_livre(self, _event: object = None) -> None:
        bruto = self.txt_livre.get("1.0", "end")
        self._tarefas = [
            _normalizar_linha_tarefa(l) for l in bruto.splitlines() if l.strip()
        ]
        self._tarefas = [t for t in self._tarefas if t]
        self._salvar_tarefas_disco()
        self._atualizar_contador()

    # ------------------------------------------------------------------
    # Coleta ActivityWatch (Thread de fundo)
    # ------------------------------------------------------------------
    def _iniciar_coleta_async(self) -> None:
        if self._ocupado:
            return

        chave = self._map_periodo.get(self.var_periodo.get(), "semana_atual")
        inicio_custom: datetime | None = None
        fim_custom: datetime | None = None
        if chave == "personalizado":
            inicio_custom = _parse_data_br(self.var_inicio_custom.get())
            fim_custom = _parse_data_br(self.var_fim_custom.get())
            if inicio_custom is None or fim_custom is None or fim_custom < inicio_custom:
                messagebox.showwarning(
                    "Período inválido",
                    "Informe datas válidas no formato DD/MM/AAAA (Data final igual ou posterior à inicial).",
                    parent=self,
                )
                return
            fim_custom = fim_custom.replace(hour=23, minute=59, second=59)

        self._definir_ocupado(True)
        self.progresso.set(0.15)
        self.lbl_coleta_status.configure(
            text="⏳ Coletando atividades e montando seu resumo...",
            text_color=SECONDARY_BRIGHT,
        )
        self._log(f"Iniciando coleta ({chave})...")

        def _worker() -> None:
            try:
                periodo, linhas = executar_coleta_e_resumo(
                    self.cfg,
                    chave_periodo=chave,
                    inicio_custom=inicio_custom,
                    fim_custom=fim_custom,
                    log_cb=self._log,
                )
                self._ui(lambda: self._fim_coleta_sucesso(periodo.titulo_entrega, periodo.data_fim_str, linhas))
            except Exception as exc:
                erro_msg = str(exc)
                self._log(f"Erro na coleta: {erro_msg}")
                self._ui(lambda m=erro_msg: self._fim_coleta_erro(m))

        threading.Thread(target=_worker, daemon=True).start()

    def _fim_coleta_sucesso(self, titulo: str, data_fim: str, linhas: list[str]) -> None:
        self._definir_ocupado(False)
        self.progresso.set(1.0)
        self.var_titulo_entrega.set(titulo)
        self.var_data_fim.set(data_fim)
        self._tarefas = [_normalizar_linha_tarefa(l) for l in linhas if l.strip()]
        self._salvar_tarefas_disco()
        self._renderizar_lista_visual()
        self._sincronizar_texto_livre()
        self._atualizar_contador()
        self.lbl_coleta_status.configure(
            text=f"✅ {len(self._tarefas)} tarefas consolidadas! Revise abaixo antes de lançar.",
            text_color=PRIMARY_BRIGHT,
        )
        self.lbl_status_lancamento.configure(
            text="Tarefas prontas para revisão e lançamento no Polare.",
            text_color=PRIMARY_BRIGHT,
        )

    def _fim_coleta_erro(self, erro: str) -> None:
        self._definir_ocupado(False)
        self.progresso.set(0)
        self.lbl_coleta_status.configure(
            text=f"❌ Não foi possível coletar: {erro}",
            text_color=ERROR,
        )
        messagebox.showerror("Erro na Coleta", erro, parent=self)

    # ------------------------------------------------------------------
    # Lançamento no Polare (Thread de fundo + Modais Thread-safe)
    # ------------------------------------------------------------------
    def _aguardar_2fa_threadsafe(self, mensagem: str) -> bool:
        evt = threading.Event()
        res = [False]

        def _abrir() -> None:
            if self._fechado:
                evt.set()
                return
            res[0] = mostrar_modal_2fa(self, mensagem)
            evt.set()

        self._ui(_abrir)
        evt.wait()
        return res[0]

    def _confirmar_salvar_threadsafe(self, sucessos: int, falhas: int) -> bool:
        evt = threading.Event()
        res = [False]

        def _perguntar() -> None:
            if self._fechado:
                evt.set()
                return
            texto = (
                f"Subtarefas inseridas no Polare: {sucessos}\n"
                f"Falhas: {falhas}\n\n"
                "Deseja clicar em 'Adicionar entrega' automaticamente agora?\n\n"
                "• Sim: salva a entrega e fecha o navegador.\n"
                "• Não: mantém o navegador aberto para você conferir e salvar manualmente."
            )
            res[0] = messagebox.askyesno("Confirmar Envio ao Polare", texto, parent=self)
            evt.set()

        self._ui(_perguntar)
        evt.wait()
        return res[0]

    def _iniciar_lancamento_async(self) -> None:
        if self._ocupado:
            return

        if not self.cfg.usuario or not self.cfg.senha:
            messagebox.showwarning(
                "Conta não configurada",
                "Configure seu usuário e senha do Polare antes de lançar.",
                parent=self,
            )
            self._abrir_configuracoes()
            return

        if not (self.cfg.processo_valor or self.cfg.processo_texto) or not (
            self.cfg.atividade_valor or self.cfg.atividade_texto
        ):
            messagebox.showwarning(
                "Destino não configurado",
                "Configure seu Processo e Atividade antes de lançar.",
                parent=self,
            )
            self._abrir_configuracoes()
            return

        tarefas = self._ler_tarefas_atuais()
        if not tarefas:
            messagebox.showwarning(
                "Sem tarefas",
                "Adicione ou colete pelo menos uma tarefa antes de lançar no Polare.",
                parent=self,
            )
            return

        titulo = self.var_titulo_entrega.get().strip() or self._periodo_atual.titulo_entrega
        data_fim = self.var_data_fim.get().strip() or datetime.now().strftime("%d/%m/%Y")
        status_id = STATUS_MAP.get(self.var_status_entrega.get(), self.cfg.status_padrao)

        self._definir_ocupado(True)
        self.progresso.set(0.05)
        self.lbl_status_lancamento.configure(
            text="🚀 Abrindo navegador e conectando ao Polare...",
            text_color=SECONDARY_BRIGHT,
        )
        self._log(f"Iniciando lançamento de {len(tarefas)} subtarefas no Polare...")

        def _progresso(atual: int, total: int) -> None:
            frac = atual / max(total, 1)
            self._ui(
                lambda: (
                    self.progresso.set(frac),
                    self.lbl_status_lancamento.configure(
                        text=f"⏳ Inserindo subtarefa {atual} de {total}...",
                        text_color=SECONDARY_BRIGHT,
                    ),
                )
            )

        def _worker() -> None:
            try:
                sucessos, falhas, salvo = lancar_entrega_polare(
                    cfg=self.cfg,
                    tarefas=tarefas,
                    titulo_entrega=titulo,
                    data_fim=data_fim,
                    status_id=status_id,
                    log_cb=self._log,
                    aguardar_2fa_cb=self._aguardar_2fa_threadsafe,
                    confirmar_salvar_cb=self._confirmar_salvar_threadsafe,
                    progresso_cb=_progresso,
                )
                self._ui(lambda: self._fim_lancamento_sucesso(sucessos, falhas, salvo))
            except Exception as exc:
                erro_msg = str(exc)
                self._log(f"Erro no lançamento: {erro_msg}")
                self._ui(lambda m=erro_msg: self._fim_lancamento_erro(m))

        threading.Thread(target=_worker, daemon=True).start()

    def _fim_lancamento_sucesso(self, sucessos: int, falhas: int, salvo: bool) -> None:
        self._definir_ocupado(False)
        self.progresso.set(1.0)
        if salvo:
            msg = f"✅ Entrega salva no Polare! ({sucessos} subtarefa(s), {falhas} falha(s))."
            self.lbl_status_lancamento.configure(text=msg, text_color=PRIMARY_BRIGHT)
            messagebox.showinfo("Sucesso!", msg, parent=self)
        else:
            msg = (
                f"🟡 {sucessos} subtarefa(s) preenchida(s) ({falhas} falha(s)). "
                "O navegador permanece aberto para revisão manual."
            )
            self.lbl_status_lancamento.configure(text=msg, text_color=WARNING)

    def _fim_lancamento_erro(self, erro: str) -> None:
        self._definir_ocupado(False)
        self.progresso.set(0)
        self.lbl_status_lancamento.configure(
            text=f"❌ Falha ao lançar no Polare: {erro}",
            text_color=ERROR,
        )
        messagebox.showerror("Erro no Lançamento", erro, parent=self)

    # ------------------------------------------------------------------
    # Utilitários, Log e Janelas Filhas
    # ------------------------------------------------------------------
    def _definir_ocupado(self, ocupado: bool) -> None:
        self._ocupado = ocupado
        estado = "disabled" if ocupado else "normal"
        self.btn_coletar.configure(state=estado)
        self.btn_lancar.configure(state=estado)

    def _toggle_log(self) -> None:
        self._log_visivel = not self._log_visivel
        if self._log_visivel:
            self.btn_toggle_log.configure(text="▾ Ocultar detalhes técnicos (log)")
            self.txt_log.pack(fill="x", pady=(6, 0))
        else:
            self.btn_toggle_log.configure(text="▸ Ver detalhes técnicos (log)")
            self.txt_log.pack_forget()

    def _log(self, msg: str) -> None:
        registrar_log(msg)
        ts = datetime.now().strftime("%H:%M:%S")
        linha = f"[{ts}] {msg}\n"

        def _append() -> None:
            if self._fechado:
                return
            self.txt_log.insert("end", linha)
            self.txt_log.see("end")

        self._ui(_append)

    def _abrir_wizard(self) -> None:
        WizardConfiguracao(self, self.cfg, on_concluir=self._ao_atualizar_config)

    def _abrir_configuracoes(self) -> None:
        JanelaConfiguracoes(
            self,
            self.cfg,
            on_salvar=self._ao_atualizar_config,
            on_abrir_wizard=self._abrir_wizard,
        )

    def _ao_atualizar_config(self, nova_cfg: AppConfig) -> None:
        self.cfg = nova_cfg
        self._atualizar_cabecalho_e_alvo()
        self._log("Configurações atualizadas.")

    def _verificar_coleta_automatica_abertura(self) -> None:
        if self._fechado or self._ocupado or not self.cfg.coleta_automatica_ao_abrir:
            return
        hoje_iso = datetime.now().strftime("%Y-%m-%d")
        if self.cfg.ultima_coleta_automatica == hoje_iso and self._tarefas:
            return
        self.cfg.ultima_coleta_automatica = hoje_iso
        try:
            salvar_config(self.cfg)
        except Exception:
            pass
        self._log("Executando coleta automática da 1ª abertura do dia...")
        self._iniciar_coleta_async()

    def _ao_fechar(self) -> None:
        self._fechado = True
        try:
            maximizada = self.state() == "zoomed"
            self.cfg.janela_maximizada = maximizada
            if not maximizada:
                w = int(getattr(self, "_current_width", 0) or 0)
                h = int(getattr(self, "_current_height", 0) or 0)
                if w >= 640 and h >= 480:
                    self.cfg.janela_largura = w
                    self.cfg.janela_altura = h
            salvar_config(self.cfg)
        except Exception:
            pass
        if self._aw_poll_id is not None:
            try:
                self.after_cancel(self._aw_poll_id)
            except Exception:
                pass
        self.destroy()

    def _ui(self, fn: Callable[[], None]) -> None:
        if not self._fechado:
            try:
                self.after(0, fn)
            except Exception:
                pass
