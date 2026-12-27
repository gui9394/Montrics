# Especificação e Regras de Layout do Montrics

O **Montrics** possui um motor de layout declarativo e dinâmico (*Dynamic Layout Engine*). Isso significa que as telas do display externo são definidas inteiramente em arquivos **YAML** (`layout.yml`), eliminando a necessidade de alterar código C++ ou recompilar o firmware no ESP32 para modificar elementos gráficos, alinhamentos, paleta de cores ou métricas exibidas.

---

## 1. Visão Geral e Pipeline de Execução

O ciclo de vida do layout funciona em 4 etapas principais:

```mermaid
flowchart LR
    A["layout.yml + Assets<br/>(device-layout/default_320x240)"] --> B["PC Host Daemon<br/>(Image Converter & YAML Parser)"]
    B --> C["MessagePack Payload<br/>(Serial 115200 bps)"]
    C --> D["Firmware ESP32<br/>(Dynamic UI LVGL 8)"]
```

1. **Definição Declarativa:** O layout é estruturado em YAML contendo as configurações de tela e a lista de `widgets`.
2. **Processamento de Assets no PC Host:** O daemon em Python (`daemon/device/image_converter.py`) intercepta o layout, lê os ícones referenciados em `src`, converte-os automaticamente em buffers binários nativos do LVGL 8 (formatos Alpha 8-bit, Alpha 1-bit, RGB565 ou RGBA) e embute os dados binários no próprio payload.
3. **Transmissão Binária via MessagePack:** O layout compilado é serializado em MessagePack e transmitido via porta serial usando um enquadramento binário com cabeçalho mágico (`0xAA 0x55 [uint16 length] [payload]`).
4. **Construção Dinâmica no Firmware:** O firmware ESP32 recebe o payload, instancia os objetos no LVGL 8 (`lv_label`, `lv_img`, `lv_chart`, `lv_bar`, `lv_obj`), vincula as expressões lógicas de visibilidade (`condition`) e os vínculos de telemetria (`value`), atualizando a tela em tempo real a cada pacote de dados recebido.

---

## 2. Estrutura de Pastas e Localização de Layouts

Um layout customizado **não precisa estar necessariamente dentro da pasta `device-layout/`**. Ele pode residir em **qualquer local do sistema de arquivos** (por exemplo, em sua pasta pessoal `~/meu-layout/layout.yml`, em `/etc/montrics/layout.yml` ou em qualquer diretório do projeto).

A pasta `device-layout/` na raiz do repositório é utilizada para organizar os layouts padrão/nativos fornecidos com o projeto:

```
device-layout/
└── default_320x240/       # Layout nativo padrão do projeto
    ├── layout.yml         # Arquivo de configuração e definição dos widgets
    └── assets/            # Ícones e recursos visuais locais (PNG, WEBP, etc.)
        ├── cpu.png
        ├── gpu.png
        ├── framerate.png
        └── ...
```

Para layouts customizados em qualquer outro diretório:

```
/qualquer/caminho/do/sistema/meu_layout/
├── layout.yml             # Arquivo apontado pelo serviço ou script
└── assets/                # Assets opcionais locais
    └── ...
```

> [!IMPORTANT]
> **Resolução Automática do Diretório Base (`layout_dir`):**
> O sistema precisa apenas do caminho (relativo ou absoluto) apontando diretamente para o arquivo `layout.yml`. A pasta onde o arquivo `layout.yml` estiver localizado torna-se automaticamente a raiz para a resolução de todos os assets relativos. Portanto, qualquer caminho informado em `src` (ex: `assets/cpu.png`) é resolvido **relativamente ao próprio arquivo `layout.yml`**, permitindo que pastas de layout sejam totalmente portáteis e compartilháveis.

---

## 3. Especificação do Arquivo `layout.yml`

Um arquivo de layout é estruturado com o cabeçalho de tipo, configurações de tela, fontes customizadas opcionais e a lista de widgets:

