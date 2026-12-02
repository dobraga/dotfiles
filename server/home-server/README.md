# Servidor doméstico (home-server): runbook de rollout

Runbook da máquina doméstica 24x7 (Ryzen 5 5600G, 8 GB de RAM, SSD) que roda Chrome e Brave headless com CDP só em `127.0.0.1`, o smoke test do browser-use e o herdr-core acessado pelo Herdr do desktop.

Plano de origem: `docs/tasks/plan-home-server-herdr.md` (Task Table T1 a T8 e R1 a R6, Risks, Rollback). Este README segue a ordem R1 a R6 do plano.

Convenções deste runbook:

- Caminhos são relativos à raiz do repo (`server/home-server/...`). No servidor, clone ou copie o repo em um caminho de sua escolha e rode os comandos a partir da raiz dele.
- `DESKTOP` é a máquina de onde você opera (com o Herdr). `SERVIDOR` é a máquina nova.
- Os placeholders `<usuario>`, `<ip-da-lan>`, `<chave>` e `<caminho>` são preenchidos por você. Nenhum segredo entra no repo.
- Comandos marcados como `sudo` pedem senha no terminal; o `sudo -n` dos checks não pede.

## Antes de começar

### Alias `homeserver` no desktop

O alias `homeserver` é usado por `hc`, pelo túnel de login e pelos checks ao vivo. Adicione no `~/.ssh/config` do desktop (fora do repo, o mesmo usuário do desktop no servidor):

```sshconfig
Host homeserver
    HostName <ip-da-lan>
    User <usuario>
    IdentityFile ~/.ssh/<chave>
    IdentitiesOnly yes
```

Reserve o IP do servidor no roteador (DHCP fixo) para o `HostName` não mudar.

### Versões e pacotes

O plano foi evidenciado em Ubuntu 24.04 (noble); o alvo é o Ubuntu Server 26.04 LTS. Os nomes de pacote são reconfirmados no R1.

### Ordem obrigatória de SSH

Antes de rodar `base/install.sh` no servidor, a chave SSH precisa estar instalada e funcionando, porque o script desliga a autenticação por senha. Na ordem: `ssh-copy-id` (passo 0 do R1), depois o teste `ssh -o PasswordAuthentication=no`, depois o `base/install.sh`. Mantenha uma segunda sessão SSH aberta durante toda a aplicação do `sshd` e do `ufw`.

---

## Ordem do rollout

| Passo | O que é | Onde |
|---|---|---|
| R1 | Base: BIOS, memtest86+, Ubuntu Server, `base/install.sh` | servidor (monitor e teclado no início) |
| R2 | herdr-core conectado ao desktop | desktop e servidor |
| R3 | Navegadores como user units e login nas contas | servidor, com túnel a partir do desktop |
| R4 | Economia de energia e medição de watts | servidor |
| R5 | Backup com restic e teste de restauração | servidor (com o desktop ligado) |
| R6 | Soak test de 7 dias | servidor |

Cada passo tem checks. Só avance para o próximo quando os checks do passo atual passarem.

---

## R1 Rollout base

### Notas de BIOS

As opções abaixo são o que o plano pede. Os nomes exatos dos menus dependem da placa-mãe, que ainda não foi informada (Open question 8 do plano). Todas as linhas estão marcadas **[UNVERIFIED]** até a comparação com o manual da placa. Antes de mudar qualquer opção, anote o valor original para o rollback.

1. Atualize a BIOS/AGESA para a versão mais recente da fabricante antes de qualquer outra mudança. **[UNVERIFIED]**
2. Eco Mode: 45 W (cTDP/PPT conforme o menu da placa). **[UNVERIFIED]**
3. Global C-state Control: Enabled. **[UNVERIFIED]**
4. Power Supply Idle Control: Typical Current Idle. Este é o ponto que evita o freeze em idle citado no plano. **[UNVERIFIED]**
5. ASPM: nativo ou L1 habilitado. **[UNVERIFIED]**
6. Desabilite, se a placa tiver: Bluetooth, áudio onboard e porta serial. **Mantenha o Wi-Fi habilitado** (decisão do usuário; a placa é ASUS). **[UNVERIFIED]**
7. Restore on AC Power Loss: Power On, para o servidor voltar sozinho depois de queda de energia. **[UNVERIFIED]**

