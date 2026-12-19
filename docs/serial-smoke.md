# Smoke manual do daemon com a serial

Runbook para verificar, ponta a ponta, que o daemon real sobe com a placa
conectada via serial e com o monitor de frames configurado
(`frame_udp`, porta `9881`). Este procedimento é **manual**: exige hardware de
bancada e não faz parte da suíte automatizada (`pytest`).

## Pré-condições

Antes de subir o daemon, conferir todos os itens abaixo:

1. **Placa conectada via serial**

   - Placa ESP32 conectada por USB em
     `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0`, que resolve para
     `/dev/ttyUSB0`:

     ```sh
     ls -l /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0
     readlink -f /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0
     ```

     A saída deve apontar para `/dev/ttyUSB0`.
   - Acesso de leitura/escrita ao dispositivo: modo `0666` ou grupo adequado
     ao qual o usuário pertence. Conferir, por exemplo:

     ```sh
     ls -l "$(readlink -f /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0)"
     ```

2. **Configuração do usuário** em `~/.config/Montrics/config.yml`

   Conferir — **não editar** como parte deste runbook nem desta change; o
   `config.yml` do usuário não é alterado por ela — que contém, no mínimo:

   - monitor de frames:

     ```yaml
     frame: {type: frame_udp, port: 9881}
     ```

   - layout:

     ```yaml
     layout_file: device-layout/grid_6_320x240/layout.yml
     ```

   Se algum valor divergir, parar e ajustar manualmente fora deste runbook
   antes de prosseguir; não alterar o arquivo automaticamente.

3. **Porta UDP 9881 livre**

   Nenhum processo deve estar escutando em `9881/udp`:

   ```sh
   ss -lunp | grep 9881
   ```

   Nenhuma saída significa porta livre; se houver listener, encerrar o
   processo dono antes de continuar.

4. **Nenhum daemon em execução**

   ```sh
   pgrep -af daemon.py
   ```

   Nenhuma saída significa que não há daemon rodando. Não deixar um segundo
   daemon disputando a serial e a porta UDP.

## Ponto de cuidado: rotação da tela

Antes de subir o daemon, conferir o `screen_rotation` do
`~/.config/Montrics/config.yml` contra a rotação atual da placa.

O daemon pode **gravar a rotação na placa** quando os valores divergem:
ao conectar, `_send_rotation_config_if_needed` compara a rotação
configurada com a reportada pela placa e, se forem diferentes, envia a
configuração para a placa — persistindo uma rotação que talvez não seja a
intencional. Se a divergência for inesperada, parar aqui e corrigir o
`config.yml` manualmente antes de subir o daemon; não subir só para
"ver o que acontece".

## Comando

Com as pré-condições conferidas e o ponto de cuidado resolvido, subir o
daemon por tempo limitado (15 segundos). O `timeout` encerra o processo ao
final do prazo, para o smoke não deixar daemon rodando por engano:

```sh
cd daemon && timeout --signal=TERM 15s .venv/bin/python daemon.py
```

Inspecionar as linhas de log emitidas em stdout durante a execução.

## Critérios de passagem

O smoke **passa** se todas as linhas abaixo estiverem presentes no log:

- `Successfully connected to device on port`
- `Device info:`
- `Entering SerialDevice worker loop.`
- `Montrics Daemon running. Press Ctrl+C to exit.`

## Critérios de falha

O smoke **falha** se qualquer uma das condições abaixo ocorrer:

- qualquer linha `ERROR` no log;
- `Handshake failed` no log;
- `Could not connect` no log.

Em caso de falha, registrar o sintoma e a causa suspeita (por exemplo,
cabo/placa, baud, permissão da serial, porta ocupada ou rotação divergente)
e **não** subir o daemon novamente antes de resolver a causa.

## Passo opcional: confirmação de frames

Se o smoke acima passar e já houver um jogo configurado com o wrapper de
captura (`daemon-frame-capture/montrics-capture-gl`), é possível confirmar
opcionalmente que frames chegam durante o tempo em que o daemon estiver no
ar: iniciar o jogo com o wrapper enquanto o daemon roda e observar a
placa exibindo os frames. Este passo é opcional e não substitui os
critérios de passagem por log acima.

Ao final, encerrar o daemon/jogo e confirmar que a porta UDP `9881` ficou
livre e nenhum daemon permanece em execução.

## Registrar a evidência

Registrar o resultado do smoke em
[`daemon-frame-capture/ACCEPTANCE.md`](../daemon-frame-capture/ACCEPTANCE.md),
na seção `## Smoke do daemon com a serial — <data>`, incluindo:

- resultado declarado (passou/falhou);
- duração da execução;
- linhas de log relevantes observadas (conexão, `Device info:`, worker
  loop e daemon running);
- ausência dos critérios de falha — ou, em caso de falha, o sintoma e a
  causa suspeita.