```yaml
type: layout_config

screen:
  bg_color: "#000000" # Cor de fundo da tela em hexadecimal

# (Opcional) Fontes TTF/OTF dinâmicas rasterizadas no PC
fonts:
  - id: digital_num
    src: "assets/digital-7.ttf"
    size: 20
    bpp: 4            # 1 bit (compacto) ou 4 bits (suavizado/anti-aliasing)
    charset: "numeric" # "default", "ascii", "numeric" ou conjunto customizado de caracteres

widgets:
  # Lista ordenada de widgets a serem desenhados na tela
```

> [!NOTE]
> **Resolução e Orientação da Tela:**
> As dimensões (`width` e `height`) e a orientação física da tela (`landscape`, `landscape_inverted`, `portrait`, `portrait_inverted`) são propriedades controladas pelo hardware e pelo daemon/serviço (ou gravadas na memória NVS Flash do ESP32). O arquivo de layout define exclusivamente a estilização visual global (ex: `bg_color`) e os elementos gráficos posicionados sobre a malha.

---

## 4. Regras de Design e Grid (Padrão 320x240)

O layout padrão (`default_320x240`) adota uma malha geométrica rigorosa para garantir legibilidade, simetria e alinhamento consistente dos números e unidades.

### 4.1. Margens e Área Útil

- **Resolução:** 320 x 240 pixels (Landscape / Horizontal).
- **Margem Externa Simétrica:** **12px** em todas as bordas.
  - Borda Esquerda: `X = 12px`
  - Borda Direita: `X = 308px` (320 - 12)
  - Borda Superior: `Y = 12px`
  - Borda Inferior: `Y = 228px` (240 - 12)

### 4.2. Divisão Espacial em Blocos Verticais

A tela é organizada verticalmente em 3 blocos lógicos:

| Bloco | Faixa Y | Conteúdo Principal |
| :--- | :--- | :--- |
| **Linha 1: CPU** | `Y = 11px .. 50px` | Ícone, Nome da CPU e métricas de Uso, Temp, Clock e RAM |
| **Linha 2: GPU** | `Y = 61px .. 100px` | Ícone, Nome da GPU e métricas de Uso, Temp, Clock e VRAM |
| **Linha 3: Performance & Gráfico** | `Y = 111px .. 228px` | Título Framerate, Gráfico unificado e Coluna de FPS/FG/1% Low/FT |

### 4.3. Regra de Alinhamento das Métricas (CPU e GPU)

Para evitar que números com diferentes quantidades de dígitos (ex: `9%` vs `100%`) causem desalinhamento visual ou sobreponham as unidades:

1. **Valores Numéricos (Alinhamento à Direita):**
   - Utilizam `align: top_right` e `text_align: right`.
   - Utilizam deslocamentos negativos de `x` a partir da borda direita da tela (`320px`).
   - **Coluna de Uso / Clock:** `x: -116` (o valor termina exatamente em `X = 204px`).
   - **Coluna de Temp / RAM:** `x: -42` (o valor termina exatamente em `X = 278px`).
2. **Unidades de Medida (Alinhamento à Esquerda):**
   - Utilizam `align: top_left`.
   - **Coluna de Uso / Clock (`%`, `MHz`):** Posicionada em `X = 208px`.
   - **Coluna de Temp / RAM (`°C`, `GB`):** Posicionada em `X = 282px`.
3. **Espaçamento Padrão de 3px:**
   - Entre o final do valor e o início da unidade existe um espaçamento consistente de **3px** (`208 - 205 = 3px` e `282 - 279 = 3px`), garantindo que o número nunca colida com a unidade.

### 4.4. Regra da Linha 3 (Gráfico e Métricas de Framerate)