A placa é ASUS e o Wi-Fi fica ligado: o driver de Wi-Fi **não** entra na blacklist. Confirme o modelo exato (`sudo dmidecode -t baseboard`) e qual chip de rede a placa tem. Isso fecha o Open question 8. Se possível, use também Ethernet: o Wi-Fi oscila mais que cabo em um servidor 24x7 (ver "Wi-Fi" no R4).

### memtest86+ (4 passes)

Rode o teste de memória uma vez antes de instalar o Ubuntu. Use a entrada de memtest do menu de boot do instalador do Ubuntu Server ou um pendrive com memtest86+. Confirme no menu do seu meio de boot. **[UNVERIFIED]** quanto à entrada existir no ISO 26.04.

- Rode 4 passes completos.
- Resultado esperado: 0 erros. Anote o resultado (passes e erros) neste README, em uma linha datada, na seção "Registro de execução" do rollout (ou no seu registro pessoal).

Se houver erro, pare. Não instale o sistema sobre memória com erro.

### Instalação do Ubuntu Server

- Ubuntu Server LTS (26.04), instalação mínima.
- Marque **OpenSSH server** no instalador. Não instale snaps extras (os passos deste runbook não usam snap).
- Crie o usuário normal (é o `<usuario>` do alias `homeserver`).
- Não há Tailscale nem outro serviço exposto. Só SSH, e só da LAN.

### Passo 0 (desktop): chave SSH

No desktop, instale a chave no servidor e confirme o login por chave:

```sh
ssh-copy-id -i ~/.ssh/<chave>.pub <usuario>@<ip-da-lan>
ssh -o PasswordAuthentication=no <usuario>@<ip-da-lan> true
```

O segundo comando precisa sair com código 0. Só então siga para o `base/install.sh`.

### Conferir pacotes na release instalada

No servidor, antes do `base/install.sh`:

```sh
apt-cache policy systemd-zram-generator earlyoom powertop restic memtest86+
```

Todos precisam mostrar um `Candidate`. Se algum não aparecer, pare e troque o nome no plano antes de continuar.

### base/install.sh

No servidor, a partir da raiz do repo. `LAN_CIDR` é obrigatório e precisa ser a sub-rede da LAN (ex.: `192.168.1.0/24`); sem ele o script sai com código 2 e não altera nada.

```sh
LAN_CIDR=192.168.1.0/24 server/home-server/base/install.sh --dry-run
LAN_CIDR=192.168.1.0/24 server/home-server/base/install.sh
```

Use `--dry-run` primeiro: ele só imprime as ações. O script:

- instala openssh-server, ufw, unattended-upgrades, systemd-zram-generator, earlyoom, memtest86+, jq, curl e ca-certificates;
- copia os drop-ins para `/etc/ssh/sshd_config.d/10-home-server.conf`, `/etc/systemd/system.conf.d/10-watchdog.conf` (watchdog), `/etc/systemd/zram-generator.conf` (zram), `/etc/sysctl.d/90-home-server.conf`, `/etc/apt/apt.conf.d/20auto-upgrades` e `/etc/default/earlyoom`;
- configura o ufw com deny de entrada, allow de saída e SSH (OpenSSH) só da `LAN_CIDR`;
- valida o sshd com `sshd -t` antes de recarregar; se a configuração estiver inválida, remove o drop-in e sai com erro.

Com `--with-xfce` o script também instala o XFCE (ver a seção "XFCE sob demanda").

Checks do R1 (no servidor):

```sh
sudo sshd -T | grep '^passwordauthentication no'
sudo ufw status verbose
swapon --show
systemctl show -p RuntimeWatchdogUSec
systemctl get-default
sudo wdctl
```

Esperado:

