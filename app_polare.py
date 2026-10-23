"""
Robô Polare - Interface Gráfica Desktop (Tkinter Nativo)
Autor: Cristian Gusberti (IFRS)

Recursos:
- Botão para configurar Usuário e Senha (salvos localmente em config_acesso.json, ignorados pelo Git)
- Automação 100% Completa (Login SSO, Vínculo, Navegação e Preenchimento)
- Fechamento automático do popup do calendário para não ficar sobreposto
- Terminal de log em tempo real integrado
"""

import os
import sys
import json
import time
import threading
import subprocess
from datetime import datetime, timedelta

try:
    import tkinter as tk
    from tkinter import ttk, messagebox, scrolledtext, simpledialog
except ImportError:
    print("Tkinter não encontrado.")
    sys.exit(1)

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from webdriver_manager.chrome import ChromeDriverManager
except ImportError:
    print("Selenium ou webdriver-manager não instalados.")
    sys.exit(1)

ARQUIVO_CONFIG = "config_acesso.json"
ARQUIVO_TAREFAS = "Tarefas da Semana.txt"
URL_INICIAL_POLARE = "https://polare.ifrs.edu.br/polare/"

VINCULO_ID_PADRAO = "bc4d833e-fc44-4662-81e9-9f9c5e8e118c"
PROCESSO_VALOR = "5438"
ATIVIDADE_VALOR = "21127"
ATIVIDADE_TEXTO_BUSCA = "Assessoria"


def calcular_datas():
    hoje = datetime.now()
    dia_semana = hoje.weekday()  # Segunda=0 ... Sexta=4 ... Domingo=6
    segunda = hoje - timedelta(days=dia_semana)
    sexta = segunda + timedelta(days=4)
    texto = f"Tarefas da semana de {segunda.strftime('%d/%m')} a {sexta.strftime('%d/%m')}"
    return texto, hoje.strftime("%d/%m/%Y")


class ModalCredenciais(tk.Toplevel):
    """Janela popup para configurar Usuário, Senha e Chave do Gemini."""
    def __init__(self, parent, usuario_atual="", senha_atual="", gemini_key_atual=""):
        super().__init__(parent)
        self.title("Configurar Acesso e API")
        self.geometry("440x330")
        self.resizable(False, False)
        self.configure(bg="#0f172a")
        self.transient(parent)
        self.grab_set()

        self.sucesso = False
        self.novo_usuario = usuario_atual
        self.nova_senha = senha_atual
        self.nova_gemini_key = gemini_key_atual

        lbl_info = tk.Label(
            self, 
            text="🔑 Configuração de Acesso e IA", 
            font=("Segoe UI", 11, "bold"), 
            fg="#10b981", 
            bg="#0f172a"
        )
        lbl_info.pack(pady=(14, 2))

        lbl_aviso = tk.Label(
            self, 
            text="Estes dados ficam salvos apenas na sua máquina\nno arquivo 'config_acesso.json' (protegido no .gitignore).", 
            font=("Segoe UI", 8), 
            fg="#94a3b8", 
            bg="#0f172a"
        )
        lbl_aviso.pack(pady=(0, 10))

        form_frame = tk.Frame(self, bg="#0f172a", padx=20)
        form_frame.pack(fill="x")

        tk.Label(form_frame, text="Nome de Usuário (login Polare):", font=("Segoe UI", 9), fg="#e2e8f0", bg="#0f172a").pack(anchor="w")
        self.entry_user = tk.Entry(form_frame, font=("Segoe UI", 10), bg="#1e293b", fg="white", relief="flat")
        self.entry_user.insert(0, usuario_atual)
        self.entry_user.pack(fill="x", ipady=3, pady=(2, 6))

        tk.Label(form_frame, text="Senha do Polare:", font=("Segoe UI", 9), fg="#e2e8f0", bg="#0f172a").pack(anchor="w")
        self.entry_pass = tk.Entry(form_frame, show="•", font=("Segoe UI", 10), bg="#1e293b", fg="white", relief="flat")
        self.entry_pass.insert(0, senha_atual)
        self.entry_pass.pack(fill="x", ipady=3, pady=(2, 6))

        tk.Label(form_frame, text="Chave de API do Gemini (ActivityWatch):", font=("Segoe UI", 9), fg="#e2e8f0", bg="#0f172a").pack(anchor="w")
        self.entry_gemini = tk.Entry(form_frame, font=("Segoe UI", 9), bg="#1e293b", fg="#38bdf8", relief="flat")
        self.entry_gemini.insert(0, gemini_key_atual)
        self.entry_gemini.pack(fill="x", ipady=3, pady=(2, 12))

        btn_salvar = tk.Button(
            self, 
            text="Salvar Configurações Locais", 
            font=("Segoe UI", 9, "bold"), 
            bg="#059669", 
            fg="white", 
            relief="flat", 
            pady=6, 
            cursor="hand2",
            command=self.salvar
        )
        btn_salvar.pack(fill="x", padx=20)

    def salvar(self):
        u = self.entry_user.get().strip()
        p = self.entry_pass.get().strip()
        g = self.entry_gemini.get().strip()
        if not u or not p:
            messagebox.showwarning("Campos obrigatórios", "Por favor preencha pelo menos o usuário e a senha do Polare!")
            return

        self.novo_usuario = u
        self.nova_senha = p
        self.nova_gemini_key = g
        self.sucesso = True
        self.destroy()