- **Título Framerate:** Ícone em `X = 12`, `Y = 111`; Label em `X = 38`, `Y = 112` (Montserrat 18).
- **Gráfico de Linhas:**
  - Posicionamento: `X = 12px`, `Y = 134px`.
  - Dimensões: `w = 212px`, `h = 94px`.
  - Margem para a legenda: Deixa exatamente **12px** de espaçamento antes da coluna de indicadores (212 + 12 = 224px; início das bolinhas em 236px).
- **Coluna de Indicadores e Valores de Performance:**
  - **Bolinhas Indicadoras (Dots):** Alinhadas na coluna fixa `X = 236px`.
  - **Valores (FPS):** Alinhados à direita com `align: top_right`, `x: -42` (terminam em `X = 278px`).
  - **Unidades (`FPS`, `min`, `FG`, `ms`):** Alinhadas à esquerda em `X = 282px`.
  - **Passo Vertical (Y):** 22px entre cada métrica da legenda (`Y = 134px`, `156px`, `178px`, `200px`).

---

## 5. Catálogo de Widgets e Propriedades

Todos os widgets suportam os seguintes campos fundamentais:

| Propriedade | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | `string` | Identificador descritivo e único do widget. |
| `type` | `string` | Tipo do widget: `label`, `image`, `chart`, `dot` / `box` / `rect`, `bar`. |
| `x`, `y` | `int` | Coordenadas cartesianas no display (pixels). |
| `w`, `width` | `int` | Largura do widget em pixels (opcional para labels). |
| `h`, `height` | `int` | Altura do widget em pixels (opcional para labels). |
| `align` | `string` | Alinhamento de ancoragem: `top_left` (padrão), `top_mid`, `top_right`, `bottom_left`, `bottom_mid`, `bottom_right`, `left_mid`, `right_mid`, `center`. |
| `condition` | `string` | Expressão lógica para visibilidade condicional. Se falsa, oculta o elemento. |
| `value` | `string` | Chave de telemetria ou expressão lógica vinculada ao dado dinâmico. |

---

### 5.1. Widget `label`

Exibe textos estáticos ou valores de telemetria formatados.

```yaml
- id: cpu_temp_val
  type: label
  value: cpu_temp
  font: montserrat_16
  color: "#FFFFFF"
  align: top_right
  text_align: right
  x: -42
  y: 12
  format: "{val}"
```

**Propriedades específicas:**
- `text`: Texto estático inicial.
- `value`: Chave de telemetria ou expressão linear simples para conversão na exibição (ex: `cpu_temp`, `"cpu_clock / 1000"`, `"ram_use / 1024"`, `"cpu_temp * 1.8 + 32"`).
- `font`: Nome da fonte. Pode ser o `id` de uma fonte dinâmica customizada (declarada na seção `fonts:`) ou uma das fontes mínimas mantidas no firmware para a tela inicial:
  - Fontes Dinâmicas: qualquer `id` declarado na seção `fonts:` (ex: `roboto_bold_16`, `digital_num`).
  - Fontes da Tela Inicial / Fallback: `montserrat_10` e `montserrat_20`.
- `color`: Cor do texto em código hexadecimal (ex: `"#FFFFFF"`, `"#B0BEC5"`).
- `text_align`: Alinhamento interno do texto (`left`, `center`, `right`).
- `format`: Formatação do valor numérico:
  - Substituição por macro: `"{val}"`, `"{val} %"`.
  - Estilo printf: `"%d"`, `"%.1f"`, `"%s"`.
  - Se omitido, formata inteiros sem casas decimais e floats com 1 casa decimal.

---

### 5.2. Widget `image`

Renderiza imagens e ícones. Se a imagem for uma máscara alfa (como ícones monocromáticos em PNG), pode ser tingida dinamicamente com a cor definida em `color`.

```yaml
- id: cpu_icon
  type: image
  src: "assets/cpu.png"
  color: "#ED1C24"
  x: 12
  y: 11
```