- `passwordauthentication no` aparece uma vez.
- `ufw` com `Status: active` e `deny (incoming)`.
- `swapon` lista `/dev/zram0` com cerca de 4G.
- `RuntimeWatchdogUSec=30s`.
- `get-default` = `multi-user.target`.
- `wdctl` mostra `/dev/watchdog0` com identidade `SP5100 TCO timer`. **[UNVERIFIED]**: se não aparecer, o watchdog de hardware não está ativo. Anote no README, e a proteção passa a depender só de `kernel.panic` e `kernel.softlockup_panic` (ver o plano, Risks).

Mantenha a segunda sessão SSH aberta até confirmar que a primeira entra com chave.

### Fallback de C-state (só se houver freeze em idle)

Não aplique por padrão. Use somente se o servidor travar em idle, depois de já ter aplicado a BIOS:

```sh
printf '%s\n' 'GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT processor.max_cstate=5"' \
  | sudo tee /etc/default/grub.d/90-cstate.cfg
sudo update-grub
sudo reboot
```

Para desfazer: `sudo rm /etc/default/grub.d/90-cstate.cfg && sudo update-grub`, depois reboot. Registre no README que o fallback foi aplicado e por quê.

---

## R2 herdr-core

Passo 1 (desktop): copia o `hc` para o servidor. Isto não é feito pelos scripts do repo.

```sh
hc machine add --install homeserver
```

Passo 2: no servidor, verifique o `hc` no PATH e habilite o linger. O script nunca instala o `hc`.

```sh
server/home-server/herdr/server-setup.sh
```

Se ele disser que `hc` não está no PATH, confira `command -v hc herdr-core` e o PATH (ex.: `~/.local/bin`) e rode de novo. Anote no README o caminho onde o `hc` foi instalado (check de Risks do plano).

Passo 2 (desktop): valide a conexão. O script não repete o `hc machine add`.

```sh
server/home-server/herdr/desktop-connect.sh --dry-run
server/home-server/herdr/desktop-connect.sh
```

O script exige `keeps_running_after_logout:true`. Se as versões do `hc` forem diferentes, ele sugere `hc machine update homeserver`.

Checks do R2 (no desktop):

```sh
hc exec --on homeserver --timeout 120 -- sh -c 'hc server status'     # código 0; JSON com "keeps_running_after_logout":true
hc exec --on homeserver --timeout 120 -- sh -c 'uname -n'             # hostname do servidor
hc run --on homeserver --rm -- true                                    # código 0
```

Teste pós-R2: reinicie o servidor sem o desktop conectado e depois rode `hc exec --on homeserver hc server status`. Se o core estiver parado, não crie unit de boot neste plano: abra uma tarefa nova (o plano decide isso).

---

## R3 Navegadores e login nas contas

### Instalação

Antes, instale o `uv` pelo instalador oficial e confirme:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
uv --version
```

Depois, a partir da raiz do repo no servidor:

```sh
server/home-server/browsers/install.sh
```

O script:

- adiciona os repos apt oficiais do Google Chrome e do Brave, com chave em `/usr/share/keyrings/`;
- instala `google-chrome-stable` e `brave-browser`;
- copia `browsers.slice`, `chrome-cdp.service` e `brave-cdp.service` para `~/.config/systemd/user/`;
- roda `sudo loginctl enable-linger` e `systemctl --user enable --now chrome-cdp`.

O `brave-cdp.service` é instalado, mas **não** habilitado. O Brave roda sob demanda.

O [UNVERIFIED] do plano sobre o `signed-by` dos repos é checado aqui: o `apt-cache policy google-chrome-stable brave-browser` precisa mostrar um `Candidate` para os dois pacotes.

Limites de memória: `browsers.slice` tem `MemoryHigh=3500M` e `MemoryMax=4G`, um teto conjunto para os dois navegadores.

Checks do R3 (no servidor):

```sh
curl -s 127.0.0.1:9222/json/version    # JSON com "Browser"
systemctl --user show browsers.slice -p MemoryMax    # cerca de 4G
server/home-server/security/check-exposure.sh    # código 0
```

Com o Brave parado, `check-exposure.sh` avisa que a porta 9223 não está escutando; isso é só `WARN` e não reprova o script. Depois de iniciar o Brave, a porta 9223 precisa aparecer como `127.0.0.1`.

### Brave sob demanda

O Brave não fica ligado em repouso. Para usar:

```sh
systemctl --user start brave-cdp
curl -s 127.0.0.1:9223/json/version    # JSON com "Browser"
```

Ao terminar:

```sh
systemctl --user stop brave-cdp
```

O backup (R5) também para o Brave, se ele estiver ativo, e o religa depois.

### Smoke test do browser-use

O smoke test conecta o browser-use ao CDP já existente, abre `https://example.com` e confere o título. Precisa de internet. Rode a partir da raiz do repo no servidor:

