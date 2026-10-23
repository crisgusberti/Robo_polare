/**
 * Robô Polare - Exportação e Consolidação Semanal do ActivityWatch
 * Autor: Cristian Gusberti (IFRS)
 * 
 * Funcionalidades:
 * 1. Extrai os logs dos últimos 7 dias da API local do ActivityWatch (aw-watcher-window).
 * 2. Filtra janelas com duração >= 60s e agrupa por aplicativo e título.
 * 3. Processa e limpa os logs usando a API REST oficial do Gemini (gemini-2.5-flash) SEM DEPENDÊNCIAS NPM!
 * 4. Aplica rigorosamente as regras de negócio e formatação institucional do IFRS (linhas "- ...;").
 * 5. Salva o resultado diretamente no arquivo "Tarefas da Semana.txt" para o Robô Polare.
 * 6. Dispara notificação nativa no Windows 11 informando a conclusão da rotina.
 */

import fs from 'node:fs';
import { exec } from 'node:child_process';

// ================= CONFIGURAÇÕES =================
const AW_URL = 'http://localhost:5600/api/0';
const ARQUIVO_SAIDA = 'Tarefas da Semana.txt';
const ARQUIVO_LOG_BRUTO = 'resumo-semana.txt';
const ARQUIVO_CONFIG = 'config_acesso.json';

// Tenta obter a chave do Gemini do ambiente ou do arquivo local de credenciais
function obterChaveGemini() {
  if (process.env.GEMINI_API_KEY && process.env.GEMINI_API_KEY.trim() !== '') {
    return process.env.GEMINI_API_KEY.trim();
  }

  if (fs.existsSync(ARQUIVO_CONFIG)) {
    try {
      const dados = JSON.parse(fs.readFileSync(ARQUIVO_CONFIG, 'utf-8'));
      if (dados.gemini_api_key && dados.gemini_api_key.trim() !== '') {
        return dados.gemini_api_key.trim();
      }
    } catch {
      // Ignora erro de leitura
    }
  }

  return '';
}

/**
 * Consulta a API local do ActivityWatch para obter as janelas dos últimos 7 dias
 */