**Propriedades específicas:**
- `src`: Caminho relativo ao `layout.yml` para a imagem (PNG, WEBP, BMP, etc.).
- `color`: Cor de tingimento (recolor) aplicada sobre o ícone.
- `format`: Formato de conversão LVGL (opcional, padrão `auto`):
  - `alpha_8bit`: Máscara alfa de 8 bits com suavização anti-serrilhado (ideal para ícones colorizados dinamicamente).
  - `alpha_1bit`: Máscara binária de 1 bit (baixo consumo de memória).
  - `true_color`: Imagem colorida RGB565 sem canal alfa.
  - `true_color_alpha`: Imagem colorida RGB565 com canal alfa de 8 bits.

---

### 5.3. Widgets `chart` e `chart_multi`

Renderizam gráficos de linhas para histórico temporal de métricas (FPS, Frametime, Temperatura, Clock, etc.).

- **`type: chart`** (escala única compartilhada pelo gráfico inteiro, ideal para séries na mesma grandeza como FPS):

```yaml
- id: fps_chart
  type: chart
  x: 12
  y: 134
  w: 212
  h: 94
  points: 30
  auto_scale: true
  y_min: 0
  series:
    - value: fps_out
      color: "#ED1C24"
    - value: fps_out_min
      color: "#FF868A"
    - value: fps_app
      color: "#FFFFFF"
      condition: "fg_active"
    - value: fps_app_min
      color: "#969797"
      condition: "fg_active"
```

- **`type: chart_multi`** (escala independente configurada diretamente por série, ideal para misturar grandezas diferentes no mesmo bloco):

```yaml
- id: cpu_chart
  type: chart_multi
  x: 10
  y: 10
  w: 134
  h: 90
  points: 30
  series:
    - value: cpu_use
      color: "#ED1C24"
      auto_scale: false
      y_min: 0
      y_max: 100
    - value: cpu_clock
      color: "#FF4D4D"
      auto_scale: false
      y_min: 0
      y_max: 6000
    - value: ram_use
      color: "#969797"
      auto_scale: true
      y_min: 0
```

**Propriedades específicas:**
- `points`: Número de pontos no histórico horizontal (padrão: `30`).
- `auto_scale`, `y_min`, `y_max` (aceitam valores decimais `float`):
  - No widget **`chart`**, são definidos no nível do gráfico e compartilhados por todas as séries.
  - No widget **`chart_multi`**, **não** são definidos globalmente no gráfico, mas individualmente dentro de cada item de `series`.
  - Se `auto_scale` for `true`, a faixa ajusta-se dinamicamente aos valores visíveis (sem piso artificial) e re-normaliza o histórico existente quando os limites mudam.
- `series`: Lista de curvas desenhadas no gráfico:
  - `value`: Chave de telemetria (ou expressão linear) vinculada à série.
  - `color`: Cor hexadecimal da linha.
  - `condition`: Expressão lógica opcional. Se a condição for falsa, a série é oculta via `lv_chart_hide_series`.
  - `auto_scale`, `y_min`, `y_max` *(somente em `chart_multi`)*: Configuração de escala independente da série.

> [!TIP]
> **Ordem das Séries no Gráfico:**
> As séries são desenhadas na ordem em que aparecem na lista. Séries adicionadas por último sobrepõem visualmente as anteriores no traçado.

---

### 5.4. Widget `dot` / `box` / `rect`

Elementos geométricos preenchidos, como indicadores de estado, bolinhas de legenda ou painéis de fundo.

```yaml
- id: dot_fps_out
  type: dot
  color: "#ED1C24"
  radius: circle
  w: 6
  h: 6
  x: 236
  y: 139
  condition: "fg_active"
```

**Propriedades específicas:**
- `color` ou `bg_color`: Cor hexadecimal do elemento.
- `radius`: Raio do canto. Use `"circle"` para círculos perfeitos ou um número inteiro em pixels.
- `value`: Quando associado a um booleano ou expressão, altera a opacidade: 100% (coberto) quando ativo e 20% quando inativo.