Com o Brave **parado**, teste só o Chrome. Não use a porta padrão sem `--port`, porque o padrão inclui a 9223:

```sh
uv run --script server/home-server/browsers/smoke_browser_use.py --port 9222
```

Depois de `systemctl --user start brave-cdp`, teste as duas portas:

```sh
uv run --script server/home-server/browsers/smoke_browser_use.py --port 9222 --port 9223
```

O código de saída é 0 só se todas as portas passarem. Uma porta sem ninguém escutando sai com erro em uma linha, sem traceback. O smoke também confere que `/json/version` continua respondendo depois do `stop()` do browser-use: o navegador do serviço não pode morrer.

### Login nas contas (túnel SSH)

O login é manual (2FA e captcha). A partir do desktop, abra o túnel e deixe o terminal aberto:

```sh
ssh -L 19222:127.0.0.1:9222 -L 19223:127.0.0.1:9223 homeserver
```

As portas locais são 19222 e 19223 para não colidir com 9222 e 9223 do desktop. No navegador do desktop:

1. Abra `chrome://inspect` e, em Configure, adicione `localhost:19222` (Chrome, sempre ligado).
2. Se for usar o Brave, rode antes `systemctl --user start brave-cdp` no servidor e adicione `localhost:19223`. Ao terminar, pare com `systemctl --user stop brave-cdp`.
3. Em "Remote Target", clique em "inspect" na página de login, e entre na conta (2FA, captcha).

Se o `inspect` falhar com `Rejected an incoming WebSocket connection` no log do serviço (`journalctl --user -u chrome-cdp`), adicione `--remote-allow-origins=http://localhost:19222` (19223 para o Brave) no `ExecStart` da unit, nunca `*`. **[UNVERIFIED]** até o teste no servidor.

Se sites bloquearem o headless (ex.: contas Google com "navegador não seguro"), use o fallback da seção "Fallback Xvfb + noVNC".

Checks depois do login: reinicie o Chrome com `systemctl --user restart chrome-cdp` e confira no `chrome://inspect` que a sessão continua logada.

Permissões dos perfis (no servidor):

```sh
stat -c '%a %n' ~/chrome-profile ~/brave-profile    # 700 para os dois
```

---

## Fallback Xvfb + noVNC

Use só se um site bloquear o headless e o login não funcionar no R3. Não está instalado por padrão, e o plano não o instala. **[UNVERIFIED]**: procedimento não testado neste host.

O Chrome passa a rodar em um display virtual (Xvfb), sem `--headless=new`, e a tela é vista por VNC e noVNC, com tudo em loopback e acesso só por túnel SSH.

1. Pare o Chrome headless, porque dois Chrome não podem usar o mesmo `--user-data-dir`: `systemctl --user stop chrome-cdp`.
2. Instale os pacotes: `sudo apt-get install -y xvfb x11vnc novnc`.
3. Suba o display virtual só local: `Xvfb :99 -screen 0 1280x800x24 -nolisten tcp` (em um terminal de sessão, como `tmux`, ou em uma user unit própria).
4. Defina uma senha de VNC e suba o VNC só em loopback:
   - `x11vnc -storepasswd` (grava em `~/.vnc/passwd`);
   - `x11vnc -display :99 -localhost -rfbport 5900 -rfbauth ~/.vnc/passwd`.
