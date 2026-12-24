"""Assistente guiado de primeira configuração (4 passos) do Robô Polare."""

from __future__ import annotations

import threading
import webbrowser
from typing import Callable

import customtkinter as ctk

from robo_polare.activitywatch import iniciar_activitywatch, verificar_status_aw
from robo_polare.config import AppConfig, salvar_config
from robo_polare.paths import registrar_log
from robo_polare.polare_bot import (
    OpcaoSelect,
    PlanoPolare,
    SessaoDescobertaPolare,
    VinculoPolare,
)
from robo_polare.scheduler import (
    DIAS_SEMANA_PT,
    ativar_agendamento,
    desativar_agendamento,
)
from robo_polare.summarizer import testar_chave_gemini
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
    ajustar_minsize_seguro,
    aplicar_barra_titulo_escura,
    aplicar_icone,
    centralizar_janela,
    criar_card,
    fonte,
    limpar_rotulo_plano,
    mostrar_modal_2fa,
)

NAVEGADOR_OPCOES = {
    "Automático (Chrome ou Edge)": "auto",
    "Google Chrome": "chrome",
    "Microsoft Edge": "edge",
}
NAVEGADOR_LABELS = {v: k for k, v in NAVEGADOR_OPCOES.items()}

DIAS_LISTA_PT = list(DIAS_SEMANA_PT.values())
DIA_PT_PARA_CODIGO = {v: k for k, v in DIAS_SEMANA_PT.items()}

MODO_GEMINI_LABEL = "✨ Inteligência Artificial (Gemini - Recomendado)"
MODO_LOCAL_LABEL = "📋 Resumo Local Automático (Sem IA)"


