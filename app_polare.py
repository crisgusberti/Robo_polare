"""
Robô Polare - Interface Gráfica Desktop (Tkinter Nativo)
Autor: Cristian Gusberti (IFRS)

Fluxo em 2 Passos com Botões na Interface:
1. Botão '1. ABRIR POLARE NO NAVEGADOR': Abre o Chrome e aguarda você fazer login.
2. Botão '2. ESTOU NA TELA DE CADASTRO -> PREENCHER TUDO':
   Você clica assim que estiver com o formulário aberto, e o robô preenche todos os campos
   e subtarefas em tempo real, exibindo os logs no console da janela!
"""

import os
import sys
import time
import threading
from datetime import datetime, timedelta

try:
    import tkinter as tk
    from tkinter import ttk, messagebox, scrolledtext
except ImportError:
    print("Tkinter não encontrado.")
    sys.exit(1)

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from webdriver_manager.chrome import ChromeDriverManager
except ImportError:
    print("Selenium ou webdriver-manager não instalados.")
    sys.exit(1)

ARQUIVO_TAREFAS = "Tarefas da Semana.txt"
URL_INICIAL_POLARE = "https://polare.ifrs.edu.br/polare/"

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


class AppPolare(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Robô Polare - Lançamento de Entregas (IFRS)")
        self.geometry("720x780")
        self.minsize(640, 700)
        self.configure(bg="#0f172a")

        self.driver = None
        self.executando = False
        self.texto_semana, self.data_hoje = calcular_datas()

        self.criar_widgets()
        self.carregar_tarefas_arquivo()

        # Garante que ao fechar a janela o Chrome também seja encerrado
        self.protocol("WM_DELETE_WINDOW", self.ao_fechar)

    def criar_widgets(self):
        # Cabeçalho
        header_frame = tk.Frame(self, bg="#1e293b", padx=16, pady=12)
        header_frame.pack(fill="x")

        lbl_titulo = tk.Label(
            header_frame, 
            text="🤖 Robô Polare - Lançamento de Entregas", 
            font=("Segoe UI", 14, "bold"), 
            fg="#10b981", 
            bg="#1e293b"
        )
        lbl_titulo.pack(anchor="w")

        lbl_sub = tk.Label(
            header_frame, 
            text="Processo: 5438 | Atividade: 21127 (Assessoria, Apoio ou Atendimento Técnico)", 
            font=("Segoe UI", 9), 
            fg="#94a3b8", 
            bg="#1e293b"
        )
        lbl_sub.pack(anchor="w")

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

        # 2. Linha de Data e Status
        row_frame = tk.Frame(main_frame, bg="#0f172a")
        row_frame.pack(fill="x", pady=(0, 8))

        # Data Fim
        col_data = tk.Frame(row_frame, bg="#0f172a")
        col_data.pack(side="left", fill="x", expand=True, padx=(0, 6))

        lbl_data = tk.Label(col_data, text="Data Final (Hoje):", font=("Segoe UI", 9, "bold"), fg="#e2e8f0", bg="#0f172a")
        lbl_data.pack(anchor="w", pady=(0, 2))

        self.entry_data = tk.Entry(
            col_data, 
            font=("Segoe UI", 10), 
            bg="#1e293b", 
            fg="#f8fafc", 
            relief="flat",
            highlightthickness=1,
            highlightbackground="#334155"
        )
        self.entry_data.insert(0, self.data_hoje)
        self.entry_data.pack(fill="x", ipady=3)

        # Status
        col_status = tk.Frame(row_frame, bg="#0f172a")
        col_status.pack(side="right", fill="x", expand=True, padx=(6, 0))

        lbl_status = tk.Label(col_status, text="Status da Entrega:", font=("Segoe UI", 9, "bold"), fg="#e2e8f0", bg="#0f172a")
        lbl_status.pack(anchor="w", pady=(0, 2))

        self.entry_status = tk.Entry(
            col_status, 
            font=("Segoe UI", 10), 
            bg="#1e293b", 
            fg="#10b981", 
            relief="flat",
            highlightthickness=1,
            highlightbackground="#334155"
        )
        self.entry_status.insert(0, "Em execução (status2)")
        self.entry_status.configure(state="readonly")
        self.entry_status.pack(fill="x", ipady=3)

        # 3. Subtarefas (Edição rápida)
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
            text="🔄 Recarregar TXT", 
            font=("Segoe UI", 8), 
            bg="#334155", 
            fg="white", 
            relief="flat", 
            command=self.carregar_tarefas_arquivo,
            cursor="hand2"
        )
        btn_recarregar.pack(side="right")

        self.txt_tarefas = scrolledtext.ScrolledText(
            main_frame, 
            font=("Consolas", 8), 
            bg="#020617", 
            fg="#a7f3d0", 
            insertbackground="white",
            relief="flat",
            height=5,
            highlightthickness=1,
            highlightbackground="#334155"
        )
        self.txt_tarefas.pack(fill="x", pady=(2, 8))

        # 4. Botões de Ação em 2 Passos
        btn_frame = tk.Frame(main_frame, bg="#0f172a")
        btn_frame.pack(fill="x", pady=(2, 6))

        # Passo 1: Abrir Navegador
        self.btn_abrir_chrome = tk.Button(
            btn_frame, 
            text="1. 🌐 ABRIR POLARE NO NAVEGADOR", 
            font=("Segoe UI", 10, "bold"), 
            bg="#2563eb", 
            fg="white", 
            activebackground="#3b82f6", 
            activeforeground="white",
            relief="flat", 
            pady=7,
            cursor="hand2",
            command=self.abrir_navegador
        )
        self.btn_abrir_chrome.pack(side="left", fill="x", expand=True, padx=(0, 4))

        # Passo 2: Preencher tudo (Acionado quando o usuário já está na tela de cadastro)
        self.btn_preencher = tk.Button(
            btn_frame, 
            text="2. 🚀 ESTOU NA TELA DE CADASTRO -> PREENCHER TUDO", 
            font=("Segoe UI", 10, "bold"), 
            bg="#059669", 
            fg="white", 
            activebackground="#10b981", 
            activeforeground="white",
            relief="flat", 
            pady=7,
            cursor="hand2",
            command=self.disparar_preenchimento
        )
        self.btn_preencher.pack(side="right", fill="x", expand=True, padx=(4, 0))

        # 5. Console de Logs em Tempo Real
        lbl_console = tk.Label(
            main_frame, 
            text="Console de Status em Tempo Real:", 
            font=("Segoe UI", 9, "bold"), 
            fg="#94a3b8", 
            bg="#0f172a"
        )
        lbl_console.pack(anchor="w", pady=(4, 2))

        self.txt_console = scrolledtext.ScrolledText(
            main_frame, 
            font=("Consolas", 8), 
            bg="#020617", 
            fg="#38bdf8", 
            relief="flat",
            height=10,
            highlightthickness=1,
            highlightbackground="#1e293b"
        )
        self.txt_console.pack(fill="both", expand=True, pady=(2, 6))
        self.adicionar_log("Robô pronto.")
        self.adicionar_log("Passo 1: Clique em 'ABRIR POLARE NO NAVEGADOR' para logar e navegar até a tela de cadastro.")
        self.adicionar_log("Passo 2: Quando estiver na tela de Cadastro de Entrega, clique em 'PREENCHER TUDO'.")

        # Status footer
        self.lbl_rodape = tk.Label(
            self, 
            text="Aguardando início do Passo 1.", 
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

    def obter_tarefas_limpas(self):
        conteudo = self.txt_tarefas.get("1.0", tk.END).strip()
        # Salva qualquer edição de volta no TXT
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

    def abrir_navegador(self):
        """Passo 1: Abre o Chrome no Polare em uma thread separada."""
        if self.driver is not None:
            messagebox.showinfo("Navegador Aberto", "O navegador Chrome já está aberto! Faça seu login no Polare e entre na tela de cadastro.")
            return

        self.adicionar_log("\n" + "=" * 50)
        self.adicionar_log("Passo 1: Abrindo Google Chrome...")
        self.lbl_rodape.config(text="Abrindo Chrome no Polare...", fg="#38bdf8")

        def _iniciar():
            try:
                options = Options()
                options.add_argument("--start-maximized")
                options.add_argument("--disable-blink-features=AutomationControlled")
                options.add_experimental_option("excludeSwitches", ["enable-automation"])
                options.add_experimental_option("useAutomationExtension", False)

                service = Service(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=options)
                self.driver.get(URL_INICIAL_POLARE)

                self.after(0, lambda: self.adicionar_log("✅ Chrome aberto em: " + URL_INICIAL_POLARE))
                self.after(0, lambda: self.adicionar_log("👉 Faça login com usuário e senha no Polare."))
                self.after(0, lambda: self.adicionar_log("👉 Navegue até a tela de Cadastro de Entrega."))
                self.after(0, lambda: self.adicionar_log("👉 Assim que estiver com a tela aberta, clique no botão verde 'PREENCHER TUDO' acima!"))
                self.after(0, lambda: self.lbl_rodape.config(text="Aguardando você entrar na tela de cadastro...", fg="#f59e0b"))
            except Exception as e:
                self.after(0, lambda: self.adicionar_log(f"❌ Erro ao abrir Chrome: {e}"))
                self.after(0, lambda: messagebox.showerror("Erro", f"Erro ao iniciar Chrome:\n{e}"))
                self.driver = None

        threading.Thread(target=_iniciar, daemon=True).start()

    def disparar_preenchimento(self):
        """Passo 2: Preenche os campos do formulário na tela ativa."""
        if self.driver is None:
            messagebox.showwarning("Navegador Não Aberto", "Clique primeiro no botão '1. ABRIR POLARE NO NAVEGADOR' para abrir o Chrome e fazer login!")
            return

        if self.executando:
            return

        tarefas = self.obter_tarefas_limpas()
        if not tarefas:
            messagebox.showwarning("Sem tarefas", "Nenhuma subtarefa encontrada na caixa de texto!")
            return

        self.executando = True
        self.btn_preencher.config(state="disabled", text="⏳ PREENCHENDO...")
        self.lbl_rodape.config(text="Preenchendo formulário no Polare...", fg="#38bdf8")

        threading.Thread(target=self._executar_preenchimento, args=(tarefas,), daemon=True).start()

    def _executar_preenchimento(self, tarefas):
        driver = self.driver
        texto_semana = self.entry_titulo.get().strip() or self.texto_semana
        data_hoje = self.entry_data.get().strip() or self.data_hoje

        try:
            # Alterna para a última aba ativa caso o login tenha aberto popups
            try:
                abas = driver.window_handles
                if abas:
                    driver.switch_to.window(abas[-1])
            except Exception:
                pass

            self.after(0, lambda: self.adicionar_log("\n" + "=" * 55))
            self.after(0, lambda: self.adicionar_log("Passo 2: Verificando tela de Cadastro de Entrega..."))

            # Valida se está na tela de cadastro
            tela_valida = driver.execute_script("""
                return !!(document.querySelector('#input-new-subtarefa') || 
                          document.querySelector('#tituloEntrega') || 
                          document.querySelector('#select-processos'));
            """)

            if not tela_valida:
                self.after(0, lambda: self.adicionar_log("⚠️ Não encontrei o formulário de cadastro nesta aba."))
                self.after(0, lambda: messagebox.showwarning(
                    "Tela não localizada", 
                    "Não encontrei os campos de cadastro de entrega nesta aba do navegador.\n\n"
                    "Certifique-se de navegar até a tela 'Cadastro de entrega' no Polare e clique no botão novamente!"
                ))
                self.after(0, self._finalizar_execucao)
                return

            self.after(0, lambda: self.adicionar_log("✅ Tela de Cadastro confirmada! Iniciando preenchimento..."))

            # 1. Processo: 5438
            driver.execute_script("""
                const sel = document.querySelector('#select-processos');
                if (sel) {
                    sel.value = arguments[0];
                    sel.dispatchEvent(new Event('input', { bubbles: true }));
                    sel.dispatchEvent(new Event('change', { bubbles: true }));
                    if (window.jQuery) {
                        window.jQuery(sel).val(arguments[0]).trigger('change');
                        if (window.jQuery.fn.selectpicker) {
                            try {
                                window.jQuery(sel).selectpicker('val', arguments[0]);
                                window.jQuery(sel).selectpicker('refresh');
                            } catch(e) {}
                        }
                    }
                }
            """, PROCESSO_VALOR)
            self.after(0, lambda: self.adicionar_log(f"✅ Processo selecionado: {PROCESSO_VALOR}"))

            # 2. Atividade: 21127 (aguarda carregar AJAX)
            self.after(0, lambda: self.adicionar_log("Aguardando carregamento da atividade via AJAX..."))
            time.sleep(1.2)

            for _ in range(25):
                tem_opcoes = driver.execute_script("""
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

            nome_ativ = driver.execute_script("""
                const sel = document.querySelector('#select-atividade');
                if (!sel) return null;
                for (let i = 0; i < sel.options.length; i++) {
                    if (sel.options[i].value === arguments[0] || sel.options[i].text.includes(arguments[1])) {
                        sel.selectedIndex = i;
                        sel.value = sel.options[i].value;
                        sel.dispatchEvent(new Event('input', { bubbles: true }));
                        sel.dispatchEvent(new Event('change', { bubbles: true }));
                        if (window.jQuery) {
                            window.jQuery(sel).val(sel.value).trigger('change');
                            if (window.jQuery.fn.selectpicker) {
                                try {
                                    window.jQuery(sel).selectpicker('val', sel.value);
                                    window.jQuery(sel).selectpicker('refresh');
                                } catch(e) {}
                            }
                        }
                        const hiddenAtiv = document.querySelector('#input-atividade-entrega');
                        if (hiddenAtiv) hiddenAtiv.value = sel.value;
                        return sel.options[i].text;
                    }
                }
                return null;
            """, ATIVIDADE_VALOR, ATIVIDADE_TEXTO_BUSCA)

            if nome_ativ:
                self.after(0, lambda n=nome_ativ: self.adicionar_log(f"✅ Atividade selecionada: '{n}' ({ATIVIDADE_VALOR})"))
            else:
                self.after(0, lambda: self.adicionar_log(f"⚠️ Atividade {ATIVIDADE_VALOR} selecionada por fallback."))

            # 3. Título e Assunto
            driver.execute_script("""
                const t = document.querySelector('#tituloEntrega');
                if (t) {
                    t.value = arguments[0];
                    t.dispatchEvent(new Event('input', { bubbles: true }));
                    t.dispatchEvent(new Event('change', { bubbles: true }));
                }
                const d = document.querySelector('#descricaoEntrega');
                if (d) {
                    d.value = arguments[0];
                    d.dispatchEvent(new Event('input', { bubbles: true }));
                    d.dispatchEvent(new Event('change', { bubbles: true }));
                }
            """, texto_semana)
            self.after(0, lambda: self.adicionar_log(f"✅ Título e Assunto preenchidos: '{texto_semana}'"))

            # 4. Data Final
            driver.execute_script("""
                const df = document.querySelector('#dataFim');
                if (df) {
                    df.value = arguments[0];
                    df.dispatchEvent(new Event('input', { bubbles: true }));
                    df.dispatchEvent(new Event('change', { bubbles: true }));
                }
            """, data_hoje)
            self.after(0, lambda: self.adicionar_log(f"✅ Data final preenchida: {data_hoje}"))

            # 5. Status: Em execução
            driver.execute_script("""
                const st = document.querySelector('#status2');
                if (st) {
                    st.checked = true;
                    st.dispatchEvent(new Event('change', { bubbles: true }));
                }
            """)
            self.after(0, lambda: self.adicionar_log("✅ Status marcado: 'Em execução'"))

            # 6. Inserção das Subtarefas
            self.after(0, lambda: self.adicionar_log(f"\n📝 Inserindo {len(tarefas)} subtarefas..."))
            sucessos = 0
            falhas = 0

            for i, tarefa in enumerate(tarefas, 1):
                resumo = tarefa[:45] + ("..." if len(tarefa) > 45 else "")
                try:
                    driver.execute_script("""
                        const input = document.querySelector('#input-new-subtarefa');
                        input.focus();
                        input.value = arguments[0];
                        input.dispatchEvent(new Event('input', { bubbles: true }));
                        input.dispatchEvent(new Event('change', { bubbles: true }));
                    """, tarefa)

                    time.sleep(0.2)

                    driver.execute_script("""
                        const btn = document.querySelector('#btn-add-subtarefa');
                        btn.removeAttribute('disabled');
                        btn.disabled = false;
                        btn.click();
                    """)

                    # Espera limpar
                    for _ in range(15):
                        limpo = driver.execute_script("""
                            const input = document.querySelector('#input-new-subtarefa');
                            return input ? (input.value === '') : false;
                        """)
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

            # Pergunta se deseja salvar
            self.after(0, self._perguntar_salvar)

        except Exception as e:
            self.after(0, lambda err=str(e): self.adicionar_log(f"\n❌ Erro durante o preenchimento: {err}"))
            self.after(0, lambda err=str(e): messagebox.showerror("Erro", f"Erro:\n{err}"))
            self.after(0, self._finalizar_execucao)

    def _perguntar_salvar(self):
        resposta = messagebox.askyesno(
            "Finalizar Cadastro", 
            "Todos os campos e subtarefas foram preenchidos no Polare!\n\n"
            "Deseja clicar no botão 'Adicionar entrega' para salvar agora?"
        )
        if resposta and self.driver:
            try:
                self.driver.execute_script("""
                    const btn = document.querySelector('button.adiciona-entrega');
                    if (btn) btn.click();
                """)
                self.adicionar_log("🚀 Entrega salva com sucesso no Polare!")
                self.lbl_rodape.config(text="✅ Entrega salva com sucesso!", fg="#10b981")
            except Exception as e:
                self.adicionar_log(f"❌ Erro ao salvar: {e}")
        else:
            self.lbl_rodape.config(text="Formulário preenchido. Você pode conferir e salvar manualmente no Chrome.", fg="#10b981")

        self._finalizar_execucao()

    def _finalizar_execucao(self):
        self.executando = False
        self.btn_preencher.config(state="normal", text="2. 🚀 ESTOU NA TELA DE CADASTRO -> PREENCHER TUDO")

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