5. Suba o noVNC (websockify) só em loopback: `websockify --web /usr/share/novnc/ 127.0.0.1:6080 127.0.0.1:5900`.
6. Rode o Chrome no display virtual, com o mesmo perfil e as mesmas portas CDP, sem o `--headless=new`:

   ```sh
   DISPLAY=:99 google-chrome-stable --remote-debugging-address=127.0.0.1 --remote-debugging-port=9222 --user-data-dir="$HOME/chrome-profile" --no-first-run --no-default-browser-check --disable-dev-shm-usage
   ```

7. No desktop, abra o túnel para o noVNC: `ssh -L 16080:127.0.0.1:6080 homeserver`, e acesse `http://localhost:16080/vnc.html` no navegador do desktop. O CDP continua pelo túnel de login do R3.
8. Ao terminar: feche o Chrome do display virtual, pare `x11vnc`, `websockify` e `Xvfb`, e volte ao normal com `systemctl --user start chrome-cdp`.

Por causa do `check-exposure.sh`, as portas 9222 e 9223 continuam só em `127.0.0.1`; o VNC (5900) e o noVNC (6080) também precisam ficar só em loopback. Confira com `ss -H -tlnp` depois de subir.

---

## R4 Energia e medição

### Instalação

```sh
server/home-server/power/install.sh --dry-run
sudo server/home-server/power/install.sh
sudo reboot
```

O script instala o powertop, copia `cpu-power.sh`, as units `cpu-power.service` e `powertop-autotune.service`, e a blacklist de rádio e áudio para `/etc/modprobe.d/home-server-blacklist.conf`. Cria `/etc/default/home-server-power` só se ele não existir. Ao alterar a blacklist, roda `update-initramfs -u`.

O Wi-Fi fica ligado, então **não** adicione o driver de Wi-Fi à blacklist. A blacklist atual só tira Bluetooth (`btusb`, `bluetooth`) e áudio onboard; o Wi-Fi, que costuma usar outro módulo (por exemplo `iwlwifi`), continua funcionando. Confirme com `lspci -k` qual driver o Wi-Fi usa e que ele não está na lista.

#### Wi-Fi

O `powertop --auto-tune` e o power save do próprio Wi-Fi podem aumentar a latência do SSH e derrubar a conexão em um servidor 24x7. **[UNVERIFIED]** até o R4:

- Configure o Wi-Fi no `netplan` (`/etc/netplan/*.yaml`, bloco `wifis:` com o SSID e `dhcp4: true`) e reserve um IP fixo para ele no roteador, para o alias `homeserver` não mudar.
- Se houver quedas ou lentidão, desligue o power save do Wi-Fi: `sudo iw dev <interface> set power_save off` (descubra a interface com `ip -br link`). Para persistir, use uma unit ou o `wifi.powersave` do NetworkManager, se ele estiver instalado.
- Se o servidor tiver Ethernet e Wi-Fi ao mesmo tempo, o `LAN_CIDR` do `base/install.sh` cobre as duas, porque a regra do ufw é por sub-rede e não por interface.

#### Dispositivos USB (UPS e teclado)

`powertop --auto-tune` liga o autosuspend USB, o que pode atrasar teclado ou desconectar o UPS. Liste os `vid:pid` dos dispositivos HID e do UPS com `lsusb` e coloque em `/etc/default/home-server-power`:

```sh
POWERTOP_KEEP_USB="051d:0002 0764:0501"
```

Depois, `sudo systemctl restart powertop-autotune`. Check: `cat /sys/bus/usb/devices/*/power/control` mostra `on` para os dispositivos listados. **[UNVERIFIED]** até o R4.

### Checks