class WizardConfiguracao(ctk.CTkToplevel):
    """Assistente amigável de 4 passos para primeira configuração."""

    def __init__(
        self,
        parent: ctk.CTk,
        cfg: AppConfig,
        on_concluir: Callable[[AppConfig], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.parent_app = parent
        self.cfg = cfg
        self.on_concluir = on_concluir
        self.passo_atual = 1
        self._fechado = False

        # Estado da descoberta automática do Polare
        self._sessao_polare: SessaoDescobertaPolare | None = None
        self._vinculos: list[VinculoPolare] = []
        self._planos: list[PlanoPolare] = []
        self._processos: list[OpcaoSelect] = []
        self._atividades: list[OpcaoSelect] = []
        self._vinculo_unico_detectado = cfg.vinculo_unico
        self._manual_visivel = False
        self._senha_visivel = False

        # Valores preservados entre passos
        self.var_usuario = ctk.StringVar(value=cfg.usuario)
        self.var_senha = ctk.StringVar(value=cfg.senha)
        self.var_navegador = ctk.StringVar(
            value=NAVEGADOR_LABELS.get(cfg.navegador_preferido, "Automático (Chrome ou Edge)")
        )
        self.var_vinculo_sel = ctk.StringVar(value=cfg.vinculo_texto or "Selecione...")
        self.var_plano_sel = ctk.StringVar(
            value=limpar_rotulo_plano(cfg.plano_texto) or "Selecione..."
        )
        self.var_processo_sel = ctk.StringVar(value=cfg.processo_texto or "Selecione...")
        self.var_atividade_sel = ctk.StringVar(value=cfg.atividade_texto or "Selecione...")

        # Campos manuais (avançado)
        self.var_matricula_manual = ctk.StringVar(value=cfg.matricula)
        self.var_plano_id_manual = ctk.StringVar(value=cfg.plano_id)
        self.var_processo_val_manual = ctk.StringVar(value=cfg.processo_valor)
        self.var_atividade_val_manual = ctk.StringVar(value=cfg.atividade_valor)

        # Passo 3: IA & Perfil
        self.var_modo_resumo = ctk.StringVar(
            value=MODO_GEMINI_LABEL if cfg.modo_resumo == "gemini" else MODO_LOCAL_LABEL
        )
        self.var_gemini_key = ctk.StringVar(value=cfg.gemini_api_key)
        self.var_setor = ctk.StringVar(value=cfg.setor)
        self.var_emails = ctk.StringVar(value=", ".join(cfg.emails_institucionais))
        self.var_glpi = ctk.BooleanVar(value=cfg.usar_padrao_glpi)
        self.var_meet = ctk.BooleanVar(value=cfg.usar_padrao_meet)
        self.var_chat = ctk.BooleanVar(value=cfg.usar_padrao_chat)

        # Passo 4: Coleta Automática ao Abrir
        self.var_coleta_auto = ctk.BooleanVar(value=cfg.coleta_automatica_ao_abrir)

        self.title("Assistente de Configuração — Robô Polare")
        self.configure(fg_color=BG_APP)
        ajustar_minsize_seguro(self, 640, 460)
        aplicar_icone(self)
        self.transient(parent)
        self.grab_set()
        centralizar_janela(
            self,
            860,
            670,
            parent,
            ocupar_largura=False,
        )
        aplicar_barra_titulo_escura(self)
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)

        self._construir_estrutura()
        self._mostrar_passo(1)

    def _construir_estrutura(self) -> None:
        # Cabeçalho com indicador de passos
        header = criar_card(self, corner_radius=0, border_width=0, fg_color=BG_CARD)
        header.pack(fill="x")

        h_inner = ctk.CTkFrame(header, fg_color="transparent")
        h_inner.pack(fill="x", padx=28, pady=(18, 14))

        top_row = ctk.CTkFrame(h_inner, fg_color="transparent")
        top_row.pack(fill="x")

        self.lbl_passo = ctk.CTkLabel(
            top_row,
            text="Passo 1 de 4",
            font=fonte(13, "bold"),
            text_color=PRIMARY_BRIGHT,
        )
        self.lbl_passo.pack(side="right", padx=(12, 0))

        ctk.CTkLabel(
            top_row,
            text="🧭  Configuração Inicial do Robô Polare",
            font=fonte(18, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        self.prog_passos = ctk.CTkProgressBar(
            h_inner,
            height=8,
            progress_color=PRIMARY_BRIGHT,
            fg_color=BG_INPUT,
            corner_radius=4,
        )
        self.prog_passos.pack(fill="x", pady=(10, 0))
        self.prog_passos.set(0.25)

        # Conteúdo rolável dos passos
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(fill="both", expand=True, padx=24, pady=16)

        # Rodapé de navegação
        footer = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=0, height=68)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)

        f_inner = ctk.CTkFrame(footer, fg_color="transparent")
        f_inner.pack(fill="both", expand=True, padx=28, pady=14)

        self.btn_voltar = ctk.CTkButton(
            f_inner,
            text="← Voltar",
            width=120,
            height=40,
            fg_color=NEUTRAL_BTN,
            hover_color=NEUTRAL_BTN_HOVER,
            font=fonte(13),
            command=self._voltar,
        )
        self.btn_voltar.pack(side="left")

        self.btn_proximo = ctk.CTkButton(
            f_inner,
            text="Próximo →",
            width=150,
            height=40,
            fg_color=PRIMARY,
            hover_color=PRIMARY_HOVER,
            font=fonte(13, "bold"),
            command=self._proximo,
        )
        self.btn_proximo.pack(side="right")

        self.lbl_rodape_info = ctk.CTkLabel(
            f_inner,
            text="",
            font=fonte(12),
            text_color=TEXT_MUTED,
        )
        self.lbl_rodape_info.pack(side="left", padx=16)

        # Cria os 4 frames de passo
        self.frames: dict[int, ctk.CTkFrame] = {
            1: self._criar_passo_1(),
            2: self._criar_passo_2(),
            3: self._criar_passo_3(),
            4: self._criar_passo_4(),
        }

    # ------------------------------------------------------------------
    # Passo 1 — Monitoramento (ActivityWatch)
    # ------------------------------------------------------------------
    def _criar_passo_1(self) -> ctk.CTkFrame:
        outer = ctk.CTkFrame(self.container, fg_color="transparent")
        frame = ctk.CTkScrollableFrame(outer, fg_color="transparent")
        frame.pack(fill="both", expand=True)

        ctk.CTkLabel(
            frame,
            text="1. Monitoramento com ActivityWatch",
            font=fonte(20, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", pady=(4, 8))

        ctk.CTkLabel(
            frame,
            text=(
                "O ActivityWatch registra localmente no seu computador as janelas de trabalho "
                "para montar seu resumo semanal com privacidade.\n"
                "Seus dados ficam apenas na sua máquina e nunca são compartilhados com terceiros."
            ),
            font=fonte(13),
            text_color=TEXT_SECONDARY,
            justify="left",
            anchor="w",
            wraplength=760,
        ).pack(fill="x", pady=(0, 16))

        card = criar_card(frame)
        card.pack(fill="x", pady=6)

        self.lbl_aw_status = ctk.CTkLabel(
            card,
            text="⏳ Verificando status do ActivityWatch...",
            font=fonte(16, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        )
        self.lbl_aw_status.pack(fill="x", padx=22, pady=(18, 6))

        self.lbl_aw_detalhe = ctk.CTkLabel(
            card,
            text="Aguarde um instante enquanto consultamos o serviço local (porta 5600).",
            font=fonte(13),
            text_color=TEXT_MUTED,
            anchor="w",
            wraplength=720,
        )
        self.lbl_aw_detalhe.pack(fill="x", padx=22, pady=(0, 16))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=22, pady=(0, 18))

        self.btn_iniciar_aw = ctk.CTkButton(
            btn_row,
            text="▶️ Iniciar ActivityWatch agora",
            height=40,
            fg_color=SECONDARY,
            hover_color=SECONDARY_HOVER,
            font=fonte(13, "bold"),
            command=self._iniciar_aw_async,
        )
        self.btn_iniciar_aw.pack(side="left", padx=(0, 12))

        self.btn_verificar_aw = ctk.CTkButton(
            btn_row,
            text="🔄 Verificar novamente",
            height=40,
            fg_color=NEUTRAL_BTN,
            hover_color=NEUTRAL_BTN_HOVER,
            font=fonte(13),
            command=self._verificar_aw_async,
        )
        self.btn_verificar_aw.pack(side="left")

        dica = criar_card(frame, fg_color=BG_CARD_ALT)
        dica.pack(fill="x", pady=(14, 4))
        ctk.CTkLabel(
            dica,
            text=(
                "💡 Dica: você pode avançar mesmo que o ActivityWatch esteja fechado agora, "
                "mas ele precisa estar aberto durante a semana para registrar suas tarefas."
            ),
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            justify="left",
            wraplength=730,
            anchor="w",
        ).pack(fill="x", padx=18, pady=14)

        return outer

    def _verificar_aw_async(self) -> None:
        self.btn_verificar_aw.configure(state="disabled")
        self.lbl_aw_status.configure(
            text="⏳ Verificando status do ActivityWatch...",
            text_color=TEXT_PRIMARY,
        )

        def _worker() -> None:
            ok, msg = verificar_status_aw()
            self._ui(lambda: self._atualizar_ui_aw(ok, msg))

        threading.Thread(target=_worker, daemon=True).start()

    def _iniciar_aw_async(self) -> None:
        self.btn_iniciar_aw.configure(state="disabled", text="⏳ Iniciando...")
        self.btn_verificar_aw.configure(state="disabled")

        def _worker() -> None:
            ok, msg = iniciar_activitywatch(aguardar_seg=12.0)
            self._ui(lambda: self._atualizar_ui_aw(ok, msg))

        threading.Thread(target=_worker, daemon=True).start()

    def _atualizar_ui_aw(self, ok: bool, msg: str) -> None:
        if self._fechado:
            return
        self.btn_verificar_aw.configure(state="normal")
        self.btn_iniciar_aw.configure(state="normal", text="▶️ Iniciar ActivityWatch agora")
        if ok:
            self.lbl_aw_status.configure(
                text="🟢 ActivityWatch está ativo e monitorando!",
                text_color=PRIMARY_BRIGHT,
            )
            self.lbl_aw_detalhe.configure(text=msg, text_color=TEXT_SECONDARY)
            self.btn_iniciar_aw.configure(state="disabled")
        else:
            self.lbl_aw_status.configure(
                text="🔴 ActivityWatch não está aberto",
                text_color=ERROR,
            )
            self.lbl_aw_detalhe.configure(
                text=f"{msg}\nClique em 'Iniciar ActivityWatch agora' para abri-lo automaticamente.",
                text_color=TEXT_SECONDARY,
            )

    # ------------------------------------------------------------------
    # Passo 2 — Sua Conta do Polare (Descoberta Automática)
    # ------------------------------------------------------------------
    def _criar_passo_2(self) -> ctk.CTkFrame:
        outer = ctk.CTkFrame(self.container, fg_color="transparent")
        scroll = ctk.CTkScrollableFrame(outer, fg_color="transparent")
        scroll.pack(fill="both", expand=True)

        ctk.CTkLabel(
            scroll,
            text="2. Sua Conta do Polare (Descoberta Automática)",
            font=fonte(20, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", pady=(2, 6))

        ctk.CTkLabel(
            scroll,
            text=(
                "Informe seu usuário e senha do Polare/SSO IFRS. O robô vai conectar em uma "
                "janela do navegador para descobrir automaticamente seu vínculo, plano individual, "
                "processo e atividade."
            ),
            font=fonte(13),
            text_color=TEXT_SECONDARY,
            justify="left",
            wraplength=780,
            anchor="w",
        ).pack(fill="x", pady=(0, 12))

        # Card de credenciais
        cred_card = criar_card(scroll)
        cred_card.pack(fill="x", pady=(0, 12))

        grid = ctk.CTkFrame(cred_card, fg_color="transparent")
        grid.pack(fill="x", padx=20, pady=(16, 12))
        grid.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkLabel(grid, text="Usuário Polare (e-mail/SIAPE):", font=fonte(12, "bold"), text_color=TEXT_SECONDARY).grid(row=0, column=0, sticky="w", padx=(0, 8))
        ctk.CTkLabel(grid, text="Senha:", font=fonte(12, "bold"), text_color=TEXT_SECONDARY).grid(row=0, column=1, sticky="w", padx=8)
        ctk.CTkLabel(grid, text="Navegador:", font=fonte(12, "bold"), text_color=TEXT_SECONDARY).grid(row=0, column=2, sticky="w", padx=(8, 0))

        ctk.CTkEntry(
            grid,
            textvariable=self.var_usuario,
            placeholder_text="nome.sobrenome",
            height=36,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            font=fonte(13),
        ).grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(4, 0))

        senha_box = ctk.CTkFrame(grid, fg_color="transparent")
        senha_box.grid(row=1, column=1, sticky="ew", padx=8, pady=(4, 0))
        self.entry_senha = ctk.CTkEntry(
            senha_box,
            textvariable=self.var_senha,
            show="•",
            placeholder_text="Sua senha SSO",
            height=36,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            font=fonte(13),
        )
        self.entry_senha.pack(side="left", fill="x", expand=True)
        self.btn_olho_senha = ctk.CTkButton(
            senha_box,
            text="👁",
            width=36,
            height=36,
            fg_color=NEUTRAL_BTN,
            hover_color=NEUTRAL_BTN_HOVER,
            command=self._alternar_visibilidade_senha,
        )
        self.btn_olho_senha.pack(side="right", padx=(4, 0))

        ctk.CTkOptionMenu(
            grid,
            variable=self.var_navegador,
            values=list(NAVEGADOR_OPCOES.keys()),
            height=36,
            fg_color=BG_INPUT,
            button_color=NEUTRAL_BTN,
            button_hover_color=NEUTRAL_BTN_HOVER,
            font=fonte(12),
        ).grid(row=1, column=2, sticky="ew", padx=(8, 0), pady=(4, 0))

        action_row = ctk.CTkFrame(cred_card, fg_color="transparent")
        action_row.pack(fill="x", padx=20, pady=(2, 14))

        self.btn_conectar_polare = ctk.CTkButton(
            action_row,
            text="🔍 Conectar ao Polare e Buscar Meus Dados",
            height=40,
            fg_color=SECONDARY,
            hover_color=SECONDARY_HOVER,
            font=fonte(13, "bold"),
            command=self._conectar_polare_async,
        )
        self.btn_conectar_polare.pack(side="left")

        self.lbl_polare_status = ctk.CTkLabel(
            action_row,
            text="",
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            wraplength=560,
            justify="left",
            anchor="w",
        )
        self.lbl_polare_status.pack(side="left", fill="x", expand=True, padx=(14, 0))

        # Card de seleções descobertas
        sel_card = criar_card(scroll)
        sel_card.pack(fill="x", pady=(0, 10))

        s_inner = ctk.CTkFrame(sel_card, fg_color="transparent")
        s_inner.pack(fill="x", padx=20, pady=14)

        ctk.CTkLabel(
            s_inner,
            text="Vínculo:",
            font=fonte(12, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x")

        self.lbl_vinculo_unico = ctk.CTkLabel(
            s_inner,
            text="✅ Vínculo único detectado automaticamente",
            font=fonte(12, "bold"),
            text_color=PRIMARY_BRIGHT,
            fg_color=SUCCESS_BG,
            corner_radius=8,
            anchor="w",
            padx=12,
            pady=8,
        )
        self.opt_vinculo = ctk.CTkOptionMenu(
            s_inner,
            variable=self.var_vinculo_sel,
            values=[self.var_vinculo_sel.get() or "Conecte acima primeiro"],
            height=36,
            corner_radius=8,
            fg_color="#162033",
            button_color="#334155",
            button_hover_color="#475569",
            dropdown_fg_color=BG_CARD,
            dropdown_hover_color=NEUTRAL_BTN,
            dropdown_text_color=TEXT_PRIMARY,
            text_color=TEXT_PRIMARY,
            font=fonte(12),
            command=self._ao_selecionar_vinculo,
        )
        if self._vinculo_unico_detectado:
            self.lbl_vinculo_unico.pack(fill="x", pady=(4, 10))
        else:
            self.opt_vinculo.pack(fill="x", pady=(4, 10))

        self.lbl_plano_titulo = ctk.CTkLabel(
            s_inner,
            text="Plano Individual:",
            font=fonte(12, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        )
        self.lbl_plano_titulo.pack(fill="x")
        self.opt_plano = ctk.CTkOptionMenu(
            s_inner,
            variable=self.var_plano_sel,
            values=[self.var_plano_sel.get() or "Conecte acima primeiro"],
            height=36,
            corner_radius=8,
            fg_color="#162033",
            button_color="#334155",
            button_hover_color="#475569",
            dropdown_fg_color=BG_CARD,
            dropdown_hover_color=NEUTRAL_BTN,
            dropdown_text_color=TEXT_PRIMARY,
            text_color=TEXT_PRIMARY,
            font=fonte(12),
            command=self._ao_selecionar_plano,
        )
        self.opt_plano.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(
            s_inner,
            text="Processo (do seu Plano Individual):",
            font=fonte(12, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x")
        self.opt_processo = ctk.CTkOptionMenu(
            s_inner,
            variable=self.var_processo_sel,
            values=[self.var_processo_sel.get() or "Conecte acima primeiro"],
            height=36,
            corner_radius=8,
            fg_color="#162033",
            button_color="#334155",
            button_hover_color="#475569",
            dropdown_fg_color=BG_CARD,
            dropdown_hover_color=NEUTRAL_BTN,
            dropdown_text_color=TEXT_PRIMARY,
            text_color=TEXT_PRIMARY,
            font=fonte(12),
            command=self._ao_selecionar_processo,
        )
        self.opt_processo.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(
            s_inner,
            text="Atividade:",
            font=fonte(12, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x")
        self.opt_atividade = ctk.CTkOptionMenu(
            s_inner,
            variable=self.var_atividade_sel,
            values=[self.var_atividade_sel.get() or "Selecione um processo acima"],
            height=36,
            corner_radius=8,
            fg_color="#162033",
            button_color="#334155",
            button_hover_color="#475569",
            dropdown_fg_color=BG_CARD,
            dropdown_hover_color=NEUTRAL_BTN,
            dropdown_text_color=TEXT_PRIMARY,
            text_color=TEXT_PRIMARY,
            font=fonte(12),
            command=self._ao_selecionar_atividade,
        )
        self.opt_atividade.pack(fill="x", pady=(4, 2))

        # Fallback manual colapsável
        self.btn_toggle_manual = ctk.CTkButton(
            scroll,
            text="▸ Digitar códigos manualmente (avançado)",
            height=28,
            fg_color="transparent",
            hover_color=BG_CARD,
            text_color=SECONDARY_BRIGHT,
            anchor="w",
            font=fonte(12),
            command=self._toggle_manual,
        )
        self.btn_toggle_manual.pack(fill="x", pady=(2, 4))

        self.frame_manual = criar_card(scroll, fg_color=BG_CARD_ALT)
        m_grid = ctk.CTkFrame(self.frame_manual, fg_color="transparent")
        m_grid.pack(fill="x", padx=18, pady=12)
        m_grid.grid_columnconfigure((0, 1, 2, 3), weight=1)

        ctk.CTkLabel(m_grid, text="Matrícula / SIAPE (opcional):", font=fonte(11), text_color=TEXT_MUTED).grid(row=0, column=0, sticky="w", padx=(0, 6))
        ctk.CTkLabel(m_grid, text="Código do Plano Individual:", font=fonte(11), text_color=TEXT_MUTED).grid(row=0, column=1, sticky="w", padx=6)
        ctk.CTkLabel(m_grid, text="Código do Processo (value):", font=fonte(11), text_color=TEXT_MUTED).grid(row=0, column=2, sticky="w", padx=6)
        ctk.CTkLabel(m_grid, text="Código da Atividade (value):", font=fonte(11), text_color=TEXT_MUTED).grid(row=0, column=3, sticky="w", padx=(6, 0))

        ctk.CTkEntry(m_grid, textvariable=self.var_matricula_manual, height=32, fg_color=BG_INPUT).grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=(2, 0))
        ctk.CTkEntry(m_grid, textvariable=self.var_plano_id_manual, height=32, fg_color=BG_INPUT).grid(row=1, column=1, sticky="ew", padx=6, pady=(2, 0))
        ctk.CTkEntry(m_grid, textvariable=self.var_processo_val_manual, height=32, fg_color=BG_INPUT).grid(row=1, column=2, sticky="ew", padx=6, pady=(2, 0))
        ctk.CTkEntry(m_grid, textvariable=self.var_atividade_val_manual, height=32, fg_color=BG_INPUT).grid(row=1, column=3, sticky="ew", padx=(6, 0), pady=(2, 0))

        return outer

    def _alternar_visibilidade_senha(self) -> None:
        self._senha_visivel = not self._senha_visivel
        self.entry_senha.configure(show="" if self._senha_visivel else "•")
        self.btn_olho_senha.configure(text="🙈" if self._senha_visivel else "👁")

    def _toggle_manual(self) -> None:
        self._manual_visivel = not self._manual_visivel
        if self._manual_visivel:
            self.btn_toggle_manual.configure(text="▾ Ocultar códigos manuais (avançado)")
            self.frame_manual.pack(fill="x", pady=(0, 8))
        else:
            self.btn_toggle_manual.configure(text="▸ Digitar códigos manualmente (avançado)")
            self.frame_manual.pack_forget()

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

    def _conectar_polare_async(self) -> None:
        usuario = self.var_usuario.get().strip()
        senha = self.var_senha.get()
        if not usuario or not senha:
            self.lbl_polare_status.configure(
                text="⚠️ Preencha usuário e senha antes de conectar.",
                text_color=WARNING,
            )
            return

        nav_codigo = NAVEGADOR_OPCOES.get(self.var_navegador.get(), "auto")
        self.btn_conectar_polare.configure(state="disabled", text="⏳ Conectando ao Polare...")
        self.lbl_polare_status.configure(
            text="Abrindo navegador e fazendo login no SSO IFRS...",
            text_color=TEXT_SECONDARY,
        )

        def _worker() -> None:
            self._fechar_sessao_polare_sync()
            sessao = SessaoDescobertaPolare(log_cb=registrar_log)
            self._sessao_polare = sessao
            try:
                resultado = sessao.conectar(
                    url_polare=self.cfg.url_polare,
                    usuario=usuario,
                    senha=senha,
                    navegador=nav_codigo,
                    aguardar_2fa_cb=self._aguardar_2fa_threadsafe,
                )
                self._vinculo_unico_detectado = resultado.vinculo_unico
                self._vinculos = resultado.vinculos

                if resultado.vinculo_unico:
                    self._ui(lambda: self._exibir_vinculo_unico())
                    planos = sessao.carregar_planos()
                    self._ui(lambda: self._preencher_planos(planos))
                elif resultado.vinculos:
                    self._ui(lambda: self._preencher_vinculos(resultado.vinculos))
                else:
                    self._ui(
                        lambda: self.lbl_polare_status.configure(
                            text="✅ Conectado, mas nenhum vínculo foi listado.",
                            text_color=WARNING,
                        )
                    )
            except Exception as exc:
                self._fechar_sessao_polare_sync()
                msg = str(exc)
                self._ui(
                    lambda m=msg: self.lbl_polare_status.configure(
                        text=f"❌ {m}",
                        text_color=ERROR,
                    )
                )
            finally:
                self._ui(
                    lambda: self.btn_conectar_polare.configure(
                        state="normal",
                        text="🔍 Conectar ao Polare e Buscar Meus Dados",
                    )
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _exibir_vinculo_unico(self) -> None:
        self.opt_vinculo.pack_forget()
        self.lbl_vinculo_unico.pack(fill="x", pady=(4, 10), before=self.lbl_plano_titulo)
        self.lbl_polare_status.configure(
            text="✅ Conectado! Buscando seus Planos Individuais...",
            text_color=PRIMARY_BRIGHT,
        )

    def _preencher_vinculos(self, vinculos: list[VinculoPolare]) -> None:
        self.lbl_vinculo_unico.pack_forget()
        self.opt_vinculo.pack(fill="x", pady=(4, 10), before=self.lbl_plano_titulo)
        textos = [v.texto for v in vinculos]
        self.opt_vinculo.configure(values=textos)
        escolha = textos[0]
        if self.cfg.vinculo_texto and self.cfg.vinculo_texto in textos:
            escolha = self.cfg.vinculo_texto
        self.var_vinculo_sel.set(escolha)
        self.lbl_polare_status.configure(
            text=f"✅ {len(vinculos)} vínculo(s) encontrado(s). Buscando Planos Individuais...",
            text_color=PRIMARY_BRIGHT,
        )
        self._ao_selecionar_vinculo(escolha)

    def _ao_selecionar_vinculo(self, texto_sel: str) -> None:
        sessao = self._sessao_polare
        if sessao is None or self._vinculo_unico_detectado:
            return
        alvo = next((v for v in self._vinculos if v.texto == texto_sel), None)
        if alvo is None:
            return
        self.lbl_polare_status.configure(
            text="⏳ Carregando Planos Individuais do vínculo selecionado...",
            text_color=TEXT_SECONDARY,
        )

        def _worker() -> None:
            try:
                planos = sessao.carregar_planos(
                    vinculo_href=alvo.href,
                    vinculo_texto=alvo.texto,
                )
                self._ui(lambda: self._preencher_planos(planos))
            except Exception as exc:
                erro_msg = str(exc)
                self._ui(
                    lambda m=erro_msg: self.lbl_polare_status.configure(
                        text=f"❌ {m}",
                        text_color=ERROR,
                    )
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _preencher_planos(self, planos: list[PlanoPolare]) -> None:
        self._planos = planos
        if not planos:
            self._processos = []
            self._atividades = []
            self.opt_plano.configure(values=["Nenhum Plano Individual encontrado"])
            self.var_plano_sel.set("Nenhum Plano Individual encontrado")
            self.opt_processo.configure(values=["Selecione um Plano Individual válido"])
            self.var_processo_sel.set("Selecione um Plano Individual válido")
            self.opt_atividade.configure(values=["Selecione um processo acima"])
            self.var_atividade_sel.set("Selecione um processo acima")
            self.lbl_polare_status.configure(
                text="⚠️ Nenhum Plano Individual encontrado neste vínculo. Selecione outro vínculo acima.",
                text_color=WARNING,
            )
            return

        textos = [p.texto for p in planos]
        self.opt_plano.configure(values=textos)
        escolhido = planos[0]
        if self.cfg.plano_id:
            por_id = next((p for p in planos if p.id_plano == self.cfg.plano_id), None)
            if por_id is not None:
                escolhido = por_id
        elif self.cfg.plano_texto:
            por_txt = next((p for p in planos if p.texto == self.cfg.plano_texto), None)
            if por_txt is not None:
                escolhido = por_txt

        self.var_plano_sel.set(escolhido.texto)
        self.var_plano_id_manual.set(escolhido.id_plano)
        self.lbl_polare_status.configure(
            text=f"✅ {len(planos)} Plano(s) Individual(is) encontrado(s). Carregando processos...",
            text_color=PRIMARY_BRIGHT,
        )
        self._ao_selecionar_plano(escolhido.texto)

    def _ao_selecionar_plano(self, texto_sel: str) -> None:
        sessao = self._sessao_polare
        if sessao is None:
            return
        alvo = next((p for p in self._planos if p.texto == texto_sel), None)
        if alvo is None:
            return
        self.var_plano_id_manual.set(alvo.id_plano)
        self.lbl_polare_status.configure(
            text=f"⏳ Carregando processos do {alvo.texto}...",
            text_color=TEXT_SECONDARY,
        )

        def _worker() -> None:
            try:
                processos = sessao.carregar_processos(
                    plano_id=alvo.id_plano,
                    plano_href=alvo.href,
                    plano_texto=alvo.texto,
                )
                self._ui(lambda: self._preencher_processos(processos))
            except Exception as exc:
                erro_msg = str(exc)
                self._ui(
                    lambda m=erro_msg: (
                        self.opt_processo.configure(values=["Indisponível neste plano"]),
                        self.var_processo_sel.set("Indisponível neste plano"),
                        self.opt_atividade.configure(values=["Indisponível neste plano"]),
                        self.var_atividade_sel.set("Indisponível neste plano"),
                        self.lbl_polare_status.configure(text=f"⚠️ {m}", text_color=WARNING),
                    )
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _preencher_processos(self, processos: list[OpcaoSelect]) -> None:
        self._processos = processos
        if not processos:
            self.opt_processo.configure(values=["Nenhum processo encontrado"])
            self.var_processo_sel.set("Nenhum processo encontrado")
            self.lbl_polare_status.configure(
                text="⚠️ Nenhum processo disponível neste plano.",
                text_color=WARNING,
            )
            return
        textos = [p.texto for p in processos]
        self.opt_processo.configure(values=textos)
        self.var_processo_sel.set(textos[0])
        self.lbl_polare_status.configure(
            text=f"✅ {len(processos)} processo(s) encontrado(s)! Selecione processo e atividade.",
            text_color=PRIMARY_BRIGHT,
        )
        self._ao_selecionar_processo(textos[0])

    def _ao_selecionar_processo(self, texto_sel: str) -> None:
        sessao = self._sessao_polare
        if sessao is None:
            return
        alvo = next((p for p in self._processos if p.texto == texto_sel), None)
        if alvo is None:
            return
        self.var_processo_val_manual.set(alvo.valor)

        def _worker() -> None:
            try:
                atividades = sessao.carregar_atividades(alvo.valor)
                self._ui(lambda: self._preencher_atividades(atividades))
            except Exception as exc:
                erro_msg = str(exc)
                self._ui(
                    lambda m=erro_msg: self.lbl_polare_status.configure(
                        text=f"⚠️ Erro ao carregar atividades: {m}",
                        text_color=WARNING,
                    )
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _preencher_atividades(self, atividades: list[OpcaoSelect]) -> None:
        self._atividades = atividades
        if not atividades:
            self.opt_atividade.configure(values=["Nenhuma atividade encontrada"])
            self.var_atividade_sel.set("Nenhuma atividade encontrada")
            return
        textos = [a.texto for a in atividades]
        self.opt_atividade.configure(values=textos)
        escolhida = atividades[0]
        if self.cfg.atividade_valor:
            por_val = next((a for a in atividades if a.valor == self.cfg.atividade_valor), None)
            if por_val is not None:
                escolhida = por_val
        self.var_atividade_sel.set(escolhida.texto)
        self.var_atividade_val_manual.set(escolhida.valor)

    def _ao_selecionar_atividade(self, texto_sel: str) -> None:
        alvo = next((a for a in self._atividades if a.texto == texto_sel), None)
        if alvo is not None:
            self.var_atividade_val_manual.set(alvo.valor)

    def _fechar_sessao_polare_sync(self) -> None:
        sessao = self._sessao_polare
        self._sessao_polare = None
        if sessao is not None:
            try:
                sessao.fechar()
            except Exception:
                pass

    def _fechar_sessao_polare_async(self) -> None:
        if self._sessao_polare is not None:
            threading.Thread(target=self._fechar_sessao_polare_sync, daemon=True).start()

    # ------------------------------------------------------------------
    # Passo 3 — Como Resumir Suas Tarefas (IA ou Local)
    # ------------------------------------------------------------------
    def _criar_passo_3(self) -> ctk.CTkFrame:
        outer = ctk.CTkFrame(self.container, fg_color="transparent")
        scroll = ctk.CTkScrollableFrame(outer, fg_color="transparent")
        scroll.pack(fill="both", expand=True)

        ctk.CTkLabel(
            scroll,
            text="3. Como Resumir Suas Tarefas (IA ou Local)",
            font=fonte(20, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", pady=(2, 6))

        self.seg_modo = ctk.CTkSegmentedButton(
            scroll,
            values=[MODO_GEMINI_LABEL, MODO_LOCAL_LABEL],
            variable=self.var_modo_resumo,
            height=38,
            font=fonte(12, "bold"),
            selected_color=PRIMARY,
            selected_hover_color=PRIMARY_HOVER,
            command=lambda _: self._atualizar_visibilidade_gemini(),
        )
        self.seg_modo.pack(fill="x", pady=(4, 12))

        # Painel Gemini
        self.card_gemini = criar_card(scroll)
        self.card_gemini.pack(fill="x", pady=(0, 12))

        g_inner = ctk.CTkFrame(self.card_gemini, fg_color="transparent")
        g_inner.pack(fill="x", padx=20, pady=14)

        g_top = ctk.CTkFrame(g_inner, fg_color="transparent")
        g_top.pack(fill="x")

        ctk.CTkLabel(
            g_top,
            text=(
                "1. Clique no botão ao lado e entre com sua conta Google\n"
                "2. Clique em 'Create API key'\n"
                "3. Copie e cole a chave abaixo"
            ),
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            justify="left",
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            g_top,
            text="🌐 Abrir Google AI Studio\n(Criar chave grátis)",
            width=210,
            height=48,
            fg_color=SECONDARY,
            hover_color=SECONDARY_HOVER,
            font=fonte(12, "bold"),
            command=lambda: webbrowser.open("https://aistudio.google.com/apikey"),
        ).pack(side="right", padx=(12, 0))

        ctk.CTkLabel(
            g_inner,
            text="Chave de API do Gemini:",
            font=fonte(12, "bold"),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(fill="x", pady=(10, 4))

        key_row = ctk.CTkFrame(g_inner, fg_color="transparent")
        key_row.pack(fill="x")

        ctk.CTkEntry(
            key_row,
            textvariable=self.var_gemini_key,
            placeholder_text="AIzaSy...",
            show="•",
            height=36,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            font=fonte(13),
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.btn_testar_gemini = ctk.CTkButton(
            key_row,
            text="🧪 Testar Chave",
            width=130,
            height=36,
            fg_color=NEUTRAL_BTN,
            hover_color=NEUTRAL_BTN_HOVER,
            font=fonte(12, "bold"),
            command=self._testar_gemini_async,
        )
        self.btn_testar_gemini.pack(side="right")

        self.lbl_gemini_teste = ctk.CTkLabel(
            g_inner,
            text="",
            font=fonte(12),
            text_color=TEXT_MUTED,
            anchor="w",
            wraplength=700,
        )
        self.lbl_gemini_teste.pack(fill="x", pady=(6, 0))

        # Perfil do setor (usado em ambos os modos)
        perfil_card = criar_card(scroll)
        perfil_card.pack(fill="x", pady=(0, 8))
        p_inner = ctk.CTkFrame(perfil_card, fg_color="transparent")
        p_inner.pack(fill="x", padx=20, pady=14)

        ctk.CTkLabel(
            p_inner,
            text="Perfil do seu Setor (melhora o resumo nos dois modos):",
            font=fonte(13, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(p_inner, text="Nome do seu Setor / Campus:", font=fonte(12), text_color=TEXT_SECONDARY, anchor="w").pack(fill="x")
        ctk.CTkEntry(
            p_inner,
            textvariable=self.var_setor,
            placeholder_text="Ex.: Coordenação de Registros Acadêmicos - Reitoria",
            height=34,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            font=fonte(12),
        ).pack(fill="x", pady=(2, 8))

        ctk.CTkLabel(
            p_inner,
            text="Seus e-mails institucionais (separados por vírgula):",
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(fill="x")
        ctk.CTkEntry(
            p_inner,
            textvariable=self.var_emails,
            placeholder_text="Ex.: nome.sobrenome@ifrs.edu.br, setor@ifrs.edu.br",
            height=34,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            font=fonte(12),
        ).pack(fill="x", pady=(2, 10))

        checks = ctk.CTkFrame(p_inner, fg_color="transparent")
        checks.pack(fill="x", pady=(0, 8))
        ctk.CTkCheckBox(checks, text="Identificar chamados GLPI", variable=self.var_glpi, font=fonte(12)).pack(side="left", padx=(0, 16))
        ctk.CTkCheckBox(checks, text="Listar reuniões do Google Meet", variable=self.var_meet, font=fonte(12)).pack(side="left", padx=(0, 16))
        ctk.CTkCheckBox(checks, text="Contabilizar atendimentos do Google Chat", variable=self.var_chat, font=fonte(12)).pack(side="left")

        ctk.CTkLabel(
            p_inner,
            text="Instruções extras sobre sua rotina (opcional):",
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(fill="x")
        self.txt_instrucoes = ctk.CTkTextbox(
            p_inner,
            height=64,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            border_width=1,
            font=fonte(12),
        )
        self.txt_instrucoes.pack(fill="x", pady=(2, 0))
        if self.cfg.instrucoes_extras:
            self.txt_instrucoes.insert("1.0", self.cfg.instrucoes_extras)

        self._atualizar_visibilidade_gemini()
        return outer

    def _atualizar_visibilidade_gemini(self) -> None:
        if self.var_modo_resumo.get() == MODO_GEMINI_LABEL:
            self.card_gemini.pack(fill="x", pady=(0, 12), after=self.seg_modo)
        else:
            self.card_gemini.pack_forget()

    def _testar_gemini_async(self) -> None:
        chave = self.var_gemini_key.get().strip()
        if not chave:
            self.lbl_gemini_teste.configure(
                text="⚠️ Cole sua chave de API do Gemini antes de testar.",
                text_color=WARNING,
            )
            return
        self.btn_testar_gemini.configure(state="disabled", text="⏳ Testando...")
        self.lbl_gemini_teste.configure(text="Validando chave no Google AI...", text_color=TEXT_SECONDARY)

        def _worker() -> None:
            ok, msg = testar_chave_gemini(chave)
            self._ui(lambda: self._fim_teste_gemini(ok, msg))

        threading.Thread(target=_worker, daemon=True).start()

    def _fim_teste_gemini(self, ok: bool, msg: str) -> None:
        if self._fechado:
            return
        self.btn_testar_gemini.configure(state="normal", text="🧪 Testar Chave")
        self.lbl_gemini_teste.configure(
            text=msg,
            text_color=PRIMARY_BRIGHT if ok else ERROR,
        )

    # ------------------------------------------------------------------
    # Passo 4 — Coleta Automática Inteligente
    # ------------------------------------------------------------------
    def _criar_passo_4(self) -> ctk.CTkFrame:
        outer = ctk.CTkFrame(self.container, fg_color="transparent")
        frame = ctk.CTkScrollableFrame(outer, fg_color="transparent")
        frame.pack(fill="both", expand=True)

        ctk.CTkLabel(
            frame,
            text="4. Coleta Automática ao Abrir o Aplicativo",
            font=fonte(20, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", pady=(4, 8))

        ctk.CTkLabel(
            frame,
            text=(
                "Para sua praticidade e total compatibilidade com o antivírus do Windows, "
                "o Robô Polare não precisa criar tarefas em segundo plano no sistema: "
                "basta abri-lo quando quiser revisar e lançar sua semana."
            ),
            font=fonte(13),
            text_color=TEXT_SECONDARY,
            justify="left",
            wraplength=760,
            anchor="w",
        ).pack(fill="x", pady=(0, 16))

        card = criar_card(frame)
        card.pack(fill="x")
        c_inner = ctk.CTkFrame(card, fg_color="transparent")
        c_inner.pack(fill="x", padx=24, pady=20)

        ctk.CTkSwitch(
            c_inner,
            text="⚡ Coletar e resumir minhas tarefas automaticamente na 1ª abertura do dia",
            variable=self.var_coleta_auto,
            font=fonte(14, "bold"),
            progress_color=PRIMARY,
        ).pack(anchor="w", pady=(0, 10))

        ctk.CTkLabel(
            c_inner,
            text=(
                "Com essa opção ativa, sempre que você abrir o Robô Polare (por exemplo na sexta-feira "
                "à tarde ou na segunda-feira de manhã), ele já consulta o ActivityWatch e monta sua "
                "lista de entregas automaticamente para você apenas revisar e clicar em Lançar."
            ),
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            justify="left",
            wraplength=710,
            anchor="w",
        ).pack(fill="x")

        info = criar_card(frame, fg_color=BG_CARD_ALT)
        info.pack(fill="x", pady=(14, 4))
        ctk.CTkLabel(
            info,
            text=(
                "💡 Lembrete: quem monitora suas janelas durante a semana é o ActivityWatch "
                "(que fica ativo discretamente perto do relógio do Windows).\n"
                "Você poderá alterar qualquer opção depois clicando em ⚙️ Configurações."
            ),
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            justify="left",
            wraplength=730,
            anchor="w",
        ).pack(fill="x", padx=18, pady=14)

        return outer

    # ------------------------------------------------------------------
    # Navegação e conclusão
    # ------------------------------------------------------------------
    def _mostrar_passo(self, num: int) -> None:
        if self.passo_atual == 2 and num != 2:
            self._fechar_sessao_polare_async()

        for frame in self.frames.values():
            frame.pack_forget()

        self.passo_atual = num
        self.frames[num].pack(fill="both", expand=True)
        self.lbl_passo.configure(text=f"Passo {num} de 4")
        self.prog_passos.set(num / 4.0)

        self.btn_voltar.configure(state="normal" if num > 1 else "disabled")
        if num == 4:
            self.btn_proximo.configure(text="✅ Concluir e Começar a Usar", width=230)
        else:
            self.btn_proximo.configure(text="Próximo →", width=150)

        if num == 1:
            self._verificar_aw_async()

    def _voltar(self) -> None:
        if self.passo_atual > 1:
            self._mostrar_passo(self.passo_atual - 1)

    def _proximo(self) -> None:
        if self.passo_atual < 4:
            self._mostrar_passo(self.passo_atual + 1)
        else:
            self._concluir()

    def _coletar_config_atual(self) -> AppConfig:
        cfg = self.cfg
        cfg.usuario = self.var_usuario.get().strip()
        cfg.senha = self.var_senha.get()
        cfg.navegador_preferido = NAVEGADOR_OPCOES.get(self.var_navegador.get(), "auto")
        cfg.matricula = self.var_matricula_manual.get().strip()
        cfg.vinculo_unico = self._vinculo_unico_detectado

        # Vínculo selecionado
        if self._vinculo_unico_detectado:
            cfg.vinculo_texto = ""
            cfg.vinculo_href = ""
        else:
            v_texto = self.var_vinculo_sel.get().strip()
            v_obj = next((v for v in self._vinculos if v.texto == v_texto), None)
            if v_obj is not None:
                cfg.vinculo_texto = v_obj.texto
                cfg.vinculo_href = v_obj.href
            elif v_texto and v_texto not in ("Selecione...", "Conecte acima primeiro"):
                cfg.vinculo_texto = v_texto

        # Plano Individual selecionado
        pl_texto = self.var_plano_sel.get().strip()
        pl_obj = next((p for p in self._planos if p.texto == pl_texto), None)
        if pl_obj is not None:
            cfg.plano_id = pl_obj.id_plano
            cfg.plano_texto = pl_obj.texto
            cfg.plano_href = pl_obj.href
        else:
            id_manual = self.var_plano_id_manual.get().strip()
            if id_manual:
                cfg.plano_id = id_manual
            if pl_texto and pl_texto not in (
                "Selecione...",
                "Conecte acima primeiro",
                "Nenhum Plano Individual encontrado",
            ):
                cfg.plano_texto = pl_texto

        # Processo selecionado
        p_texto = self.var_processo_sel.get().strip()
        p_obj = next((p for p in self._processos if p.texto == p_texto), None)
        if p_obj is not None:
            cfg.processo_valor = p_obj.valor
            cfg.processo_texto = p_obj.texto
        else:
            if self.var_processo_val_manual.get().strip():
                cfg.processo_valor = self.var_processo_val_manual.get().strip()
            if p_texto and p_texto not in ("Selecione...", "Conecte acima primeiro", "Nenhum processo encontrado"):
                cfg.processo_texto = p_texto

        # Atividade selecionada
        a_texto = self.var_atividade_sel.get().strip()
        a_obj = next((a for a in self._atividades if a.texto == a_texto), None)
        if a_obj is not None:
            cfg.atividade_valor = a_obj.valor
            cfg.atividade_texto = a_obj.texto
        else:
            if self.var_atividade_val_manual.get().strip():
                cfg.atividade_valor = self.var_atividade_val_manual.get().strip()
            if a_texto and a_texto not in ("Selecione...", "Selecione um processo acima", "Nenhuma atividade encontrada"):
                cfg.atividade_texto = a_texto

        # Modo e perfil
        cfg.modo_resumo = "gemini" if self.var_modo_resumo.get() == MODO_GEMINI_LABEL else "local"
        cfg.gemini_api_key = self.var_gemini_key.get().strip()
        cfg.setor = self.var_setor.get().strip()
        cfg.emails_institucionais = [
            e.strip() for e in self.var_emails.get().split(",") if e.strip()
        ]
        cfg.usar_padrao_glpi = bool(self.var_glpi.get())
        cfg.usar_padrao_meet = bool(self.var_meet.get())
        cfg.usar_padrao_chat = bool(self.var_chat.get())
        cfg.instrucoes_extras = self.txt_instrucoes.get("1.0", "end").strip()

        # Coleta automática ao abrir
        cfg.coleta_automatica_ao_abrir = bool(self.var_coleta_auto.get())
        cfg.agendamento_ativo = False
        return cfg

    def _concluir(self) -> None:
        self.btn_proximo.configure(state="disabled", text="Salvando...")
        cfg = self._coletar_config_atual()

        cfg.onboarding_concluido = True
        salvar_config(cfg)
        self._fechar_sessao_polare_async()

        if self.on_concluir is not None:
            self.on_concluir(cfg)

        self._fechado = True
        self.destroy()

    def _ao_fechar(self) -> None:
        self._fechado = True
        self._fechar_sessao_polare_async()
        self.destroy()

    def _ui(self, fn: Callable[[], None]) -> None:
        if not self._fechado:
            try:
                self.after(0, fn)
            except Exception:
                pass