---

### 5.5. Widget `bar`

Barra de progresso horizontal útil para porcentagens (uso de CPU, uso de GPU, nível de RAM ou VRAM).

```yaml
- id: cpu_bar
  type: bar
  value: cpu_use
  min: 0
  max: 100
  color: "#ED1C24"
  bg_color: "#333333"
  x: 12
  y: 52
  w: 296
  h: 4
```

**Propriedades específicas:**
- `min`: Valor mínimo da escala (padrão: `0`).
- `max`: Valor máximo da escala (padrão: `100`).
- `color`: Cor da barra de preenchimento (indicador).
- `bg_color`: Cor da trilha de fundo da barra.
- `value`: Chave numérica associada.

---

## 6. Fontes Dinâmicas Customizadas (TTF/OTF)

O Montrics permite utilizar qualquer arquivo de fonte TrueType (`.ttf`) ou OpenType (`.otf`) sem necessidade de compilar previamente o firmware em C++.

### 6.1. Como Funciona

1. **Rasterização Automática no PC:** Ao carregar o layout, o daemon no PC Host (`daemon/device/font_converter.py`) lê os arquivos de fonte declarados na seção `fonts:`, computa as métricas tipográficas (`line_height`, `base_line`) e rasteriza os glifos gerando uma tabela de descritores binária compacta (`DynamicGlyphDsc`, 14 bytes por glifo) e um buffer de bitmaps contíguo.
2. **Transmissão Única no Handshake:** A fonte compilada é transmitida via MessagePack no pacote de layout inicial (uma única vez no handshake, ocupando geralmente entre **1.5 KB e 9 KB**).
3. **Instanciação Nativa em RAM:** O firmware do ESP32 aloca a estrutura `lv_font_t` na memória RAM e implementa busca binária ultra-rápida ($O(\log N)$) para localizar os glifos.
4. **Fallback Automático:** Caso um caractere não esteja presente no conjunto de caracteres da fonte customizada, o LVGL utiliza automaticamente a fonte `montserrat_10` como fallback seguro.

### 6.2. Declaração no `layout.yml`

```yaml
fonts:
  - id: digital_font            # Identificador usado nos labels
    src: "assets/digital-7.ttf" # Caminho relativo ao layout.yml
    size: 22                    # Altura desejada em pixels
    bpp: 4                      # Bits por pixel: 1 (compacto) ou 4 (anti-aliasing)
    charset: "numeric"          # Conjunto de caracteres a extrair
```

### 6.3. Propriedades de Fontes

| Propriedade | Tipo | Padrão | Descrição |
| :--- | :--- | :--- | :--- |
| `id` ou `name` | `string` | *(obrigatório)* | Nome identificador da fonte para referência nos widgets `label` (`font: <id>`). |
| `src` ou `file` | `string` | *(obrigatório)* | Caminho do arquivo `.ttf` ou `.otf` relativo à pasta do `layout.yml`. |
| `size` | `int` | `16` | Tamanho da fonte em pixels (altura da linha). |
| `bpp` | `int` | `4` | Qualidade de renderização: `1` (1-bit, sem anti-aliasing, menor consumo de memória) ou `4` (4-bits, bordas suaves com anti-aliasing). |
| `charset` | `string` | `"default"` | Subconjunto de caracteres a converter (ver tabela abaixo). |

### 6.4. Conjuntos de Caracteres (`charset`)

Para otimizar o tamanho do payload e a memória RAM no display, você pode restringir os caracteres gerados:

| Opção | Conteúdo | Tamanho Típico | Indicação de Uso |
| :--- | :--- | :--- | :--- |
| `"numeric"` | `0123456789.:, -+%°` | **~1.5 KB** | Ideal para relógios, contadores e valores de telemetria puros. |
| `"ascii"` | Caracteres ASCII 32 a 126 | **~5 KB a 7 KB** | Ideal para labels de texto em inglês sem acentuação. |
| `"default"` | ASCII completo + `°`, `•`, `↓`, `↑`, `±`, `µ` | **~6 KB a 9 KB** | Padrão completo do Montrics, cobrindo todos os símbolos de telemetria. |
| *String customizada* | Ex: `"0123456789FPSminFG"` | Mínimo possível | Apenas os caracteres informados na string. |