```sh
systemctl is-active powertop-autotune cpu-power    # active, active
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor    # powersave
rfkill list    # Wi-Fi (wlan) sem bloqueio; Bluetooth ausente ou bloqueado
journalctl -k | grep -i 'r8169.*\(link down\|timeout\)'    # sem ocorrências; se houver, ver o plano (ASPM da NIC)
server/home-server/power/cpu-power.sh --dry-run    # mostra o driver (amd-pstate) sem escrever
```

Se `cpu-power.sh` recusar o driver, o servidor não está usando amd-pstate; não force a escrita.

### Medição de watts

A medição tem duas leituras: o pacote da CPU (via `turbostat`) e o medidor de tomada. O script faz a parte da CPU; o medidor de tomada é lido à mão.

1. Garanta o `turbostat`: ele vem do pacote `linux-tools` da versão do kernel. No servidor, `sudo apt-get install -y linux-tools-$(uname -r)`. Esse pacote não está no `base/install.sh`.
2. Deixe o Chrome ocioso, com o Brave parado (sob demanda), sem carga, por 10 minutos.
3. Rode a medição de 5 minutos (300 s) com o medidor de tomada ao lado:

   ```sh
   sudo server/home-server/power/measure-idle.sh
   ```

4. O script mostra a média do pacote em watts e pede a leitura do medidor de tomada na mesma janela. Anote as duas leituras.

Critério do plano: a leitura de tomada em idle precisa ser **≤ 25 W** (média de 5 min). A meta de 15 a 25 W é o alvo.

A tabela de medição (data, janela, pacote em W, tomada em W, o que estava ligado) vai na seção `## As built (deviations)` do plano `docs/tasks/plan-home-server-herdr.md`, não neste README. Este README só aponta para ela.

### Rollback de energia

Ver a seção `## Rollback` do plano. Antes de qualquer mudança de BIOS, anote os valores originais (ver R1).

---

## XFCE sob demanda

O servidor fica sem GUI por padrão (`multi-user.target`). Para instalar o XFCE sem mudar o boot:

```sh
LAN_CIDR=192.168.1.0/24 server/home-server/base/install.sh --with-xfce
```

O `--with-xfce` instala `xorg xfce4 xfce4-terminal` sem recommends e mantém `multi-user.target` como padrão. Como o `base/install.sh` exige `LAN_CIDR` sempre, passe a mesma sub-rede.

Para usar, faça login no console local (monitor e teclado) e rode:

```sh
startx /usr/bin/startxfce4
```

Atenção: `startx` vem do pacote `xinit`, que não entra com `--no-install-recommends`. Se o comando não existir, instale com `sudo apt-get install -y xinit`. **[UNVERIFIED]** até o teste no servidor.

---

## R5 Backup

O backup usa restic, e o destino é o desktop por sftp. **O backup só acontece com o desktop ligado.** Quando o desktop está desligado, a execução é pulada sem parar os navegadores; o timer tem `Persistent=true` e recupera a execução perdida quando o desktop voltar.

### Instalação

```sh
server/home-server/backup/install.sh
```

O script instala o restic, cria `~/.config/restic/` (modo 700) e um modelo `~/.config/restic/home-server.env` (modo 600) **sem segredo**, copia o `restic-backup.sh` para `~/.local/bin/`, e habilita o `restic-backup.timer` (03:30). Enquanto o env ainda é um modelo, o timer roda e sai sem fazer nada.

### Preenchimento (fora do repo)

1. Crie a senha do restic em `~/.config/restic/password` (modo 600) e guarde a mesma senha no gerenciador de senhas. Ela não entra no backup. Nunca escreva a senha no repo.
2. Edite `~/.config/restic/home-server.env` com o desktop ligado:

   ```sh
   RESTIC_REPOSITORY=sftp:<usuario>@<desktop>:<caminho>
   RESTIC_PASSWORD_FILE=<caminho-do-arquivo-de-senha>
   ```

   O `RESTIC_PASSWORD_FILE` do modelo já aponta para `~/.config/restic/password`.

3. Crie o repositório (uma vez), com o env carregado:

   ```sh
   set -a; . ~/.config/restic/home-server.env; set +a
   restic init
   ```

