"""
Robô Polare - Interface Gráfica Desktop (Tkinter Nativo)
Autor: Cristian Gusberti (IFRS)

Atualizações:
- Sem criação de pasta de perfil de navegador
- Atividade: 'Assessoria, Apoio ou Atendimento Técnico' (value="21127")
- Terminal de log em tempo real integrado na própria janela
"""

import os
import sys
import threading
import subprocess
from datetime import datetime, timedelta

try:
    import tkinter as tk
    from tkinter import ttk, messagebox, scrolledtext
except ImportError:
    print("Tkinter não encontrado.")
    sys.exit(1)

ARQUIVO_TAREFAS = "Tarefas da Semana.txt"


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
        self.title("Robô Polare - Automação IFRS")
        self.geometry("680x740")
        self.minsize(620, 680)
        self.configure(bg="#0f172a")

        self.texto_semana, self.data_hoje = calcular_datas()
        self.criar_widgets()
        self.carregar_tarefas_arquivo()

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
            height=6,
            highlightthickness=1,
            highlightbackground="#334155"
        )
        self.txt_tarefas.pack(fill="x", pady=(2, 8))

        # 4. Console de Logs em Tempo Real
        lbl_console = tk.Label(
            main_frame, 
            text="Console de Status da Aplicação (Tempo Real):", 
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
            height=10,
            highlightthickness=1,
            highlightbackground="#1e293b"
        )
        self.txt_console.pack(fill="both", expand=True, pady=(2, 10))
        self.adicionar_log("Robô pronto. Clique em 'INICIAR AUTOMAÇÃO' para abrir o Chrome.")

        # 5. Botão de Execução
        self.btn_executar = tk.Button(
            main_frame, 
            text="🚀 INICIAR AUTOMAÇÃO NO POLARE", 
            font=("Segoe UI", 11, "bold"), 
            bg="#059669", 
            fg="white", 
            activebackground="#10b981", 
            activeforeground="white",
            relief="flat", 
            pady=8,
            cursor="hand2",
            command=self.disparar_automacao
        )
        self.btn_executar.pack(fill="x", pady=(2, 0))

        # Status footer
        self.lbl_rodape = tk.Label(
            self, 
            text="Login manual: você digitará usuário e senha diretamente no Chrome aberto.", 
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

    def disparar_automacao(self):
        # Salva o texto editado no TXT
        novo_conteudo = self.txt_tarefas.get("1.0", tk.END).strip()
        with open(ARQUIVO_TAREFAS, "w", encoding="utf-8") as f:
            f.write(novo_conteudo)

        self.txt_console.delete("1.0", tk.END)
        self.adicionar_log("=" * 55)
        self.adicionar_log("Iniciando automação Selenium...")
        self.adicionar_log("=" * 55)

        self.lbl_rodape.config(text="Robô em execução no Chrome...", fg="#38bdf8")
        self.btn_executar.config(state="disabled", text="⏳ EXECUTANDO...")

        # Dispara em thread separada com captura de stdout em tempo real
        threading.Thread(target=self._rodar_script, daemon=True).start()

    def _rodar_script(self):
        try:
            # Executa com PYTHONUNBUFFERED=1 para logs imediatos
            env = os.environ.copy()
            env["PYTHONUNBUFFERED"] = "1"

            process = subprocess.Popen(
                [sys.executable, "-u", "polare_selenium.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=env
            )

            # Lê linha por linha e atualiza o console da GUI
            for linha in iter(process.stdout.readline, ''):
                if linha:
                    linha_limpa = linha.rstrip()
                    self.after(0, lambda l=linha_limpa: self.adicionar_log(l))

            process.stdout.close()
            retorno = process.wait()

            self.after(0, lambda: self._concluir_execucao(retorno == 0))
        except Exception as e:
            self.after(0, lambda: self._concluir_execucao(False, str(e)))

    def _concluir_execucao(self, sucesso, erro=""):
        self.btn_executar.config(state="normal", text="🚀 INICIAR AUTOMAÇÃO NO POLARE")
        if sucesso:
            self.lbl_rodape.config(text="✅ Automação finalizada com sucesso!", fg="#10b981")
            self.adicionar_log("\n🎉 Automação finalizada com sucesso!")
        else:
            self.lbl_rodape.config(text="❌ Ocorreu um erro ou foi cancelado.", fg="#f43f5e")
            if erro:
                self.adicionar_log(f"\n❌ Erro: {erro}")


if __name__ == "__main__":
    app = AppPolare()
    app.mainloop()