### 6.5. Exemplo de Uso em Widgets

```yaml
widgets:
  - id: fps_out_val
    type: label
    value: fps_out
    font: digital_font        # Referência direta ao id definido em fonts
    color: "#00E676"
    align: top_right
    text_align: right
    x: -42
    y: 134
```

---

## 7. Sistema de Expressões e Condições Dinâmicas

Tanto a visibilidade de widgets (`condition`) quanto o valor exibido (`value`) suportam expressões lógicas interpretadas pelo motor de UI:

### Operadores Lógicos Suportados (`condition` / booleano em `value`)

| Sintaxe | Exemplo | Comportamento |
| :--- | :--- | :--- |
| `chave` | `"fg_active"` | Verdadeiro se a chave for `true` ou número diferente de zero. |
| `!chave` | `"!fg_active"` | Inversão lógica (verdadeiro se `false` ou `0`). |
| `chave > valor` | `"cpu_temp > 80"` | Verdadeiro se o valor numérico for maior que o limite. |
| `chave < valor` | `"fps_app < 30"` | Verdadeiro se o valor numérico for menor que o limite. |
| `chave >= valor` | `"gpu_use >= 90"` | Verdadeiro se o valor numérico for maior ou igual ao limite. |
| `chave <= valor` | `"ram_use <= 4096"` | Verdadeiro se o valor numérico for menor ou igual ao limite. |

### Conversões Lineares e Soma na Exibição (`value`)

Como o protocolo serial envia unidades canônicas inteiras (`MHz`, `MB`, `°C`, `KB/s`), o campo `value` aceita expressões lineares simples no formato `chave [*|/ fator] [+|- offset]` e combinação linear de duas chaves no formato `chaveA + chaveB` ou `(chaveA + chaveB) [*|/ fator] [+|- offset]` em rótulos e séries de gráficos:

| Conversão | Exemplo de `value` | `format` recomendado |
| :--- | :--- | :--- |
| `MHz` → `GHz` | `"cpu_clock / 1000"` | `"%.2f"` |
| `MB` → `GB` | `"ram_use / 1024"` | `"%.1f"` |
| Soma VRAM Total (`GB`) | `"(vram_use + vram_shared) / 1024"` | `"%.1f"` |
| Soma VRAM Total (gráfico) | `"vram_use + vram_shared"` | — |
| `KB/s` → `MB/s` | `"net_down / 1024"` | `"%.1f"` |
| `KB/s` → `Mbps` | `"net_down * 0.008192"` | `"%.1f"` |
| `°C` → `°F` | `"cpu_temp * 1.8 + 32"` | `"%.0f"` |
| `°C` → `K` | `"cpu_temp + 273.15"` | `"%.0f"` |

### Efeito da Condição na Interface
- **Widgets Comuns (`label`, `image`, `dot`, `bar`):** Quando a `condition` é falsa, a flag `LV_OBJ_FLAG_HIDDEN` é adicionada ao objeto, tornando-o completamente invisível sem quebrar o layout dos demais componentes.
- **Séries de Gráfico (`series` dentro de `chart`):** Oculta a linha correspondente através de `lv_chart_hide_series`, permitindo gráficos adaptativos (por exemplo, exibindo a linha de Frame Generation apenas quando a tecnologia estiver ativa no jogo).

### Disponibilidade de Monitor (`_status`)