4. Rode um backup manual e o teste de restauração:

   ```sh
   systemctl --user start restic-backup.service
   server/home-server/backup/restore-test.sh
   ```

Check: `restic snapshots --json | jq length` mostra 1 ou mais, `restore-test.sh` sai 0, e `systemctl --user list-timers restic-backup.timer` mostra a próxima execução.

### O que é feito

- Antes de parar qualquer navegador, o script testa o destino com `restic cat config` (timeout de 20 s). Se o desktop não responde, registra uma linha de log e sai 0 sem parar nada.
- Para `chrome-cdp` e `brave-cdp` (só os que estavam ativos), faz backup de `~/chrome-profile`, `~/brave-profile`, `~/.config` e `~/.ssh/authorized_keys`, religa o Chrome, espera 60 s e religa o Brave se ele estava ativo. Um `trap` religa os serviços que parou mesmo se o backup falhar.
- Exclui caches (`.config/restic`, `Cache`, `Code Cache`, `GPUCache`, `Service Worker/CacheStorage`, `.cache`) pela lista em `restic-excludes.txt`.
- Aplica a retenção `--keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune`.

Os perfis são credenciais (cookies e sessões). O restic criptografa o repositório, e a senha fica em arquivo 600 fora do repo.

---

## Restauração

Restaure só com os navegadores parados, para não sobrescrever perfis em uso:

```sh
systemctl --user stop chrome-cdp brave-cdp
DEST="$(mktemp -d)"
set -a; . ~/.config/restic/home-server.env; set +a
restic restore latest --target "$DEST"
```

Os caminhos dentro do snapshot são absolutos, então os perfis ficam em `"$DEST$HOME/chrome-profile"` e `"$DEST$HOME/brave-profile"`. Confira os cookies (`Default/Network/Cookies` ou `Default/Cookies`) antes de copiar de volta. Depois de copiar para `$HOME`, religue com `systemctl --user start chrome-cdp`. Apague o `$DEST` ao final.

O `restore-test.sh` faz essa conferência em um diretório temporário e apaga o conteúdo no fim, sem tocar nos perfis reais.

---

## R6 Soak test de 7 dias

Depois do R5, deixe o servidor rodando por 7 dias sem intervenção. Só reboots intencionais são aceitos. Ao final:

```sh
uptime -p                                            # 7 dias ou mais
journalctl --list-boots                              # só reboots intencionais
journalctl -k -b | grep -i -E 'watchdog|soft lockup|hard lockup|mce'    # sem ocorrências novas
journalctl -u earlyoom -b | grep -c 'sending SIG'    # 0, ou só navegadores
systemctl --user is-active chrome-cdp                # active
```

Registre o RSS dos navegadores diariamente (ex.: `ps -C chrome -o rss=`). Só adicione um timer de restart se o crescimento passar do teto do `browsers.slice`.

---

## Verificação

Checks estáticos (no desktop, a partir da raiz do repo) e ao vivo (via `hc exec --on homeserver`) estão no plano, na seção `## Verification`. A checagem de exposição, no servidor, é:

```sh
server/home-server/security/check-exposure.sh
```

Sem túnel, do desktop, `curl -m 3 http://<ip-da-lan>:9222/json/version` deve falhar. Com o túnel de login aberto, `curl -s 127.0.0.1:19222/json/version` deve responder.

---

## Rollback

Ver a seção `## Rollback` de `docs/tasks/plan-home-server-herdr.md`. Ela cobre, por componente: sshd e ufw (com segunda sessão SSH aberta e console local como último recurso), base, energia, C-state, navegadores, herdr-core e backup. Os perfis dos navegadores não são apagados sem decisão explícita, porque contêm sessões.

---

## Registro de execução

Anote aqui, datado, cada resultado de R1 a R6 que não cabe nos checks: o resultado do memtest86+, o driver do watchdog (`wdctl`), o caminho do `hc`, o fallback de C-state (se aplicado), o resultado do login nas contas e as datas do soak test.