async function obterDadosActivityWatch() {
  const resBuckets = await fetch(`${AW_URL}/buckets/`);
  if (!resBuckets.ok) {
    throw new Error(`Não foi possível conectar ao ActivityWatch em ${AW_URL}. Verifique se o ActivityWatch está aberto e rodando no seu computador.`);
  }

  const buckets = await resBuckets.json();
  const windowBucketId = Object.keys(buckets).find(id => id.startsWith('aw-watcher-window_'));

  if (!windowBucketId) {
    throw new Error('Bucket de janelas ativas (aw-watcher-window_*) não encontrado no ActivityWatch.');
  }

  const fim = new Date();
  const inicio = new Date();
  inicio.setDate(fim.getDate() - 7);
  const timeperiod = `${inicio.toISOString()}/${fim.toISOString()}`;

  const query = [
    `events = query_bucket("${windowBucketId}");`,
    `merged = merge_events_by_keys(events, ["app", "title"]);`,
    `RETURN = sort_by_duration(merged);`
  ];

  const resQuery = await fetch(`${AW_URL}/query/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ timeperiods: [timeperiod], query })
  });

  if (!resQuery.ok) {
    throw new Error(`Erro na consulta do ActivityWatch: ${resQuery.statusText}`);
  }

  const [resultado] = await resQuery.json();

  if (!Array.isArray(resultado)) {
    throw new Error('Resposta inesperada da query do ActivityWatch.');
  }

  return resultado
    .filter(item => item.duration >= 60)
    .map(item => `[${Math.round(item.duration / 60)} min] ${item.data.app} - ${item.data.title}`)
    .join('\n');
}

/**
 * Chama a API REST oficial do Gemini (gemini-2.5-flash) usando fetch nativo
 * ZERO DEPENDÊNCIAS NPM! Não necessita de node_modules.
 */
async function gerarRelatorioComGemini(logBruto, apiKey) {
  if (!apiKey) {
    throw new Error(
      "Chave de API do Gemini não informada! Configure sua chave no app_polare.py (botão '🔑 Definir Usuário / Senha') ou no arquivo 'config_acesso.json' ou na variável GEMINI_API_KEY."
    );
  }

  const prompt = `
Você é o assistente técnico de registros acadêmicos e TI do IFRS (Reitoria / Coordenadoria de Registros Acadêmicos).
Sua missão é ler o registro bruto de janelas ativas e tempo gasto na semana exportado do ActivityWatch e consolidar em um relatório de atividades semanal no padrão formal exigido pela instituição.

REGRAS RIGOROSAS DE FORMATAÇÃO E ESTILO:
1. FORMATO TEXTO PURO: Não utilize formatação Markdown (não use negrito com asteriscos, não use títulos com #, não use marcações de cabeçalho).
2. PONTUAÇÃO OBRIGATÓRIA: Toda linha DEVE iniciar exatamente com "- " e finalizar obrigatoriamente com ponto e vírgula ";".
3. DESCARTE DE RUÍDOS: Ignore completamente qualquer janela de uso pessoal ou do sistema operacional (como WhatsApp pessoal, LockApp.exe, Configurações do Windows, instaladores/atualizadores, YouTube/músicas, exames médicos, notícias pessoais, etc.). Considere apenas atividades de trabalho institucional do IFRS.

REGRAS DE CONSOLIDAÇÃO E AGRUPAMENTO:
- E-MAILS INSTITUCIONAIS:
  A primeira linha do relatório DEVE ser fixa consolidando os e-mails do servidor e do setor:
  "- Atendimento e encaminhamento das demandas recebidas pelos e-mails institucionais (cristian.gusberti@ifrs.edu.br e proen.registros@ifrs.edu.br);"
  Além disso, se houver pautas relevantes identificadas nos títulos dos e-mails (como inscrição ENEM, dúvidas acadêmicas, orientações curriculares, etc.), crie linhas específicas detalhando essas demandas.

- CHAMADOS GLPI:
  Identifique os números de chamados do GLPI no título da janela (ex: "ID 25526" ou "GLPI 25526") e formate estritamente como:
  "- GLPI [Número] - [Descrição resumida do chamado];"

- SISTEMAS, BANCO DE DADOS E DOCUMENTOS (Agrupar tarefas correlatas):
  Agrupe e resuma em itens claros as atividades técnicas, por exemplo:
  * Documentos e normas: Minutas de Instrução Normativa (ex: Critérios de Matrícula), Planos de Transição e Migração Curricular (ex: Letras), análise de PPCs de cursos técnicos/superiores dos campi, ofícios e pareceres.
  * Certificação digital: SafeID, e-CNPJ A3, Safeweb, RAPSign para diplomação digital.
  * Banco de Dados e Sistemas: Execução de scripts no banco de produção (SIG_PRODUÇÃO via DBeaver), gestão no SIGAA, SIGAdmin, SIPAC e planilhas de prioridades de customização.
  * Projetos de automação: Robô Polare (automação IFRS).

- REUNIÕES (GOOGLE MEET):
  Liste cada reunião de trabalho identificada na semana no padrão:
  "- Meet - [Nome ou código da reunião];"

- GOOGLE CHAT (ÚLTIMA LINHA OBRIGATÓRIA):
  Analise todas as ocorrências de "Google Chat - [Nome] - Chat" da semana. Contabilize as pessoas/salas únicas (mesmo se abertas em navegadores diferentes, conte apenas uma vez).
  A ÚLTIMA linha do relatório DEVE ser estritamente o totalizador no formato:
  "- Chat - Atendimentos na semana: [Total] ([X] conversas individuais e [Y] salas/grupos de setores);"

REGISTROS BRUTOS DO ACTIVITYWATCH DA SEMANA:
${logBruto}
`;

  const urlGemini = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${apiKey}`;

  const res = await fetch(urlGemini, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      contents: [
        {
          parts: [{ text: prompt }]
        }
      ]
    })
  });

  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Erro na API do Gemini (${res.status}): ${errText}`);
  }

  const dados = await res.json();
  const candidate = dados.candidates && dados.candidates[0];
  let texto = candidate?.content?.parts?.[0]?.text || '';

  // Limpeza de segurança para garantir texto puro sem blocos de markdown ```
  texto = texto.trim();
  if (texto.startsWith('```')) {
    texto = texto.replace(/^```[a-zA-Z]*\n?/, '').replace(/```$/, '').trim();
  }

  return texto;
}

/**
 * Dispara uma notificação nativa no Windows 11 via PowerShell
 */