Todo pacote `data` traz a chave reservada `_status` no nível raiz, mapeando cada `id` de monitor para um booleano: `true` quando há amostra válida, `false` quando o monitor nunca coletou ou expirou (`stale_timeout`/`idle_timeout`). Os payloads dos monitores continuam canônicos (valores zerados quando indisponíveis), então `0` pode ser um valor real — a presença é decidida **somente** por `_status`.

```yaml
# Widget de valor: some quando o monitor está indisponível
- id: gpu_temp_val
  type: label
  value: gpu.temp
  condition: "_status.gpu"

# Placeholder: aparece apenas quando o monitor está indisponível
- id: gpu_temp_offline
  type: label
  text: "--"
  condition: "_status.gpu <= 0"
```

- **Gráficos:** séries de um monitor indisponível recebem `LV_CHART_POINT_NONE`, gerando uma descontinuidade real na curva (sem plotar zero e sem congelar o eixo); a autoescala ignora esses pontos. `0` real continua sendo plotado quando `_status` é `true`.
- **Limitação:** em série que soma monitores distintos (ex.: `"cpu.use + gpu.use"`), apenas o primeiro segmento da expressão decide o gap — evite misturar monitores numa mesma série.
- **Reservado:** `_status` não pode ser usado como `id` de monitor em `config.yml`.

---

## 8. Chaves Padronizadas de Telemetria

O serviço Montrics (`service`) disponibiliza as seguintes chaves de telemetria no payload `"type": "data"`:

| Chave | Tipo | Descrição | Exemplo |
| :--- | :--- | :--- | :--- |
| `cpu_use` | `int` | Percentual de uso global da CPU (0 a 100) | `45` |
| `cpu_clock` | `int` | Frequência máxima/média de operação da CPU (MHz) | `4200` |
| `cpu_temp` | `int` | Temperatura do processador (°C) | `62` |
| `cpu.name` | `str` | Nome do processador, até 20 caracteres | `Intel i5-10400F` |
| `ram_use` | `int` | Memória RAM utilizada pelo sistema em Megabytes / MiB (`bytes / 1024^2`) | `8602` |
| `ram_swap` | `int` | Memória Swap utilizada pelo sistema em Megabytes / MiB (`bytes / 1024^2`) | `512` |
| `gpu_use` | `int` | Percentual de utilização da GPU (0 a 100) | `98` |
| `gpu_clock` | `int` | Clock atual do núcleo da GPU (MHz) | `2350` |
| `gpu_temp` | `int` | Temperatura do chip gráfico (°C) | `58` |
| `gpu.name` | `str` | Nome da placa de vídeo, até 20 caracteres | `NVIDIA RTX 3060` |
| `vram_use` | `int` | Memória de vídeo dedicada (`mem_info_vram_used`) em Megabytes / MiB (`bytes / 1024^2`) | `4096` |
| `vram_shared` | `int` | Memória compartilhada de GPU / GTT (`mem_info_gtt_used`) em Megabytes / MiB (`bytes / 1024^2`) | `1024` |
| `fps_app` | `int` | Taxa de quadros gerada pela engine da aplicação | `75` |
| `fps_app_min` | `int` | 1% Low de FPS gerado pela aplicação | `52` |
| `ft_app` | `float` | Tempo de quadro da engine da aplicação (ms) | `13.33` |
| `fps_out` | `int` | Taxa de quadros final enviada ao display (com FG) | `150` |
| `fps_out_min` | `int` | 1% Low final enviado ao display (com FG) | `104` |
| `ft_out` | `float` | Tempo de quadro final exibido na tela (ms) | `6.67` |
| `fg_active` | `bool` | Indica se Frame Generation (FSR 3 / DLSS 3) está ativo | `true` |
| `net_down` | `int` | Taxa agregada de download das interfaces listadas em `net_interface` (KB/s) | `5120` |
| `net_up` | `int` | Taxa agregada de upload das interfaces listadas em `net_interface` (KB/s) | `1024` |