class AppPolare(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Robô Polare - Automação IFRS (End-to-End)")
        self.geometry("740x820")
        self.minsize(660, 720)
        self.configure(bg="#0f172a")

        self.driver = None
        self.executando = False
        self.texto_semana, self.data_hoje = calcular_datas()
        self.usuario = ""
        self.senha = ""
        self.gemini_key = ""

        self.carregar_credenciais_iniciais()
        self.criar_widgets()
        self.carregar_tarefas_arquivo()

        self.protocol("WM_DELETE_WINDOW", self.ao_fechar)

    def carregar_credenciais_iniciais(self):
        if os.path.exists(ARQUIVO_CONFIG):
            try:
                with open(ARQUIVO_CONFIG, "r", encoding="utf-8") as f:
                    dados = json.load(f)
                    self.usuario = dados.get("usuario", "").strip()
                    self.senha = dados.get("senha", "").strip()
                    self.gemini_key = dados.get("gemini_api_key", "").strip()
            except Exception:
                pass

    def salvar_credenciais_disco(self, u, p, g=""):
        dados = {
            "usuario": u,
            "senha": p,
            "gemini_api_key": g,
            "matricula": "2011656",
            "aviso": "Armazenado localmente e protegido contra commits no .gitignore."
        }
        with open(ARQUIVO_CONFIG, "w", encoding="utf-8") as f:
            json.dump(dados, f, indent=2, ensure_ascii=False)
        self.usuario = u
        self.senha = p
        self.gemini_key = g
        self.lbl_status_acesso.config(
            text=f"Usuário: {self.usuario} | Gemini API: {'Configurada' if self.gemini_key else 'Padrão (.env)'}", 
            fg="#10b981"
        )
        self.adicionar_log(f"✅ Configurações salvas em '{ARQUIVO_CONFIG}'!")

    def abrir_modal_credenciais(self):
        modal = ModalCredenciais(self, self.usuario, self.senha, self.gemini_key)
        self.wait_window(modal)
        if modal.sucesso:
            self.salvar_credenciais_disco(modal.novo_usuario, modal.nova_senha, modal.nova_gemini_key)

    def abrir_modal_credenciais(self):
        modal = ModalCredenciais(self, self.usuario, self.senha)
        self.wait_window(modal)
        if modal.sucesso:
            self.salvar_credenciais_disco(modal.novo_usuario, modal.nova_senha)

    def criar_widgets(self):
        # Topo
        header_frame = tk.Frame(self, bg="#1e293b", padx=16, pady=12)
        header_frame.pack(fill="x")

        top_row = tk.Frame(header_frame, bg="#1e293b")
        top_row.pack(fill="x")

        lbl_titulo = tk.Label(
            top_row, 
            text="🤖 Robô Polare - Automação End-to-End", 
            font=("Segoe UI", 14, "bold"), 
            fg="#10b981", 
            bg="#1e293b"
        )
        lbl_titulo.pack(side="left")

        btn_credenciais = tk.Button(
            top_row, 
            text="🔑 Definir Usuário / Senha", 
            font=("Segoe UI", 8, "bold"), 
            bg="#334155", 
            fg="#38bdf8", 
            relief="flat", 
            padx=8, 
            pady=4, 
            cursor="hand2",
            command=self.abrir_modal_credenciais
        )
        btn_credenciais.pack(side="right")

        self.lbl_status_acesso = tk.Label(
            header_frame, 
            text=f"Usuário: {self.usuario if self.usuario else 'Não configurado (clique no botão acima)'}", 
            font=("Segoe UI", 9), 
            fg="#10b981" if self.usuario else "#f59e0b", 
            bg="#1e293b"
        )
        self.lbl_status_acesso.pack(anchor="w", pady=(4, 0))

        # Container Principal
        main_frame = tk.Frame(self, bg="#0f172a", padx=16, pady=10)
        main_frame.pack(fill="both", expand=True)

        # 1. Título e Assunto
        lbl_titulo_campo = tk.Label(
            main_frame, 
            text="Título e Assunto Detalhado (Segunda a Sexta):", 
            font=("Segoe UI", 9, "bold"), 
            fg="#e2e8f0", 
            bg="#0f172a"
        )
        lbl_titulo_campo.pack(anchor="w", pady=(0, 2))

        self.entry_titulo = tk.Entry(
            main_frame, 
            font=("Segoe UI", 10), 
            bg="#1e293b", 
            fg="#38bdf8", 
            insertbackground="white",
            relief="flat",
            highlightthickness=1,
            highlightbackground="#334155"
        )
        self.entry_titulo.insert(0, self.texto_semana)
        self.entry_titulo.pack(fill="x", ipady=3, pady=(0, 8))

        # 2. Data e Status
        row_frame = tk.Frame(main_frame, bg="#0f172a")
        row_frame.pack(fill="x", pady=(0, 8))

        col_data = tk.Frame(row_frame, bg="#0f172a")
        col_data.pack(side="left", fill="x", expand=True, padx=(0, 6))
        tk.Label(col_data, text="Data Final (Hoje):", font=("Segoe UI", 9, "bold"), fg="#e2e8f0", bg="#0f172a").pack(anchor="w", pady=(0, 2))
        self.entry_data = tk.Entry(col_data, font=("Segoe UI", 10), bg="#1e293b", fg="#f8fafc", relief="flat")
        self.entry_data.insert(0, self.data_hoje)
        self.entry_data.pack(fill="x", ipady=3)

        col_status = tk.Frame(row_frame, bg="#0f172a")
        col_status.pack(side="right", fill="x", expand=True, padx=(6, 0))
        tk.Label(col_status, text="Status da Entrega:", font=("Segoe UI", 9, "bold"), fg="#e2e8f0", bg="#0f172a").pack(anchor="w", pady=(0, 2))
        self.entry_status = tk.Entry(col_status, font=("Segoe UI", 10), bg="#1e293b", fg="#10b981", relief="flat")
        self.entry_status.insert(0, "Em execução (status2)")
        self.entry_status.configure(state="readonly")
        self.entry_status.pack(fill="x", ipady=3)

        # 3. Subtarefas
        sub_header = tk.Frame(main_frame, bg="#0f172a")
        sub_header.pack(fill="x", pady=(4, 2))

        self.lbl_tarefas_count = tk.Label(
            sub_header, 
            text="Subtarefas da Entrega (Tarefas da Semana.txt):", 
            font=("Segoe UI", 9, "bold"), 
            fg="#e2e8f0", 
            bg="#0f172a"
        )
        self.lbl_tarefas_count.pack(side="left")

        btn_recarregar = tk.Button(
            sub_header, 
            text="🔄 Recarregar", 
            font=("Segoe UI", 8), 
            bg="#334155", 
            fg="white", 
            relief="flat", 
            command=self.carregar_tarefas_arquivo,
            cursor="hand2"
        )
        btn_recarregar.pack(side="right")

        self.btn_aw = tk.Button(
            sub_header, 
            text="⚡ Gerar do ActivityWatch", 
            font=("Segoe UI", 8, "bold"), 
            bg="#0284c7", 
            fg="white", 
            activebackground="#0369a1",
            activeforeground="white",
            relief="flat", 
            command=self.executar_extracao_activitywatch,
            cursor="hand2"
        )
        self.btn_aw.pack(side="right", padx=(0, 6))

        self.txt_tarefas = scrolledtext.ScrolledText(
            main_frame, 
            font=("Consolas", 8), 
            bg="#020617", 
            fg="#a7f3d0", 
            relief="flat",
            height=5,
            highlightthickness=1,
            highlightbackground="#334155"
        )
        self.txt_tarefas.pack(fill="x", pady=(2, 8))

        # 4. Botão de Automação Completa
        self.btn_executar = tk.Button(
            main_frame, 
            text="🚀 INICIAR AUTOMAÇÃO COMPLETA (LOGIN + LANÇAMENTO)", 
            font=("Segoe UI", 11, "bold"), 
            bg="#059669", 
            fg="white", 
            activebackground="#10b981", 
            activeforeground="white",
            relief="flat", 
            pady=9,
            cursor="hand2",
            command=self.disparar_automacao_completa
        )
        self.btn_executar.pack(fill="x", pady=(4, 6))

        # 5. Console de Logs em Tempo Real
        lbl_console = tk.Label(
            main_frame, 
            text="Terminal de Status em Tempo Real:", 
            font=("Segoe UI", 9, "bold"), 
            fg="#94a3b8", 
            bg="#0f172a"
        )
        lbl_console.pack(anchor="w", pady=(2, 2))

        self.txt_console = scrolledtext.ScrolledText(
            main_frame, 
            font=("Consolas", 8), 
            bg="#020617", 
            fg="#38bdf8", 
            relief="flat",
            height=11,
            highlightthickness=1,
            highlightbackground="#1e293b"
        )
        self.txt_console.pack(fill="both", expand=True, pady=(2, 6))
        self.adicionar_log("Robô pronto. Clique no botão acima para iniciar a automação completa.")

        # Rodapé
        self.lbl_rodape = tk.Label(
            self, 
            text=f"Configurações salvas localmente em '{ARQUIVO_CONFIG}'.", 
            font=("Segoe UI", 8), 
            fg="#64748b", 
            bg="#0f172a",
            pady=4
        )
        self.lbl_rodape.pack()

    def adicionar_log(self, linha):
        self.txt_console.insert(tk.END, linha + "\n")
        self.txt_console.see(tk.END)

    def carregar_tarefas_arquivo(self):
        if not os.path.exists(ARQUIVO_TAREFAS):
            self.txt_tarefas.delete("1.0", tk.END)
            self.txt_tarefas.insert(tk.END, "# Crie o arquivo 'Tarefas da Semana.txt' na mesma pasta.")
            return

        with open(ARQUIVO_TAREFAS, "r", encoding="utf-8") as f:
            conteudo = f.read()

        self.txt_tarefas.delete("1.0", tk.END)
        self.txt_tarefas.insert(tk.END, conteudo)

        linhas_validas = [l for l in conteudo.split("\n") if l.strip()]
        self.lbl_tarefas_count.config(
            text=f"Subtarefas da Entrega ({len(linhas_validas)} itens encontrados):"
        )

    def executar_extracao_activitywatch(self):
        """Executa exportar-semana.mjs para consultar o ActivityWatch e gerar as tarefas."""
        if not os.path.exists("exportar-semana.mjs"):
            messagebox.showerror("Arquivo não encontrado", "O arquivo 'exportar-semana.mjs' não foi encontrado na pasta!")
            return

        self.btn_aw.config(state="disabled", text="⏳ Consultando...")
        self.adicionar_log("\n" + "=" * 55)
        self.adicionar_log("⚡ Consultando ActivityWatch e consolidando com Gemini...")
        self.lbl_rodape.config(text="Consultando ActivityWatch...", fg="#38bdf8")

        def _thread_aw():
            try:
                env = os.environ.copy()
                if self.gemini_key:
                    env["GEMINI_API_KEY"] = self.gemini_key

                diretorio_base = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.getcwd()
                if os.path.exists(os.path.join(diretorio_base, "exportar_semana.py")):
                    cmd = [sys.executable, "exportar_semana.py"]
                else:
                    cmd = ["node", "exportar-semana.mjs"]

                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    env=env,
                    cwd=diretorio_base,
                    shell=(os.name == 'nt')
                )

                for linha in iter(proc.stdout.readline, ''):
                    if linha:
                        l_limpa = linha.rstrip()
                        self.after(0, lambda l=l_limpa: self.adicionar_log(l))

                proc.stdout.close()
                retorno = proc.wait()

                def _fim():
                    self.btn_aw.config(state="normal", text="⚡ Gerar do ActivityWatch")
                    if retorno == 0:
                        self.carregar_tarefas_arquivo()
                        self.lbl_rodape.config(text="✅ Tarefas do ActivityWatch geradas com sucesso!", fg="#10b981")
                        messagebox.showinfo("Sucesso", "Tarefas da semana geradas e carregadas com sucesso a partir do ActivityWatch!\nRevise a lista e prossiga com o preenchimento.")
                    else:
                        self.lbl_rodape.config(text="❌ Erro ao exportar do ActivityWatch.", fg="#f43f5e")

                self.after(0, _fim)
            except Exception as e:
                self.after(0, lambda: self.btn_aw.config(state="normal", text="⚡ Gerar do ActivityWatch"))
                self.after(0, lambda err=str(e): self.adicionar_log(f"❌ Erro ao executar node: {err}"))
                self.after(0, lambda err=str(e): messagebox.showerror("Erro", f"Erro ao rodar Node.js:\n{err}"))

        threading.Thread(target=_thread_aw, daemon=True).start()

    def obter_tarefas_limpas(self):
        conteudo = self.txt_tarefas.get("1.0", tk.END).strip()
        with open(ARQUIVO_TAREFAS, "w", encoding="utf-8") as f:
            f.write(conteudo)

        tarefas = []
        for l in conteudo.split("\n"):
            t = l.strip()
            if not t:
                continue
            if t.startswith("- "):
                t = t[2:]
            elif t.startswith("-"):
                t = t[1:]
            t = t.strip()
            if t:
                tarefas.append(t)
        return tarefas

    def disparar_automacao_completa(self):
        if not self.usuario or not self.senha:
            self.abrir_modal_credenciais()
            if not self.usuario or not self.senha:
                return

        tarefas = self.obter_tarefas_limpas()
        if not tarefas:
            messagebox.showwarning("Sem tarefas", "Nenhuma subtarefa encontrada na caixa de texto!")
            return

        if self.executando:
            return

        self.executando = True
        self.btn_executar.config(state="disabled", text="⏳ EXECUTANDO AUTOMAÇÃO...")
        self.lbl_rodape.config(text="Robô em execução...", fg="#38bdf8")

        self.txt_console.delete("1.0", tk.END)
        self.adicionar_log("=" * 60)
        self.adicionar_log("🤖 INICIANDO AUTOMAÇÃO COMPLETA DO POLARE")
        self.adicionar_log("=" * 60)

        threading.Thread(target=self._executar_tudo, args=(tarefas,), daemon=True).start()

    def _executar_tudo(self, tarefas):
        texto_semana = self.entry_titulo.get().strip() or self.texto_semana
        data_hoje = self.entry_data.get().strip() or self.data_hoje

        try:
            self.after(0, lambda: self.adicionar_log("Iniciando Google Chrome..."))
            options = Options()
            options.add_argument("--start-maximized")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option("useAutomationExtension", False)

            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=options)
            wait = WebDriverWait(self.driver, 15)

            # 1. Acesso inicial e Logar Com
            self.after(0, lambda: self.adicionar_log(f"Acessando {URL_INICIAL_POLARE}..."))
            self.driver.get(URL_INICIAL_POLARE)

            self.after(0, lambda: self.adicionar_log("Clicando em 'Logar Com'..."))
            try:
                btn_logar_com = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.link-auth, a[href*='/oauth2/authorization']")))
                btn_logar_com.click()
            except Exception:
                self.driver.execute_script("document.querySelector('a.link-auth, a[href*=\"/oauth2/authorization\"]').click();")

            # 2. Login Integrado (SSO)
            self.after(0, lambda: self.adicionar_log("Preenchendo Usuário e Senha no SSO..."))
            input_user = wait.until(EC.presence_of_element_located((By.ID, "username")))
            input_pass = wait.until(EC.presence_of_element_located((By.ID, "password")))

            input_user.clear()
            input_user.send_keys(self.usuario)
            input_pass.clear()
            input_pass.send_keys(self.senha)

            btn_entrar = self.driver.find_element(By.CSS_SELECTOR, "button.btn-login, button[name='submit']")
            btn_entrar.click()
            self.after(0, lambda: self.adicionar_log("✅ Login enviado com sucesso!"))

            # 3. Seleção dinâmica do Vínculo: servidor | 2011656
            self.after(0, lambda: self.adicionar_log("Localizando vínculo de 'servidor' (matrícula 2011656)..."))
            time.sleep(2)

            for _ in range(20):
                if "vinculos" in self.driver.current_url or self.driver.execute_script("return !!document.querySelector('a[href*=\"/polare/vinculos/\"]');"):
                    break
                time.sleep(0.5)

            url_vinculo = self.driver.execute_script("""
                const matricula = "2011656";
                const links = Array.from(document.querySelectorAll('a[href*="/polare/vinculos/"]'));
                if (!links.length) return null;

                let linkEscolhido = links.find(a => {
                    const card = a.closest('[role="radio"]') || a.parentElement.parentElement;
                    const texto = (card ? card.textContent : a.textContent || '').toLowerCase();
                    return texto.includes('servidor') && texto.includes(matricula) && (texto.includes('registros') || texto.includes('academicos'));
                });

                if (!linkEscolhido) {
                    linkEscolhido = links.find(a => {
                        const t = (a.textContent || '').toLowerCase();
                        return t.includes('servidor') && t.includes(matricula);
                    });
                }

                if (!linkEscolhido) {
                    linkEscolhido = links.find(a => (a.textContent || '').toLowerCase().includes('servidor'));
                }

                if (linkEscolhido) {
                    linkEscolhido.click();
                    return linkEscolhido.href;
                }
                return null;
            """)

            if url_vinculo:
                self.after(0, lambda: self.adicionar_log("✅ Vínculo de servidor (matrícula 2011656) selecionado com sucesso!"))
            else:
                self.after(0, lambda: self.adicionar_log("ℹ️ Já direcionado para a página principal."))

            # 4. Navegação para Cadastro de Entrega
            self.after(0, lambda: self.adicionar_log("Navegando até o formulário de Cadastro de Entrega..."))
            time.sleep(2)

            btns_cadastrar = self.driver.find_elements(By.CSS_SELECTOR, "a[href*='/entregas/new']")
            if btns_cadastrar:
                self.driver.execute_script("arguments[0].click();", btns_cadastrar[0])
            else:
                self.driver.get("https://polare.ifrs.edu.br/polare/planos-individuais/1569/entregas/new?previousLink=meus-planos")

            # 5. Preenchimento dos Campos
            self.after(0, lambda: self.adicionar_log("\n--- PREENCHENDO CAMPOS NO POLARE ---"))
            wait.until(EC.presence_of_element_located((By.ID, "tituloEntrega")))
            time.sleep(1)

            # Processo: 5438
            self.driver.execute_script("""
                const sel = document.querySelector('#select-processos');
                if (sel) {
                    sel.value = arguments[0];
                    sel.dispatchEvent(new Event('input', { bubbles: true }));
                    sel.dispatchEvent(new Event('change', { bubbles: true }));
                    if (window.jQuery) {
                        window.jQuery(sel).val(arguments[0]).trigger('change');
                        if (window.jQuery.fn.selectpicker) {
                            try { window.jQuery(sel).selectpicker('val', arguments[0]); window.jQuery(sel).selectpicker('refresh'); } catch(e) {}
                        }
                    }
                }
            """, PROCESSO_VALOR)
            self.after(0, lambda: self.adicionar_log(f"✅ Processo selecionado: {PROCESSO_VALOR}"))

            # Atividade: 21127 (aguarda AJAX)
            self.after(0, lambda: self.adicionar_log("Aguardando carregamento da atividade (21127) via AJAX..."))
            time.sleep(1.2)
            for _ in range(25):
                tem_opcoes = self.driver.execute_script("""
                    const sel = document.querySelector('#select-atividade');
                    if (!sel) return false;
                    for (let i = 0; i < sel.options.length; i++) {
                        if (sel.options[i].value === arguments[0] || sel.options[i].text.includes(arguments[1])) {
                            return true;
                        }
                    }
                    return false;
                """, ATIVIDADE_VALOR, ATIVIDADE_TEXTO_BUSCA)
                if tem_opcoes:
                    break
                time.sleep(0.4)

            self.driver.execute_script("""
                const sel = document.querySelector('#select-atividade');
                if (sel) {
                    for (let i = 0; i < sel.options.length; i++) {
                        if (sel.options[i].value === arguments[0] || sel.options[i].text.includes(arguments[1])) {
                            sel.selectedIndex = i;
                            sel.value = sel.options[i].value;
                            sel.dispatchEvent(new Event('input', { bubbles: true }));
                            sel.dispatchEvent(new Event('change', { bubbles: true }));
                            if (window.jQuery) {
                                window.jQuery(sel).val(sel.value).trigger('change');
                                if (window.jQuery.fn.selectpicker) {
                                    try { window.jQuery(sel).selectpicker('val', sel.value); window.jQuery(sel).selectpicker('refresh'); } catch(e) {}
                                }
                            }
                            const hiddenAtiv = document.querySelector('#input-atividade-entrega');
                            if (hiddenAtiv) hiddenAtiv.value = sel.value;
                            break;
                        }
                    }
                }
            """, ATIVIDADE_VALOR, ATIVIDADE_TEXTO_BUSCA)
            self.after(0, lambda: self.adicionar_log(f"✅ Atividade selecionada: 21127 ({ATIVIDADE_TEXTO_BUSCA})"))

            # Título e Assunto
            self.driver.execute_script("""
                const t = document.querySelector('#tituloEntrega');
                if (t) { t.value = arguments[0]; t.dispatchEvent(new Event('input', { bubbles: true })); t.dispatchEvent(new Event('change', { bubbles: true })); }
                const d = document.querySelector('#descricaoEntrega');
                if (d) { d.value = arguments[0]; d.dispatchEvent(new Event('input', { bubbles: true })); d.dispatchEvent(new Event('change', { bubbles: true })); }
            """, texto_semana)
            self.after(0, lambda: self.adicionar_log(f"✅ Título e Assunto preenchidos: '{texto_semana}'"))

            # Data Final e Fechamento do Popup de Calendário
            self.driver.execute_script("""
                const df = document.querySelector('#dataFim');
                if (df) {
                    df.value = arguments[0];
                    df.dispatchEvent(new Event('input', { bubbles: true }));
                    df.dispatchEvent(new Event('change', { bubbles: true }));
                    df.blur();
                }
                document.querySelectorAll('.datepicker, .datepicker-dropdown').forEach(el => {
                    el.style.display = 'none';
                });
            """, data_hoje)
            self.after(0, lambda: self.adicionar_log(f"✅ Data final preenchida ({data_hoje}) e calendário fechado."))

            # Status: Em execução
            self.driver.execute_script("""
                const r = document.querySelector('#status2');
                if (r) { r.checked = true; r.dispatchEvent(new Event('change', { bubbles: true })); }
            """)
            self.after(0, lambda: self.adicionar_log("✅ Status definido: 'Em execução'"))

            # 6. Subtarefas
            self.after(0, lambda: self.adicionar_log(f"\n📝 Inserindo {len(tarefas)} subtarefas..."))
            sucessos = 0
            falhas = 0

            for i, tarefa in enumerate(tarefas, 1):
                resumo = tarefa[:45] + ("..." if len(tarefa) > 45 else "")
                try:
                    self.driver.execute_script("""
                        const input = document.querySelector('#input-new-subtarefa');
                        input.focus();
                        input.value = arguments[0];
                        input.dispatchEvent(new Event('input', { bubbles: true }));
                        input.dispatchEvent(new Event('change', { bubbles: true }));
                    """, tarefa)

                    time.sleep(0.2)

                    self.driver.execute_script("""
                        const btn = document.querySelector('#btn-add-subtarefa');
                        btn.removeAttribute('disabled');
                        btn.disabled = false;
                        btn.click();
                    """)

                    for _ in range(15):
                        limpo = self.driver.execute_script("const input = document.querySelector('#input-new-subtarefa'); return input ? (input.value === '') : false;")
                        if limpo:
                            break
                        time.sleep(0.1)

                    sucessos += 1
                    msg = f"  [{i}/{len(tarefas)}] {resumo} ✅ Feito"
                    self.after(0, lambda m=msg: self.adicionar_log(m))
                    time.sleep(0.3)
                except Exception as err:
                    falhas += 1
                    msg_err = f"  [{i}/{len(tarefas)}] {resumo} ❌ Erro: {err}"
                    self.after(0, lambda m=msg_err: self.adicionar_log(m))

            self.after(0, lambda: self.adicionar_log("\n" + "=" * 45))
            self.after(0, lambda s=sucessos, f=falhas: self.adicionar_log(f"🎉 FIM! Sucessos: {s} | Falhas: {f}"))
            self.after(0, lambda: self.adicionar_log("=" * 45))

            self.after(0, self._perguntar_salvar)

        except Exception as e:
            self.after(0, lambda err=str(e): self.adicionar_log(f"\n❌ Erro na automação: {err}"))
            self.after(0, lambda err=str(e): messagebox.showerror("Erro", f"Erro na automação:\n{err}"))
            self.after(0, self._finalizar_execucao)

    def _perguntar_salvar(self):
        resposta = messagebox.askyesno(
            "Finalizar Cadastro", 
            "Formulário e subtarefas preenchidos com sucesso!\n\n"
            "Deseja clicar no botão 'Adicionar entrega' para salvar agora?"
        )
        if resposta and self.driver:
            try:
                self.driver.execute_script("const btn = document.querySelector('button.adiciona-entrega'); if (btn) btn.click();")
                self.adicionar_log("🚀 Entrega salva com sucesso no Polare!")
                self.lbl_rodape.config(text="✅ Entrega salva com sucesso!", fg="#10b981")
            except Exception as e:
                self.adicionar_log(f"❌ Erro ao salvar: {e}")
        else:
            self.lbl_rodape.config(text="Formulário preenchido. Você pode conferir e salvar manualmente no Chrome.", fg="#10b981")

        self._finalizar_execucao()

    def _finalizar_execucao(self):
        self.executando = False
        self.btn_executar.config(state="normal", text="🚀 INICIAR AUTOMAÇÃO COMPLETA (LOGIN + LANÇAMENTO)")

    def ao_fechar(self):
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
        self.destroy()


if __name__ == "__main__":
    app = AppPolare()
    app.mainloop()
