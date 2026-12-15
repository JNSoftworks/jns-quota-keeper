# JN's Quota Keeper

**Token-saving tactics for Claude Code · Táticas de economia de tokens para o Claude Code**

A guide and hooks that make Claude Code spend less of your quota. Not a usage monitor: it changes how Claude works, and it runs fine next to any usage tracker. · Um guia e hooks que fazem o Claude Code gastar menos da sua cota. Não é um monitor de uso: ele muda o jeito de o Claude trabalhar e convive com qualquer medidor de consumo.

By / Por **Jaber Felippe Neto (JN Softworks)** · v1.3.1, December 2026 / dezembro de 2026

[English](#english) · [Português](#português)

**New in 1.3.1 / Novidade da 1.3.1:** fixes compaction: since Claude Code 2.1.308, at 50% the main conversation is summarized at ~200k (half of a 400k compaction window), while agents still go past 370k; the 25% option is gone; the handoff is saved before each automatic summary (warning at 170k) and re-read after it, and the session switches at a new stage or at the 3rd summary; the agent's second warning moves to 350k; a sentinel warns if the compaction point moves. · Corrige a compactação: desde a 2.1.308, com 50% a conversa principal é resumida em ~200 mil (metade de uma janela de compactação de 400 mil), e os agentes passam de 370 mil; sai a opção 25%; a passagem é gravada antes de cada resumo automático (aviso em 170 mil) e relida depois, e a troca de sessão é na etapa nova ou no 3º resumo; o segundo aviso do agente vai para 350 mil; uma sentinela avisa se o ponto de compactação mudar.

**New in 1.3 / Novidade da 1.3:** agents are now measured by the size of their own conversation, not by their number of calls (warnings at 250k and 350k tokens in the 1-million window compacting at 50%, adjustable with `QUOTA_KEEPER_AGENT_CONTEXT`; at 250 calls, only a reminder against loops); the agent brake allows 10 children; the experimental "Opus coordinates" runs up to 3 Sonnet agents at once on separate files. 1.2 added the **Complete** install mode and the update notice. Already installed? See "Updating" below. · Agentes agora se medem pelo tamanho da própria conversa, não pelo número de chamadas (avisos em 250 mil e 350 mil tokens na janela de 1 milhão com compactação em 50%, ajustáveis com `QUOTA_KEEPER_AGENT_CONTEXT`; em 250 chamadas, só um lembrete contra laço); o freio de agentes deixa 10 filhos; o "Opus coordena" experimental roda até 3 agentes Sonnet ao mesmo tempo em arquivos diferentes. A 1.2 trouxe o modo de instalação **Completo** e o aviso de atualização. Já instalou? Veja "Atualizar" abaixo.

## Updating / Atualizar

**EN:** Quota Keeper does **not** check for updates by itself, and no script uses the network. Check from time to time (Box 8 can remind you once a week). Plugin: `claude plugin marketplace update jns-quota-keeper`, then `claude plugin update jns-quota-keeper@jns-quota-keeper`; at the next session start Claude offers to apply the new rules (apply now, remind me in 7 days, skip this version). Manual route: download the new ZIP (or `git pull`) and say *"Read `<path>/START_HERE.md` and follow it"*. Either way, Claude only does the guide's "Update" sections for the versions you don't have yet, and nothing changes without your yes.

**PT:** O Quota Keeper **não** procura atualização sozinho, e nenhum script usa rede. Procure de vez em quando (a Caixa 8 pode lembrar uma vez por semana). Plugin: `claude plugin marketplace update jns-quota-keeper` e depois `claude plugin update jns-quota-keeper@jns-quota-keeper`; no começo da sessão seguinte o Claude oferece aplicar as regras novas (aplicar agora, lembrar em 7 dias, pular esta versão). Caminho manual: baixe o ZIP novo (ou `git pull`) e diga *"Leia `<caminho>/START_HERE.md` e siga"*. Nos dois casos, o Claude só faz as seções "Atualização" do guia das versões que você ainda não tem, e nada muda sem o seu sim.

## Install as a plugin / Instalar como plugin

**EN:**

```
claude plugin marketplace add JNSoftworks/jns-quota-keeper
claude plugin install jns-quota-keeper@jns-quota-keeper
```

Inside a session, the same two steps are `/plugin marketplace add JNSoftworks/jns-quota-keeper` and `/plugin install jns-quota-keeper@jns-quota-keeper`.

- **On by default:** spend watch (warns when a session gets expensive), agent brake (no endless agent chains), handoff reminder (names the handoff file at session start), update notice (after you update the plugin, asks before applying the new rules; the weekly reminder to check for updates is off until you turn it on in the setup), and the `usage-report` and `setup` skills.
- **Off until you enable them** (settings.json, `"env": { "QUOTA_KEEPER_COPY_LOCK": "1" }`, and the same way for the others): `QUOTA_KEEPER_COPY_LOCK` (copy lock: it denies writes from other sessions in a folder where agents are working), `QUOTA_KEEPER_SPARE_ALLOW` (spare hook: auto-approves session actions for the ids in `<config folder>/spares.txt`), `QUOTA_KEEPER_DAILY_REPORT` (daily report reminder: it asks you every day, so it is off by default). `QUOTA_KEEPER_UPDATE_NOTICE` = `"0"` turns the update notice off. `QUOTA_KEEPER_AGENT_CONTEXT` (two numbers, e.g. `"120000,170000"` for a 200k window) changes the agent size warnings; `QUOTA_KEEPER_MAIN_CONTEXT` (two numbers, default `"170000,400000"`: save the handoff, and the ceiling with no automatic summary) changes the main conversation warnings; the setup sets them for you (guide, Boxes 5 and 8).
- `QUOTA_KEEPER_POINT` (same `"env"`): how many weighted tokens make 1% of your weekly limit, to get warnings in % of the plan.
- Then run `/jns-quota-keeper:setup` for the CLAUDE.md rules and the boxes a plugin cannot install.
- During the first week, once a day at session start, Claude offers the rest of the setup after answering your first message: set up now, remind me in 3 days, or don't remind me again. It stops for good once the setup is done.
- Uninstall: `claude plugin uninstall jns-quota-keeper@jns-quota-keeper`. State stays in `<config folder>/quota_keeper/`; delete it by hand if you want.
- Already installed via the guide? The plugin skips any hook already registered in your settings.json, so you get no double warnings.
- Needs Python 3 (`python` on Windows; `python3` or `python` on Mac and Linux, picked automatically). Hooks run in Claude Code (terminal, desktop app, IDE) and Cowork, not in the claude.ai chat.

**PT:**

```
claude plugin marketplace add JNSoftworks/jns-quota-keeper
claude plugin install jns-quota-keeper@jns-quota-keeper
```

Dentro de uma sessão: `/plugin marketplace add JNSoftworks/jns-quota-keeper` e `/plugin install jns-quota-keeper@jns-quota-keeper`.

- **Ligados por padrão:** vigia de gasto, freio de agentes, lembrete de passagem, aviso de atualização (depois de você atualizar o plugin, pergunta antes de aplicar as regras novas; o lembrete semanal de procurar atualização fica desligado até você ligar na instalação) e as skills `usage-report` e `setup`.
- **Desligados até você ativar** (settings.json, `"env": { "QUOTA_KEEPER_COPY_LOCK": "1" }`, e igual para os outros): `QUOTA_KEEPER_COPY_LOCK` (trava de cópia: nega escrita de outras sessões numa pasta onde há agentes), `QUOTA_KEEPER_SPARE_ALLOW` (gancho das reservas: aprova sozinho ações de sessão para os ids de `<pasta de configuração>/spares.txt`), `QUOTA_KEEPER_DAILY_REPORT` (lembrete do relatório diário: pergunta todo dia, por isso vem desligado). `QUOTA_KEEPER_UPDATE_NOTICE` = `"0"` desliga o aviso de atualização. `QUOTA_KEEPER_AGENT_CONTEXT` (dois números, ex. `"120000,170000"` na janela de 200 mil) muda os avisos de tamanho dos agentes; `QUOTA_KEEPER_MAIN_CONTEXT` (dois números, padrão `"170000,400000"`: gravar a passagem, e o teto sem resumo automático) muda os avisos da conversa principal; a instalação ajusta para você (guia, Caixas 5 e 8).
- `QUOTA_KEEPER_POINT` (no mesmo `"env"`): quantos tokens ponderados valem 1% do limite semanal, para avisos em % do plano.
- Depois rode `/jns-quota-keeper:setup` para as regras do CLAUDE.md e as caixas que um plugin não instala.
- Na primeira semana, uma vez por dia no começo da sessão, o Claude oferece o resto da instalação depois de responder sua primeira mensagem: configurar agora, lembrar em 3 dias ou não lembrar mais. Para de vez quando a instalação termina.
- Desinstalar: `claude plugin uninstall jns-quota-keeper@jns-quota-keeper`. O estado fica em `<pasta de configuração>/quota_keeper/`; apague à mão se quiser.
- Já instalou pelo guia? O plugin ignora qualquer gancho já registrado no seu settings.json, então não há aviso duplicado.
- Precisa de Python 3 (`python` no Windows; `python3` ou `python` no Mac e Linux, escolhido sozinho). Os ganchos rodam no Claude Code (terminal, app desktop, IDE) e no Cowork, não no chat do claude.ai.

## English

**What it is.** A guided setup that Claude Code runs for you. Claude reads the guide, shows one question box per tactic and changes only what you accept, after making a backup. No installer, nothing to run by hand.

**Who it's for.** Anyone on a Claude subscription who hits the usage limits in Claude Code (desktop app or terminal), especially with long sessions, many agents or several sessions at once. You don't need to be technical.

**What it sets up** (each one is optional):
1. Where the rules go (all projects or just one) and a backup of your settings.
2. Settings: agents on a cheaper model, a 1-hour cache for agents that wait, earlier compaction, and an effort rule.
3. A lean CLAUDE.md and memory index, since they are reread at every step.
4. Reading less: big logs and long files go to a helper that returns only a summary.
5. Agents: cheaper models for simple work, and short agents that save a resume point.
6. A handoff file, so a fresh session can pick up the work with an empty conversation, plus an optional summaries file that makes it easy to find which session did what, and an optional session-start reminder to read the handoff.
7. An automatic successor session, so Claude opens the next session itself.
8. A spend watch hook, a script that measures how much 1% of your plan is worth, a usage-report skill ("where did my quota go?" by session and by model), an optional daily report (once a day Claude asks whether you want yesterday's usage; it only sees this PC), and an update notice with an optional weekly reminder to check for updates.
9. Checking the work while spending less, plus end-of-turn habits (pending questions, a final message with the answer first).

**Why it works.** At every step Claude rereads the whole conversation; in the author's records that rereading was 73% of the cost. Short conversations and heavy work done outside the main one (in an agent or a script) are what save the quota. The guide shows the author's numbers; yours will differ, and Box 8 measures your own.

**What's in the folder.** `START_HERE.md` (where Claude starts), `en/GUIDE.md` / `pt/GUIA.md` (the guide Claude follows), `en/DETAILS.md` / `pt/DETALHES.md` (the detail of each question, read only when you ask), the handoff and summaries templates, `skills/usage-report/` and `scripts/`: `spend_watch.py`, `agent_limit.py`, `copy_lock.py`, `handoff_reminder.py`, `session_relay.py`, `spare_allow.py`, `measure_point.py`, `usage_report.py`, `daily_report.py`, `update_notice.py` and `check_settings.py`.

**Get started.**
1. Download this repository (green **Code** button → **Download ZIP**, then unzip) or `git clone` it.
2. Open Claude Code and say: *"Read `<path to this folder>/START_HERE.md` and follow it."*
3. Answer the question boxes. Box 1 asks how to install: **Quick** (one screen with the recommended bundle, the risk of each part and how to undo it: one OK installs the basics and you tick the hooks you want to try in one box; it leaves out the automatic successor, spare sessions, Remote Control, automatic approval and screenless rounds, which you can add later), **Complete** (the basics and all the hooks, then Box 7 one question at a time: if you accept, Claude opens sessions by itself, approves actions on spare sessions and turns on Remote Control; more questions, takes longer), **Box by box**, or **Box by box, double-checking** (shows the exact lines before each write). Python 3 is needed only for the scripts (Boxes 5, 6, 7 and 8).

**Risks and limits.** Each box lists its real risks and how to undo it before you answer.
- What changes on your PC: lines in your CLAUDE.md and `settings.json`, and some small scripts copied into your Claude config folder. A backup is made first.
- No script in this package uses the network, and Quota Keeper does not check for updates by itself (see "Updating"). Some read your local session records (they contain your conversations) to count tokens; nothing is copied out. The relay script (`session_relay.py`) runs `claude` itself, which, like any use of Claude, sends the conversation to Anthropic.
- Sensitive things (permission changes, anything that approves actions by itself, opening sessions by itself, Remote Control, saving a token) all live in Box 7. Quick mode neither installs nor asks about them; Complete and box by box ask each one separately with its risks. Nothing here bypasses Claude Code's approvals except what you accept there.
- Each question has a short summary (what you gain, what you risk, what stops working if you skip it, how to undo) and a longer one in `en/DETAILS.md`; ask Claude for "detail" on any question.
- To undo: the final box lists how to undo each thing in one line; to undo everything, restore the Box 1 backup and delete the copied files.

## Português

**O que é.** Uma instalação guiada que o próprio Claude Code faz. O Claude lê o guia, mostra uma caixa de perguntas por tática e só muda o que você aceitar, depois de fazer uma cópia de segurança. Não tem instalador nem comando para rodar na mão.

**Para quem.** Quem usa o Claude por assinatura e esbarra no limite de uso do Claude Code (app desktop ou terminal), principalmente com sessões longas, muitos agentes ou várias sessões ao mesmo tempo. Não precisa ser técnico.

**O que ele configura** (cada item é opcional):
1. Onde as regras ficam (todos os projetos ou só um) e a cópia de segurança das configurações.
2. Configurações: agentes num modelo mais barato, cache de 1 hora para agente que espera, resumo automático da conversa mais cedo e uma regra de esforço.
3. CLAUDE.md e índice de memória enxutos, porque são relidos a cada passo.
4. Ler menos: log grande e arquivo longo vão para um ajudante que devolve só o resumo.
5. Agentes: modelo mais barato para o trabalho simples e agentes curtos que gravam onde pararam.
6. Arquivo de passagem, para uma sessão nova continuar o trabalho com a conversa vazia, um arquivo de resumos opcional para achar depois qual sessão fez o quê e um lembrete opcional, no começo da sessão, para ler a passagem.
7. Sessão sucessora automática: o próprio Claude abre a sessão seguinte.
8. Vigia de gasto, um script que mede quanto vale 1% do seu plano, uma skill de relatório de uso ("onde foi minha cota?" por sessão e por modelo), um relatório diário opcional (uma vez por dia o Claude pergunta se você quer o uso de ontem; só enxerga este PC) e um aviso de atualização, com lembrete semanal opcional de procurar atualização.
9. Conferir o trabalho gastando menos, mais hábitos de fim de turno (perguntas pendentes, mensagem final com a resposta na primeira linha).

**Por que funciona.** A cada passo o Claude relê a conversa inteira; nos registros do autor, essa releitura foi 73% do gasto. Conversa curta e trabalho pesado fora da conversa principal (num agente ou num script) é o que poupa a cota. O guia mostra os números do autor; os seus vão ser outros, e a Caixa 8 mede os seus.

**O que tem na pasta.** `START_HERE.md` (onde o Claude começa), `pt/GUIA.md` / `en/GUIDE.md` (o guia que o Claude segue), `pt/DETALHES.md` / `en/DETAILS.md` (o detalhe de cada pergunta, lido só quando você pede), os modelos de passagem e de resumos, `skills/usage-report/` e `scripts/`: `spend_watch.py`, `agent_limit.py`, `copy_lock.py`, `handoff_reminder.py`, `session_relay.py`, `spare_allow.py`, `measure_point.py`, `usage_report.py`, `daily_report.py`, `update_notice.py` e `check_settings.py`.

**Como começar.**
1. Baixe este repositório (botão verde **Code** → **Download ZIP**, depois descompacte) ou use `git clone`.
2. Abra o Claude Code e diga: *"Leia `<caminho desta pasta>/START_HERE.md` e siga."*
3. Responda às caixas. A Caixa 1 pergunta como instalar: **Rápido** (uma tela com o pacote recomendado, o risco de cada parte e como desfazer: um ok instala o básico e você marca numa caixa só os hooks que quer testar; deixa de fora a sucessora automática, os estepes, o Remote Control, a aprovação automática e as rodadas sem tela, que dá para pôr depois), **Completo** (o básico e todos os hooks, depois a Caixa 7 uma pergunta por vez: se você aceitar, o Claude abre sessões sozinho, aprova ações nos estepes e liga o Remote Control; mais perguntas, mais demorado), **Caixa por caixa** ou **Caixa por caixa, conferindo** (mostra as linhas exatas antes de cada gravação). O Python 3 só é preciso para os scripts (Caixas 5, 6, 7 e 8).

**Riscos e limites.** Cada caixa lista os riscos reais e como desfazer antes de você responder.
- O que muda no PC: linhas no seu CLAUDE.md e no `settings.json`, e alguns scripts pequenos copiados para a pasta de configuração do Claude. Uma cópia de segurança é feita antes.
- Nenhum script deste pacote usa rede, e o Quota Keeper não procura atualização sozinho (ver "Atualizar"). Alguns leem os registros locais das sessões (que contêm suas conversas) para contar tokens; nada é copiado para fora. O script de revezamento (`session_relay.py`) roda o próprio `claude`, que, como todo uso do Claude, manda a conversa à Anthropic.
- O que é sensível (mudança de permissão, qualquer coisa que aprove ações sozinha, abrir sessões sozinho, Remote Control, gravar um token) fica todo na Caixa 7. O modo Rápido não instala nem pergunta nada disso; no Completo e no caixa por caixa, cada um é perguntado à parte, com os riscos. Nada aqui contorna as aprovações do Claude Code, salvo o que você aceitar ali.
- Cada pergunta tem um resumo curto (o que você ganha, o que arrisca, o que deixa de funcionar se não ligar, como desfazer) e um detalhamento em `pt/DETALHES.md`; peça "detalhe" ao Claude em qualquer pergunta.
- Para desfazer: a caixa final traz como desfazer cada coisa em uma linha; para desfazer tudo, volte a cópia de segurança da Caixa 1 e apague os arquivos copiados.

## License / Licença

Guides and templates / Guias e modelos: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Scripts: MIT. Details / Detalhes: [`LICENSE.md`](LICENSE.md).

Suggested credit / Crédito sugerido: *JN's Quota Keeper, token-saving tactics by Jaber Felippe Neto (JN Softworks), CC BY 4.0.*

Not affiliated with or endorsed by Anthropic. Claude and Claude Code are trademarks of Anthropic. / Sem vínculo com a Anthropic nem aprovação dela. Claude e Claude Code são marcas da Anthropic.