> [!NOTE]
> **Configuração de Rede (`net_interface`):** Para evitar contagem dupla com `lo`, bridges Docker/Podman ou túneis VPN, informe a lista explícita de interfaces desejadas em `~/.config/Montrics/config.toml` (ex.: `net_interface = ["enp4s0"]`). Se a lista estiver vazia, o daemon emite `0` e registra no log as interfaces detectadas na máquina.

---

## 9. Como Criar e Testar um Novo Layout

### 1. Criar a Pasta do Layout
Você pode criar a pasta do layout onde for mais conveniente — seja dentro do diretório do projeto ou em qualquer pasta pessoal do usuário:
```bash
# Exemplo 1: em pasta de usuário externa
mkdir -p ~/meu_tema/assets

# Exemplo 2: dentro de device-layout/ no projeto
mkdir -p device-layout/meu_layout_custom/assets
```

### 2. Escrever o `layout.yml`
Crie o arquivo `layout.yml` configurando a tela e os widgets desejados conforme as especificações deste documento. Quaisquer imagens referenciadas em `src` (ex: `assets/icone.png`) serão resolvidas automaticamente em relação à localização desse `layout.yml`.

### 3. Visualizar Prévia em Imagem PNG (`preview_layout.py`)
Antes mesmo de conectar a placa na porta USB, você pode gerar um PNG fiel ao que será renderizado no display:
```bash
# Gerar prévia do layout padrão (resolução nativa 320x240)
python3 scripts/preview_layout.py

# Gerar prévia de layout customizado com ampliação 2x (pixel-perfect)
python3 scripts/preview_layout.py -l device-layout/default_240x320/layout.yml -s 2
python3 scripts/preview_layout.py -l device-layout/grid_320x240/layout.yml -s 2

# Visualizar dentro da moldura física do display ESP32-2432S028 (CYD)
python3 scripts/preview_layout.py --device -s 2

# Testar com Frame Generation desativado (validação de regras condicionais)
python3 scripts/preview_layout.py --no-fg
```

Os números desse PNG são de exemplo. Para rodar a mesma leitura no console, sem abrir a serial e sem gerar imagem:

```bash
PYTHONPATH=daemon python -m montrics_daemon.preview
```

No Windows, depois de instalar o daemon no `.venv` (veja o README): `.\.venv\Scripts\python.exe -m montrics_daemon.preview`. O subtítulo de CPU e GPU do `default_320x240` usa `cpu.name` e `gpu.name`, preenchidos pelo daemon com o nome informado pelo sistema.

### 4. Testar via Script de Simulação Serial
Utilize o script `test_sender.py` passando o caminho direto (relativo ou absoluto) para o seu `layout.yml`:
```bash
# Apontando para arquivo externo via caminho absoluto ou relativo
python scripts/test_sender.py --layout ~/meu_tema/layout.yml --port /dev/ttyUSB0

# Ou apontando para arquivo no repositório
python scripts/test_sender.py --layout device-layout/meu_layout_custom/layout.yml --port /dev/ttyUSB0

# Simular monitor indisponível (_status false): gap nas séries e placeholders visíveis
python scripts/test_sender.py --layout device-layout/default_320x240/layout.yml --offline gpu

# Simular daemon antigo (pacote sem _status): comportamento anterior preservado
python scripts/test_sender.py --layout device-layout/default_320x240/layout.yml --no-status
```

### 5. Configurar no Serviço Oficial
Para que o daemon do Montrics utilize o layout customizado, basta apontar o caminho do arquivo `layout.yml` na configuração (`layout_file` em `daemon/config/models.py` ou via parâmetro de configuração do serviço):
```python
# Caminho absoluto para layout externo:
layout_file = "/home/usuario/meu_tema/layout.yml"

# Ou caminho relativo a partir do projeto:
layout_file = "device-layout/default_320x240/layout.yml"
# Layout horizontal em grade 2x2 (CPU, GPU, FPS e NET com gráficos):
layout_file = "device-layout/grid_320x240/layout.yml"
```