function enviarNotificacaoWindows(titulo, mensagem) {
  return new Promise((resolve) => {
    const scriptPowerShell = `
      try {
        [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;
        $template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);
        $toastXml = [xml]$template.GetXml();
        $toastXml.GetElementsByTagName('text')[0].AppendChild($toastXml.CreateTextNode('${titulo.replace(/'/g, "''")}')) > $null;
        $toastXml.GetElementsByTagName('text')[1].AppendChild($toastXml.CreateTextNode('${mensagem.replace(/'/g, "''")}')) > $null;
        $xml = New-Object Windows.Data.Xml.Dom.XmlDocument;
        $xml.LoadXml($toastXml.OuterXml);
        $toast = [Windows.UI.Notifications.ToastNotification]::new($xml);
        [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Robô Polare').Show($toast);
      } catch {
        Add-Type -AssemblyName System.Windows.Forms;
        $notify = New-Object System.Windows.Forms.NotifyIcon;
        $notify.Icon = [System.Drawing.SystemIcons]::Information;
        $notify.BalloonTipTitle = '${titulo.replace(/'/g, "''")}';
        $notify.BalloonTipText = '${mensagem.replace(/'/g, "''")}';
        $notify.Visible = $True;
        $notify.ShowBalloonTip(5000);
      }
    `.replace(/\r?\n\s*/g, ' ');

    exec(`powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "${scriptPowerShell}"`, (error) => {
      if (error) {
        console.warn('Aviso: Não foi possível emitir a notificação visual do Windows:', error.message);
      }
      resolve();
    });
  });
}

/**
 * Execução principal da rotina
 */
async function executarRotina() {
  console.log('='.repeat(60));
  console.log('🤖 ROBÔ POLARE - EXPORTAÇÃO AUTOMATIZADA DO ACTIVITYWATCH');
  console.log('='.repeat(60));

  try {
    const apiKey = obterChaveGemini();
    if (!apiKey) {
      console.warn("⚠️ Chave do Gemini não configurada!");
      console.log("   Dica: Abra o app_polare.py, clique em 'Definir Usuário / Senha' e informe sua chave Gemini, ou defina no arquivo config_acesso.json.");
    }

    // 1. Coleta os dados do ActivityWatch
    console.log('\n1. Consultando ActivityWatch (últimos 7 dias)...');
    const logBruto = await obterDadosActivityWatch();
    
    if (!logBruto || logBruto.trim() === '') {
      console.warn('⚠️ Nenhum registro com mais de 60 segundos foi encontrado nos últimos 7 dias.');
      return;
    }

    // Salva cópia do log bruto para fins de auditoria
    fs.writeFileSync(ARQUIVO_LOG_BRUTO, logBruto, 'utf-8');
    console.log(`   ✅ Logs coletados com sucesso (salvo backup em '${ARQUIVO_LOG_BRUTO}').`);

    // 2. Processa com Gemini via REST nativo
    console.log('\n2. Consolidando e formatando com a IA Gemini (gemini-2.5-flash)...');
    const relatorioFormatado = await gerarRelatorioComGemini(logBruto, apiKey);

    if (!relatorioFormatado || relatorioFormatado.trim() === '') {
      throw new Error('A IA retornou uma resposta vazia.');
    }

    // 3. Salva no arquivo 'Tarefas da Semana.txt'
    console.log(`\n3. Salvando tarefas consolidadas em '${ARQUIVO_SAIDA}'...`);
    fs.writeFileSync(ARQUIVO_SAIDA, relatorioFormatado + '\n', 'utf-8');
    console.log(`   ✅ Arquivo '${ARQUIVO_SAIDA}' atualizado com sucesso!`);

    const totalLinhas = relatorioFormatado.split('\n').filter(l => l.trim().startsWith('-')).length;
    console.log(`   📊 Total de entregas/subtarefas geradas: ${totalLinhas}`);

    // 4. Emite notificação no Windows
    console.log('\n4. Disparando notificação no Windows...');
    await enviarNotificacaoWindows(
      'Robô Polare - Tarefas da Semana Prontas!',
      `${totalLinhas} tarefas foram consolidadas do ActivityWatch e salvas no TXT. Abra para revisar!`
    );
    console.log('   ✅ Notificação do Windows emitida.');

    console.log('\n' + '='.repeat(60));
    console.log('🎉 Rotina finalizada com sucesso!');
    console.log(`👉 Próximo passo: Abra '${ARQUIVO_SAIDA}', revise e execute o Robô Polare.`);
    console.log('='.repeat(60));

  } catch (erro) {
    console.error('\n❌ Ocorreu um erro ao executar a rotina:', erro.message || erro);
    
    // Notifica também sobre eventual erro
    await enviarNotificacaoWindows(
      'Robô Polare - Erro na Exportação',
      `Ocorreu um erro: ${erro.message || 'Verifique o console'}`
    );
    process.exit(1);
  }
}

executarRotina();
