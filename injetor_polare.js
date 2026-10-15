/**
 * ROBÔ POLARE - INJETOR DIRETO DE ENTREGAS (IFRS)
 * 
 * Como utilizar:
 * 1. Abra o Polare no Google Chrome na tela de Cadastro de Entrega.
 * 2. Pressione F12 > Console.
 * 3. Cole este código e pressione Enter.
 * 
 * O script preenche:
 * - Processo: 5438
 * - Atividade: 21127 (Assessoria, Apoio ou Atendimento Técnico)
 * - Título e Assunto detalhado: "Tarefas da semana de DD/MM a DD/MM" (Segunda a Sexta)
 * - Data Final: Hoje (DD/MM/AAAA)
 * - Status: Em execução (#status2)
 * - Todas as subtarefas com log detalhado de progresso [x/total] no console
 */

(async function preencherEntregaPolare() {
  console.log("%c🤖 Robô Polare: Iniciando preenchimento automático...", "color: #10b981; font-weight: bold; font-size: 14px;");

  const sleep = (ms) => new Promise(r => setTimeout(r, ms));

  // 1. Calcula segunda e sexta da semana atual
  const hoje = new Date();
  const diaSemana = hoje.getDay(); // 0 = Domingo, 1 = Segunda ... 6 = Sábado
  const diferencaSegunda = hoje.getDate() - diaSemana + (diaSemana === 0 ? -6 : 1);
  
  const segunda = new Date(new Date().setDate(diferencaSegunda));
  const sexta = new Date(new Date(segunda).setDate(segunda.getDate() + 4));

  const formatarDiaMes = (d) => String(d.getDate()).padStart(2, '0') + '/' + String(d.getMonth() + 1).padStart(2, '0');
  const formatarDataCompleta = (d) => String(d.getDate()).padStart(2, '0') + '/' + String(d.getMonth() + 1).padStart(2, '0') + '/' + d.getFullYear();

  const textoSemana = `Tarefas da semana de ${formatarDiaMes(segunda)} a ${formatarDiaMes(sexta)}`;
  const dataHojeStr = formatarDataCompleta(new Date());

  console.log("📌 Título/Assunto:", textoSemana);
  console.log("📅 Data Final (Hoje):", dataHojeStr);

  // 2. Preenche o Processo: 5438
  const selectProcesso = document.querySelector('#select-processos');
  if (selectProcesso) {
    if (selectProcesso.querySelector('option[value="5438"]')) {
      selectProcesso.value = "5438";
    } else if (selectProcesso.options.length > 1) {
      selectProcesso.selectedIndex = 1;
    }
    selectProcesso.dispatchEvent(new Event('change', { bubbles: true }));
    console.log("✅ Processo selecionado: 5438");
    await sleep(1500); // Aguarda requisição AJAX da atividade
  }

  // 3. Preenche a Atividade: 21127 (Assessoria, Apoio ou Atendimento Técnico)
  const selectAtividade = document.querySelector('#select-atividade');
  if (selectAtividade) {
    if (selectAtividade.querySelector('option[value="21127"]')) {
      selectAtividade.value = "21127";
    } else {
      for (let i = 0; i < selectAtividade.options.length; i++) {
        if (selectAtividade.options[i].text.includes("Assessoria") || selectAtividade.options[i].text.includes("Atendimento Técnico")) {
          selectAtividade.selectedIndex = i;
          break;
        }
      }
    }
    selectAtividade.dispatchEvent(new Event('change', { bubbles: true }));
    console.log("✅ Atividade selecionada: 21127 (Assessoria, Apoio ou Atendimento Técnico)");
    await sleep(400);
  }

  // 4. Preenche Título da Entrega
  const inputTitulo = document.querySelector('#tituloEntrega');
  if (inputTitulo) {
    inputTitulo.value = textoSemana;
    inputTitulo.dispatchEvent(new Event('input', { bubbles: true }));
    inputTitulo.dispatchEvent(new Event('change', { bubbles: true }));
    console.log("✅ Título preenchido");
  }

  // 5. Preenche Assunto Detalhado (Descrição)
  const inputDesc = document.querySelector('#descricaoEntrega');
  if (inputDesc) {
    inputDesc.value = textoSemana;
    inputDesc.dispatchEvent(new Event('input', { bubbles: true }));
    inputDesc.dispatchEvent(new Event('change', { bubbles: true }));
    console.log("✅ Assunto detalhado preenchido");
  }

  // 6. Preenche Data Final (#dataFim) com a data de hoje
  const inputDataFim = document.querySelector('#dataFim');
  if (inputDataFim) {
    inputDataFim.value = dataHojeStr;
    inputDataFim.dispatchEvent(new Event('input', { bubbles: true }));
    inputDataFim.dispatchEvent(new Event('change', { bubbles: true }));
    console.log("✅ Data final preenchida:", dataHojeStr);
  }

  // 7. Marca Status "Em execução" (#status2)
  const radioEmExecucao = document.querySelector('#status2');
  if (radioEmExecucao) {
    radioEmExecucao.checked = true;
    radioEmExecucao.dispatchEvent(new Event('change', { bubbles: true }));
    console.log("✅ Status marcado: Em execução");
  }

  // 8. Lista de subtarefas da semana
  const subtarefas = [
    "Atendimento e encaminhamento das demandas recebidas pelo email institucional;",
    "GLPI 24190 - Solicitação de customização para lançamento de frequência especial por período;",
    "GLPI 24145 - Ajuste para remover pendencia de estudante do integrado por definição do campus Farroupilha;",
    "GLPI 24207 - Professor questionando e buscando log de alteração de frequências por suspeitar de alteração indevida por parte de estudantes;",
    "Análise para alteração de mais de 20 componentes de estágio cadastrados errados pelo campus Bento. Eram mistos e foram cadastrados como disciplinas;",
    "GLPI 24249 - Turmas sumiram de portal docente pq servidor tinha mais de um SIAPE ativos;",
    "Organização da customização para atender a necessidade dos cursos semipresenciais e encaminhar para DTI;",
    "GLPI 24172 - Ajuste manual via banco de componentes do tipo disciplina para misto no campus Bento;",
    "Meet - 2ª Reunião GT Módulo AEE;",
    "Meet - Google, aquisição de licenças Gemini;",
    "Chat - Atendimenos na semana: 18;"
  ];

  const inputSub = document.querySelector('#input-new-subtarefa');
  const btnSub = document.querySelector('#btn-add-subtarefa');

  if (inputSub && btnSub) {
    console.log(`\n%c📝 Inserindo ${subtarefas.length} subtarefas...`, "font-weight: bold; color: #38bdf8;");
    let sucessos = 0;
    let falhas = 0;

    for (let i = 0; i < subtarefas.length; i++) {
      const tarefa = subtarefas[i];
      const resumo = tarefa.slice(0, 45) + (tarefa.length > 45 ? '...' : '');

      try {
        inputSub.value = tarefa;
        inputSub.dispatchEvent(new Event('input', { bubbles: true }));
        inputSub.dispatchEvent(new Event('change', { bubbles: true }));
        await sleep(300);

        btnSub.removeAttribute('disabled');
        btnSub.click();
        await sleep(400);

        console.log(`  [${i + 1}/${subtarefas.length}] Inserindo: ${resumo} %c✅ Feito`, "color: #10b981; font-weight: bold;");
        sucessos++;
      } catch (e) {
        console.error(`  [${i + 1}/${subtarefas.length}] Inserindo: ${resumo} ❌ Erro`, e);
        falhas++;
      }
    }

    console.log(`\n%c🎉 FIM! Sucessos: ${sucessos} | Falhas: ${falhas}`, "background: #10b981; color: white; padding: 4px 8px; border-radius: 4px; font-weight: bold;");
  }

  alert(`Robô Polare finalizado com sucesso!\nFormulário preenchido e ${subtarefas.length} subtarefas cadastradas.\nConfira e clique em 'Adicionar entrega'.`);
})();
