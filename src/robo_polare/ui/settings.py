"""Janela de Configurações (3 abas) do Robô Polare."""

from __future__ import annotations

import os
import threading
import webbrowser
from tkinter import messagebox
from typing import Callable

import customtkinter as ctk

from robo_polare import __version__
from robo_polare.config import AppConfig, salvar_config
from robo_polare.paths import get_app_data_dir, registrar_log
from robo_polare.polare_bot import (
    OpcaoSelect,
    PlanoPolare,
    SessaoDescobertaPolare,
    VinculoPolare,
)
from robo_polare.scheduler import (
    DIAS_SEMANA_PT,
    ativar_agendamento,
    consultar_agendamento,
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
from robo_polare.ui.wizard import (
    DIA_PT_PARA_CODIGO,
    DIAS_LISTA_PT,
    MODO_GEMINI_LABEL,
    MODO_LOCAL_LABEL,
    NAVEGADOR_LABELS,
    NAVEGADOR_OPCOES,
)


class JanelaConfiguracoes(ctk.CTkToplevel):
    """Janela de configurações com 3 abas para ajustes pós-onboarding."""

    def __init__(
        self,
        parent: ctk.CTk,
        cfg: AppConfig,
        on_salvar: Callable[[AppConfig], None] | None = None,
        on_abrir_wizard: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.on_salvar = on_salvar
        self.on_abrir_wizard = on_abrir_wizard
        self._fechado = False

        self._sessao_polare: SessaoDescobertaPolare | None = None
        self._vinculos: list[VinculoPolare] = []
        self._planos: list[PlanoPolare] = []
        self._processos: list[OpcaoSelect] = []
        self._atividades: list[OpcaoSelect] = []
        self._vinculo_unico = cfg.vinculo_unico
        self._senha_visivel = False
        self._manual_visivel = False

        # Variáveis
        self.var_usuario = ctk.StringVar(value=cfg.usuario)
        self.var_senha = ctk.StringVar(value=cfg.senha)
        self.var_navegador = ctk.StringVar(
            value=NAVEGADOR_LABELS.get(cfg.navegador_preferido, "Automático (Chrome ou Edge)")
        )
        self.var_matricula = ctk.StringVar(value=cfg.matricula)
        self.var_vinculo_sel = ctk.StringVar(value=cfg.vinculo_texto or "")
        self.var_vinculo_href = ctk.StringVar(value=cfg.vinculo_href)
        self.var_plano_texto = ctk.StringVar(value=limpar_rotulo_plano(cfg.plano_texto))
        self.var_plano_id = ctk.StringVar(value=cfg.plano_id)
        self.var_plano_href = ctk.StringVar(value=cfg.plano_href)
        self.var_processo_texto = ctk.StringVar(value=cfg.processo_texto)
        self.var_processo_valor = ctk.StringVar(value=cfg.processo_valor)
        self.var_atividade_texto = ctk.StringVar(value=cfg.atividade_texto)
        self.var_atividade_valor = ctk.StringVar(value=cfg.atividade_valor)

        self.var_modo_resumo = ctk.StringVar(
            value=MODO_GEMINI_LABEL if cfg.modo_resumo == "gemini" else MODO_LOCAL_LABEL
        )
        self.var_gemini_key = ctk.StringVar(value=cfg.gemini_api_key)
        self.var_setor = ctk.StringVar(value=cfg.setor)
        self.var_emails = ctk.StringVar(value=", ".join(cfg.emails_institucionais))
        self.var_glpi = ctk.BooleanVar(value=cfg.usar_padrao_glpi)
        self.var_meet = ctk.BooleanVar(value=cfg.usar_padrao_meet)
        self.var_chat = ctk.BooleanVar(value=cfg.usar_padrao_chat)

        self.var_coleta_auto = ctk.BooleanVar(value=cfg.coleta_automatica_ao_abrir)

        self.title(f"Configurações — Robô Polare v{__version__}")
        self.configure(fg_color=BG_APP)
        ajustar_minsize_seguro(self, 640, 460)
        aplicar_icone(self)
        self.transient(parent)
        self.grab_set()
        centralizar_janela(
            self,
            840,
            650,
            parent,
            ocupar_largura=False,
        )
        aplicar_barra_titulo_escura(self)
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)

        self._construir_ui()

    def _construir_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=0)
        header.pack(fill="x")

        h_inner = ctk.CTkFrame(header, fg_color="transparent")
        h_inner.pack(fill="x", padx=24, pady=12)

        self.lbl_versao_badge = ctk.CTkLabel(
            h_inner,
            text=f"Versão v{__version__}",
            font=fonte(12, "bold"),
            text_color=PRIMARY_BRIGHT,
            fg_color=BG_INPUT,
            corner_radius=8,
            padx=12,
            pady=4,
        )
        self.lbl_versao_badge.pack(side="right", padx=(12, 0))

        ctk.CTkLabel(
            h_inner,
            text="⚙️  Configurações do Robô Polare",
            font=fonte(18, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        self.tabs = ctk.CTkTabview(
            self,
            fg_color=BG_CARD,
            segmented_button_fg_color=BG_INPUT,
            segmented_button_selected_color=PRIMARY,
            segmented_button_selected_hover_color=PRIMARY_HOVER,
            segmented_button_unselected_color=BG_INPUT,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        self.tabs.pack(fill="both", expand=True, padx=20, pady=14)

        tab_conta = self.tabs.add("1. Conta & Polare")
        tab_ia = self.tabs.add("2. IA & Perfil do Setor")
        tab_sistema = self.tabs.add("3. Automação & Sistema")

        self._montar_aba_conta(tab_conta)
        self._montar_aba_ia(tab_ia)
        self._montar_aba_sistema(tab_sistema)

        footer = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=0, height=64)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)

        f_inner = ctk.CTkFrame(footer, fg_color="transparent")
        f_inner.pack(fill="both", expand=True, padx=24, pady=12)

        ctk.CTkButton(
            f_inner,
            text="Cancelar",
            width=120,
            height=38,
            fg_color=NEUTRAL_BTN,
            hover_color=NEUTRAL_BTN_HOVER,
            font=fonte(13),
            command=self._ao_fechar,
        ).pack(side="left")

        ctk.CTkButton(
            f_inner,
            text="💾 Salvar Configurações",
            width=190,
            height=38,
            fg_color=PRIMARY,
            hover_color=PRIMARY_HOVER,
            font=fonte(13, "bold"),
            command=self._salvar,
        ).pack(side="right")

        ctk.CTkLabel(
            f_inner,
            text=f"Robô Polare v{__version__}",
            font=fonte(12),
            text_color=TEXT_MUTED,
        ).pack(side="left", padx=16)

    # ------------------------------------------------------------------
    # Aba 1 — Conta & Polare
    # ------------------------------------------------------------------
    def _montar_aba_conta(self, parent: ctk.CTkFrame) -> None:
        scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=6, pady=6)

        grid = ctk.CTkFrame(scroll, fg_color="transparent")
        grid.pack(fill="x", pady=(4, 10))
        grid.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkLabel(grid, text="Usuário Polare:", font=fonte(12, "bold"), text_color=TEXT_SECONDARY).grid(row=0, column=0, sticky="w", padx=(0, 8))
        ctk.CTkLabel(grid, text="Senha:", font=fonte(12, "bold"), text_color=TEXT_SECONDARY).grid(row=0, column=1, sticky="w", padx=8)
        ctk.CTkLabel(grid, text="Navegador:", font=fonte(12, "bold"), text_color=TEXT_SECONDARY).grid(row=0, column=2, sticky="w", padx=(8, 0))

        ctk.CTkEntry(grid, textvariable=self.var_usuario, height=34, fg_color=BG_INPUT, border_color=BORDER_SUBTLE).grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(4, 0))

        s_box = ctk.CTkFrame(grid, fg_color="transparent")
        s_box.grid(row=1, column=1, sticky="ew", padx=8, pady=(4, 0))
        self.entry_senha = ctk.CTkEntry(s_box, textvariable=self.var_senha, show="•", height=34, fg_color=BG_INPUT, border_color=BORDER_SUBTLE)
        self.entry_senha.pack(side="left", fill="x", expand=True)
        self.btn_olho = ctk.CTkButton(s_box, text="👁", width=34, height=34, fg_color=NEUTRAL_BTN, hover_color=NEUTRAL_BTN_HOVER, command=self._toggle_senha)
        self.btn_olho.pack(side="right", padx=(4, 0))

        ctk.CTkOptionMenu(
            grid,
            variable=self.var_navegador,
            values=list(NAVEGADOR_OPCOES.keys()),
            height=34,
            fg_color=BG_INPUT,
            button_color=NEUTRAL_BTN,
        ).grid(row=1, column=2, sticky="ew", padx=(8, 0), pady=(4, 0))

        act = ctk.CTkFrame(scroll, fg_color="transparent")
        act.pack(fill="x", pady=(6, 12))
        self.btn_redescobrir = ctk.CTkButton(
            act,
            text="🔍 Reconectar ao Polare e Atualizar Lista",
            height=38,
            fg_color=SECONDARY,
            hover_color=SECONDARY_HOVER,
            font=fonte(12, "bold"),
            command=self._redescobrir_async,
        )
        self.btn_redescobrir.pack(side="left")

        self.lbl_polare_msg = ctk.CTkLabel(
            act,
            text="",
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            wraplength=540,
            justify="left",
            anchor="w",
        )
        self.lbl_polare_msg.pack(side="left", fill="x", expand=True, padx=(12, 0))

        card = criar_card(scroll, fg_color=BG_CARD_ALT)
        card.pack(fill="x", pady=(0, 8))
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=12)

        self.lbl_vinculo_badge = ctk.CTkLabel(
            inner,
            text="✅ Vínculo único detectado automaticamente",
            font=fonte(12, "bold"),
            text_color=PRIMARY_BRIGHT,
            fg_color=SUCCESS_BG,
            corner_radius=8,
            anchor="w",
            padx=10,
            pady=6,
        )
        self.opt_vinculo = ctk.CTkOptionMenu(
            inner,
            variable=self.var_vinculo_sel,
            values=[self.var_vinculo_sel.get() or "Clique em reconectar"],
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
            command=self._ao_trocar_vinculo,
        )
        ctk.CTkLabel(inner, text="Vínculo:", font=fonte(12, "bold"), text_color=TEXT_PRIMARY, anchor="w").pack(fill="x")
        if self._vinculo_unico:
            self.lbl_vinculo_badge.pack(fill="x", pady=(4, 10))
        else:
            self.opt_vinculo.pack(fill="x", pady=(4, 10))

        self.lbl_plano_titulo = ctk.CTkLabel(
            inner,
            text="Plano Individual:",
            font=fonte(12, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        )
        self.lbl_plano_titulo.pack(fill="x")
        self.opt_plano = ctk.CTkOptionMenu(
            inner,
            variable=self.var_plano_texto,
            values=[self.var_plano_texto.get() or "Clique em reconectar"],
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
            command=self._ao_trocar_plano,
        )
        self.opt_plano.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(inner, text="Processo:", font=fonte(12, "bold"), text_color=TEXT_PRIMARY, anchor="w").pack(fill="x")
        self.opt_processo = ctk.CTkOptionMenu(
            inner,
            variable=self.var_processo_texto,
            values=[self.var_processo_texto.get() or "Clique em reconectar"],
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
            command=self._ao_trocar_processo,
        )
        self.opt_processo.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(inner, text="Atividade:", font=fonte(12, "bold"), text_color=TEXT_PRIMARY, anchor="w").pack(fill="x")
        self.opt_atividade = ctk.CTkOptionMenu(
            inner,
            variable=self.var_atividade_texto,
            values=[self.var_atividade_texto.get() or "Clique em reconectar"],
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
            command=self._ao_trocar_atividade,
        )
        self.opt_atividade.pack(fill="x", pady=(4, 6))

        self.btn_toggle_manual = ctk.CTkButton(
            scroll,
            text="▸ Códigos manuais (avançado)",
            height=28,
            fg_color="transparent",
            hover_color=BG_CARD_ALT,
            text_color=SECONDARY_BRIGHT,
            anchor="w",
            font=fonte(12),
            command=self._toggle_manual,
        )
        self.btn_toggle_manual.pack(fill="x", pady=(2, 4))

        self.frame_manual = criar_card(scroll, fg_color=BG_CARD_ALT)
        cod_grid = ctk.CTkFrame(self.frame_manual, fg_color="transparent")
        cod_grid.pack(fill="x", padx=16, pady=12)
        cod_grid.grid_columnconfigure((0, 1, 2, 3), weight=1)
        ctk.CTkLabel(cod_grid, text="Matrícula / SIAPE:", font=fonte(11), text_color=TEXT_MUTED).grid(row=0, column=0, sticky="w", padx=(0, 6))
        ctk.CTkLabel(cod_grid, text="Código do Plano:", font=fonte(11), text_color=TEXT_MUTED).grid(row=0, column=1, sticky="w", padx=6)
        ctk.CTkLabel(cod_grid, text="Código do Processo:", font=fonte(11), text_color=TEXT_MUTED).grid(row=0, column=2, sticky="w", padx=6)
        ctk.CTkLabel(cod_grid, text="Código da Atividade:", font=fonte(11), text_color=TEXT_MUTED).grid(row=0, column=3, sticky="w", padx=(6, 0))
        ctk.CTkEntry(cod_grid, textvariable=self.var_matricula, height=30, fg_color=BG_INPUT).grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=(2, 0))
        ctk.CTkEntry(cod_grid, textvariable=self.var_plano_id, height=30, fg_color=BG_INPUT).grid(row=1, column=1, sticky="ew", padx=6, pady=(2, 0))
        ctk.CTkEntry(cod_grid, textvariable=self.var_processo_valor, height=30, fg_color=BG_INPUT).grid(row=1, column=2, sticky="ew", padx=6, pady=(2, 0))
        ctk.CTkEntry(cod_grid, textvariable=self.var_atividade_valor, height=30, fg_color=BG_INPUT).grid(row=1, column=3, sticky="ew", padx=(6, 0), pady=(2, 0))

    def _toggle_manual(self) -> None:
        self._manual_visivel = not self._manual_visivel
        if self._manual_visivel:
            self.btn_toggle_manual.configure(text="▾ Ocultar códigos manuais (avançado)")
            self.frame_manual.pack(fill="x", pady=(0, 8))
        else:
            self.btn_toggle_manual.configure(text="▸ Códigos manuais (avançado)")
            self.frame_manual.pack_forget()

    def _toggle_senha(self) -> None:
        self._senha_visivel = not self._senha_visivel
        self.entry_senha.configure(show="" if self._senha_visivel else "•")
        self.btn_olho.configure(text="🙈" if self._senha_visivel else "👁")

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

    def _redescobrir_async(self) -> None:
        usuario = self.var_usuario.get().strip()
        senha = self.var_senha.get()
        if not usuario or not senha:
            self.lbl_polare_msg.configure(text="⚠️ Preencha usuário e senha primeiro.", text_color=WARNING)
            return

        nav = NAVEGADOR_OPCOES.get(self.var_navegador.get(), "auto")
        self.btn_redescobrir.configure(state="disabled", text="⏳ Conectando...")
        self.lbl_polare_msg.configure(text="Abrindo navegador para descoberta...", text_color=TEXT_SECONDARY)

        def _worker() -> None:
            self._fechar_sessao_sync()
            sessao = SessaoDescobertaPolare(log_cb=registrar_log)
            self._sessao_polare = sessao
            try:
                res = sessao.conectar(
                    url_polare=self.cfg.url_polare,
                    usuario=usuario,
                    senha=senha,
                    navegador=nav,
                    aguardar_2fa_cb=self._aguardar_2fa_threadsafe,
                )
                self._vinculo_unico = res.vinculo_unico
                self._vinculos = res.vinculos
                if res.vinculo_unico:
                    self._ui(
                        lambda: (
                            self.opt_vinculo.pack_forget(),
                            self.lbl_vinculo_badge.pack(fill="x", pady=(4, 8), before=self.lbl_plano_titulo),
                        )
                    )
                    planos = sessao.carregar_planos()
                    self._ui(lambda: self._preencher_planos(planos))
                elif res.vinculos:
                    self._ui(lambda: self._preencher_vinculos(res.vinculos))
            except Exception as exc:
                self._fechar_sessao_sync()
                erro_msg = str(exc)
                self._ui(lambda m=erro_msg: self.lbl_polare_msg.configure(text=f"❌ {m}", text_color=ERROR))
            finally:
                self._ui(lambda: self.btn_redescobrir.configure(state="normal", text="🔍 Reconectar ao Polare e Atualizar Lista"))

        threading.Thread(target=_worker, daemon=True).start()

    def _preencher_vinculos(self, vinculos: list[VinculoPolare]) -> None:
        self.lbl_vinculo_badge.pack_forget()
        self.opt_vinculo.pack(fill="x", pady=(4, 8), before=self.lbl_plano_titulo)
        vals = [v.texto for v in vinculos]
        self.opt_vinculo.configure(values=vals)
        escolha = vals[0]
        if self.cfg.vinculo_texto and self.cfg.vinculo_texto in vals:
            escolha = self.cfg.vinculo_texto
        self.var_vinculo_sel.set(escolha)
        self._ao_trocar_vinculo(escolha)

    def _ao_trocar_vinculo(self, texto: str) -> None:
        alvo = next((v for v in self._vinculos if v.texto == texto), None)
        if not alvo or self._sessao_polare is None:
            return
        self.var_vinculo_href.set(alvo.href)
        self.lbl_polare_msg.configure(
            text="⏳ Buscando Planos Individuais do vínculo...",
            text_color=TEXT_SECONDARY,
        )

        def _worker() -> None:
            try:
                planos = self._sessao_polare.carregar_planos(alvo.href, alvo.texto)
                self._ui(lambda: self._preencher_planos(planos))
            except Exception as exc:
                erro_msg = str(exc)
                self._ui(lambda m=erro_msg: self.lbl_polare_msg.configure(text=f"❌ {m}", text_color=ERROR))

        threading.Thread(target=_worker, daemon=True).start()

    def _preencher_planos(self, planos: list[PlanoPolare]) -> None:
        self._planos = planos
        if not planos:
            self._processos = []
            self._atividades = []
            self.opt_plano.configure(values=["Nenhum Plano Individual encontrado"])
            self.var_plano_texto.set("Nenhum Plano Individual encontrado")
            self.lbl_polare_msg.configure(
                text="⚠️ Nenhum Plano Individual encontrado neste vínculo.",
                text_color=WARNING,
            )
            return
        vals = [p.texto for p in planos]
        self.opt_plano.configure(values=vals)
        escolhido = planos[0]
        if self.cfg.plano_id:
            por_id = next((p for p in planos if p.id_plano == self.cfg.plano_id), None)
            if por_id is not None:
                escolhido = por_id
        elif self.cfg.plano_texto:
            por_txt = next((p for p in planos if p.texto == self.cfg.plano_texto), None)
            if por_txt is not None:
                escolhido = por_txt
        self.var_plano_texto.set(escolhido.texto)
        self.var_plano_id.set(escolhido.id_plano)
        self.var_plano_href.set(escolhido.href)
        self.lbl_polare_msg.configure(
            text=f"✅ {len(planos)} Plano(s) Individual(is) encontrado(s)! Carregando processos...",
            text_color=PRIMARY_BRIGHT,
        )
        self._ao_trocar_plano(escolhido.texto)

    def _ao_trocar_plano(self, texto: str) -> None:
        alvo = next((p for p in self._planos if p.texto == texto), None)
        if not alvo or self._sessao_polare is None:
            return
        self.var_plano_id.set(alvo.id_plano)
        self.var_plano_href.set(alvo.href)
        self.lbl_polare_msg.configure(
            text=f"⏳ Carregando processos do {alvo.texto}...",
            text_color=TEXT_SECONDARY,
        )

        def _worker() -> None:
            try:
                procs = self._sessao_polare.carregar_processos(
                    plano_id=alvo.id_plano,
                    plano_href=alvo.href,
                    plano_texto=alvo.texto,
                )
                self._ui(lambda: self._preencher_processos(procs))
            except Exception as exc:
                erro_msg = str(exc)
                self._ui(
                    lambda m=erro_msg: (
                        self.opt_processo.configure(values=["Indisponível neste plano"]),
                        self.var_processo_texto.set("Indisponível neste plano"),
                        self.opt_atividade.configure(values=["Indisponível neste plano"]),
                        self.var_atividade_texto.set("Indisponível neste plano"),
                        self.lbl_polare_msg.configure(text=f"⚠️ {m}", text_color=WARNING),
                    )
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _preencher_processos(self, procs: list[OpcaoSelect]) -> None:
        self._processos = procs
        if not procs:
            self.lbl_polare_msg.configure(text="⚠️ Nenhum processo encontrado.", text_color=WARNING)
            return
        vals = [p.texto for p in procs]
        self.opt_processo.configure(values=vals)
        self.var_processo_texto.set(vals[0])
        self.lbl_polare_msg.configure(text=f"✅ {len(procs)} processo(s) carregado(s)!", text_color=PRIMARY_BRIGHT)
        self._ao_trocar_processo(vals[0])

    def _ao_trocar_processo(self, texto: str) -> None:
        alvo = next((p for p in self._processos if p.texto == texto), None)
        if not alvo or self._sessao_polare is None:
            return
        self.var_processo_valor.set(alvo.valor)

        def _worker() -> None:
            try:
                ativs = self._sessao_polare.carregar_atividades(alvo.valor)
                self._ui(lambda: self._preencher_atividades(ativs))
            except Exception as exc:
                erro_msg = str(exc)
                self._ui(lambda m=erro_msg: self.lbl_polare_msg.configure(text=f"⚠️ {m}", text_color=WARNING))

        threading.Thread(target=_worker, daemon=True).start()

    def _preencher_atividades(self, ativs: list[OpcaoSelect]) -> None:
        self._atividades = ativs
        if not ativs:
            return
        vals = [a.texto for a in ativs]
        self.opt_atividade.configure(values=vals)
        self.var_atividade_texto.set(vals[0])
        self.var_atividade_valor.set(ativs[0].valor)

    def _ao_trocar_atividade(self, texto: str) -> None:
        alvo = next((a for a in self._atividades if a.texto == texto), None)
        if alvo:
            self.var_atividade_valor.set(alvo.valor)

    # ------------------------------------------------------------------
    # Aba 2 — IA & Perfil do Setor
    # ------------------------------------------------------------------
    def _montar_aba_ia(self, parent: ctk.CTkFrame) -> None:
        scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=6, pady=6)

        self.seg_modo = ctk.CTkSegmentedButton(
            scroll,
            values=[MODO_GEMINI_LABEL, MODO_LOCAL_LABEL],
            variable=self.var_modo_resumo,
            height=36,
            font=fonte(12, "bold"),
            selected_color=PRIMARY,
            selected_hover_color=PRIMARY_HOVER,
            command=lambda _: self._atualizar_painel_gemini(),
        )
        self.seg_modo.pack(fill="x", pady=(4, 12))

        self.card_gemini = criar_card(scroll, fg_color=BG_CARD_ALT)
        self.card_gemini.pack(fill="x", pady=(0, 12))
        g_in = ctk.CTkFrame(self.card_gemini, fg_color="transparent")
        g_in.pack(fill="x", padx=16, pady=12)

        row_top = ctk.CTkFrame(g_in, fg_color="transparent")
        row_top.pack(fill="x")
        ctk.CTkLabel(
            row_top,
            text="Chave de API do Gemini (Google AI Studio):",
            font=fonte(12, "bold"),
            text_color=TEXT_SECONDARY,
        ).pack(side="left")
        ctk.CTkButton(
            row_top,
            text="🌐 Criar / Ver Chave no Google AI Studio",
            height=28,
            fg_color=SECONDARY,
            hover_color=SECONDARY_HOVER,
            font=fonte(11, "bold"),
            command=lambda: webbrowser.open("https://aistudio.google.com/apikey"),
        ).pack(side="right")

        key_row = ctk.CTkFrame(g_in, fg_color="transparent")
        key_row.pack(fill="x", pady=(6, 4))
        ctk.CTkEntry(
            key_row,
            textvariable=self.var_gemini_key,
            show="•",
            height=34,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.btn_testar_key = ctk.CTkButton(
            key_row,
            text="🧪 Testar Chave",
            width=125,
            height=34,
            fg_color=NEUTRAL_BTN,
            hover_color=NEUTRAL_BTN_HOVER,
            font=fonte(12, "bold"),
            command=self._testar_key_async,
        )
        self.btn_testar_key.pack(side="right")

        self.lbl_key_status = ctk.CTkLabel(g_in, text="", font=fonte(12), text_color=TEXT_MUTED, anchor="w", wraplength=660)
        self.lbl_key_status.pack(fill="x")

        perfil = criar_card(scroll, fg_color=BG_CARD_ALT)
        perfil.pack(fill="x")
        p_in = ctk.CTkFrame(perfil, fg_color="transparent")
        p_in.pack(fill="x", padx=16, pady=12)

        ctk.CTkLabel(p_in, text="Nome do seu Setor / Campus:", font=fonte(12, "bold"), text_color=TEXT_SECONDARY, anchor="w").pack(fill="x")
        ctk.CTkEntry(p_in, textvariable=self.var_setor, height=34, fg_color=BG_INPUT, border_color=BORDER_SUBTLE).pack(fill="x", pady=(2, 8))

        ctk.CTkLabel(p_in, text="Seus e-mails institucionais (separados por vírgula):", font=fonte(12, "bold"), text_color=TEXT_SECONDARY, anchor="w").pack(fill="x")
        ctk.CTkEntry(p_in, textvariable=self.var_emails, height=34, fg_color=BG_INPUT, border_color=BORDER_SUBTLE).pack(fill="x", pady=(2, 10))

        checks = ctk.CTkFrame(p_in, fg_color="transparent")
        checks.pack(fill="x", pady=(0, 8))
        ctk.CTkCheckBox(checks, text="Chamados GLPI", variable=self.var_glpi, font=fonte(12)).pack(side="left", padx=(0, 16))
        ctk.CTkCheckBox(checks, text="Reuniões Google Meet", variable=self.var_meet, font=fonte(12)).pack(side="left", padx=(0, 16))
        ctk.CTkCheckBox(checks, text="Atendimentos Google Chat", variable=self.var_chat, font=fonte(12)).pack(side="left")

        ctk.CTkLabel(p_in, text="Instruções extras sobre sua rotina:", font=fonte(12, "bold"), text_color=TEXT_SECONDARY, anchor="w").pack(fill="x")
        self.txt_instrucoes = ctk.CTkTextbox(p_in, height=80, fg_color=BG_INPUT, border_color=BORDER_SUBTLE, border_width=1, font=fonte(12))
        self.txt_instrucoes.pack(fill="x", pady=(2, 0))
        if self.cfg.instrucoes_extras:
            self.txt_instrucoes.insert("1.0", self.cfg.instrucoes_extras)

        self._atualizar_painel_gemini()

    def _atualizar_painel_gemini(self) -> None:
        if self.var_modo_resumo.get() == MODO_GEMINI_LABEL:
            self.card_gemini.pack(fill="x", pady=(0, 12), after=self.seg_modo)
        else:
            self.card_gemini.pack_forget()

    def _testar_key_async(self) -> None:
        chave = self.var_gemini_key.get().strip()
        if not chave:
            self.lbl_key_status.configure(text="⚠️ Informe uma chave para testar.", text_color=WARNING)
            return
        self.btn_testar_key.configure(state="disabled", text="⏳ Testando...")

        def _worker() -> None:
            ok, msg = testar_chave_gemini(chave)
            self._ui(
                lambda: (
                    self.btn_testar_key.configure(state="normal", text="🧪 Testar Chave"),
                    self.lbl_key_status.configure(text=msg, text_color=PRIMARY_BRIGHT if ok else ERROR),
                )
            )

        threading.Thread(target=_worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Aba 3 — Agendamento & Sistema
    # ------------------------------------------------------------------
    def _montar_aba_sistema(self, parent: ctk.CTkFrame) -> None:
        inner = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=8, pady=8)

        sched_card = criar_card(inner, fg_color=BG_CARD_ALT)
        sched_card.pack(fill="x", pady=(0, 14))
        s_in = ctk.CTkFrame(sched_card, fg_color="transparent")
        s_in.pack(fill="x", padx=18, pady=16)

        ctk.CTkSwitch(
            s_in,
            text="⚡ Coletar e resumir tarefas automaticamente na 1ª abertura do dia",
            variable=self.var_coleta_auto,
            font=fonte(13, "bold"),
            progress_color=PRIMARY,
        ).pack(anchor="w", pady=(0, 8))

        ctk.CTkLabel(
            s_in,
            text=(
                "Ao abrir o Robô Polare pela primeira vez no dia, ele já consulta o ActivityWatch "
                "e atualiza sua lista de entregas automaticamente (100% compatível com o Windows Defender)."
            ),
            font=fonte(12),
            text_color=TEXT_SECONDARY,
            justify="left",
            wraplength=680,
            anchor="w",
        ).pack(fill="x")

        sys_card = criar_card(inner, fg_color=BG_CARD_ALT)
        sys_card.pack(fill="x")
        y_in = ctk.CTkFrame(sys_card, fg_color="transparent")
        y_in.pack(fill="x", padx=18, pady=16)

        ctk.CTkLabel(
            y_in,
            text="Diagnóstico e Assistente",
            font=fonte(13, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(
            y_in,
            text=f"Versão instalada: Robô Polare v{__version__}",
            font=fonte(12, "bold"),
            text_color=PRIMARY_BRIGHT,
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        ctk.CTkLabel(
            y_in,
            text=f"Pasta de dados: {get_app_data_dir()}",
            font=fonte(11),
            text_color=TEXT_MUTED,
            anchor="w",
        ).pack(fill="x", pady=(0, 12))

        btns = ctk.CTkFrame(y_in, fg_color="transparent")
        btns.pack(fill="x")

        ctk.CTkButton(
            btns,
            text="📂 Abrir Pasta de Dados e Logs",
            height=36,
            fg_color=NEUTRAL_BTN,
            hover_color=NEUTRAL_BTN_HOVER,
            font=fonte(12, "bold"),
            command=self._abrir_pasta_dados,
        ).pack(side="left", padx=(0, 10))

        if self.on_abrir_wizard is not None:
            ctk.CTkButton(
                btns,
                text="🧭 Reabrir Assistente Inicial",
                height=36,
                fg_color=SECONDARY,
                hover_color=SECONDARY_HOVER,
                font=fonte(12, "bold"),
                command=self._abrir_wizard,
            ).pack(side="left")

    def _abrir_pasta_dados(self) -> None:
        try:
            pasta = get_app_data_dir()
            pasta.mkdir(parents=True, exist_ok=True)
            os.startfile(str(pasta))
        except Exception as exc:
            messagebox.showerror("Erro", f"Não foi possível abrir a pasta de dados:\n{exc}", parent=self)

    def _abrir_wizard(self) -> None:
        self._ao_fechar()
        if self.on_abrir_wizard is not None:
            self.on_abrir_wizard()

    # ------------------------------------------------------------------
    # Salvar / fechar
    # ------------------------------------------------------------------
    def _salvar(self) -> None:
        cfg = self.cfg
        cfg.usuario = self.var_usuario.get().strip()
        cfg.senha = self.var_senha.get()
        cfg.navegador_preferido = NAVEGADOR_OPCOES.get(self.var_navegador.get(), "auto")
        cfg.matricula = self.var_matricula.get().strip()
        cfg.vinculo_unico = self._vinculo_unico
        if not self._vinculo_unico:
            cfg.vinculo_texto = self.var_vinculo_sel.get().strip()
            cfg.vinculo_href = self.var_vinculo_href.get().strip()
        else:
            cfg.vinculo_texto = ""
            cfg.vinculo_href = ""

        pl_texto = self.var_plano_texto.get().strip()
        pl_obj = next((p for p in self._planos if p.texto == pl_texto), None)
        if pl_obj is not None:
            cfg.plano_id = pl_obj.id_plano
            cfg.plano_texto = pl_obj.texto
            cfg.plano_href = pl_obj.href
        else:
            cfg.plano_id = self.var_plano_id.get().strip()
            cfg.plano_href = self.var_plano_href.get().strip()
            if pl_texto not in ("", "Clique em reconectar", "Nenhum Plano Individual encontrado"):
                cfg.plano_texto = pl_texto

        cfg.processo_texto = self.var_processo_texto.get().strip()
        cfg.processo_valor = self.var_processo_valor.get().strip()
        cfg.atividade_texto = self.var_atividade_texto.get().strip()
        cfg.atividade_valor = self.var_atividade_valor.get().strip()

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

        cfg.coleta_automatica_ao_abrir = bool(self.var_coleta_auto.get())
        cfg.agendamento_ativo = False

        salvar_config(cfg)
        if self.on_salvar is not None:
            self.on_salvar(cfg)
        self._ao_fechar()

    def _fechar_sessao_sync(self) -> None:
        sessao = self._sessao_polare
        self._sessao_polare = None
        if sessao is not None:
            try:
                sessao.fechar()
            except Exception:
                pass

    def _ao_fechar(self) -> None:
        self._fechado = True
        if self._sessao_polare is not None:
            threading.Thread(target=self._fechar_sessao_sync, daemon=True).start()
        self.destroy()

    def _ui(self, fn: Callable[[], None]) -> None:
        if not self._fechado:
            try:
                self.after(0, fn)
            except Exception:
                pass
