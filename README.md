# [LOGISTYCS](https://app.powerbi.com/view?r=eyJrIjoiMzA3MDZjZTItZTYzMC00NDgyLTg5ZDQtNGZkMWZhNzQ5YTJkIiwidCI6IjNhMjEzMDVlLTk2ZjktNDEzMS1iYWMyLWQxYzlhN2ZiNTRlNSJ9)

*Logistics + analytics.*

Dashboard de acompanhamento do transporte interno de materiais feito com carrinhos elétricos, numa operação com SLA contratual de 20 minutos por entrega. O projeto cobre o caminho completo: simulação dos dados em Python, banco SQLite, datasets em SQL, modelo em estrela no Power BI e a leitura dos resultados de cada página.

**[Abrir o relatório publicado no Power BI](https://app.powerbi.com/view?r=eyJrIjoiMzA3MDZjZTItZTYzMC00NDgyLTg5ZDQtNGZkMWZhNzQ5YTJkIiwidCI6IjNhMjEzMDVlLTk2ZjktNDEzMS1iYWMyLWQxYzlhN2ZiNTRlNSJ9)**

> [!NOTE]
> **Os dados são simulados.** O cenário se baseia na operação de transporte interno que a MRO fazia nos Estúdios Globo (Projac). Locais, frota, turnos e regras de SLA são próximos dos reais, mas todos os registros foram gerados pelo `script.py`, e os números não representam a operação real.

**Stack:** Python (pandas, NumPy) · SQLite · SQL · Google Sheets · Power BI (Power Query/M, DAX, PBIP com TMDL e PBIR)

## Principais resultados

- **47.676 solicitações** entre jan/2020 e dez/2021: 35.812 entregas concluídas, 10.460 canceladas pelo solicitante (21,9%) e 1.404 não concluídas (3,8% das despachadas).
- **52,0% das entregas dentro do SLA**, com lead time médio de 20,2 min. O número junta dois momentos: 32,6% no SLA até out/2020 (22,8 min em média) e 77,9% a partir de jun/2021 (16,7 min).
- **A melhora veio do carregamento** (8,7 → 3,7 min) e do deslocamento até a coleta (6,1 → 3,3 min). O descarregamento foi no sentido contrário (3,5 → 6,4 min) e virou a etapa mais longa.
- **A van box é mais lenta que a caçamba:** 21,4 min e 43,4% no SLA, contra 19,2 min e 59,0%. A diferença está no carregamento e no descarregamento.
- **14,5% das entregas têm ocorrência.** Seis tipos somam de 2,3 a 4,1 min ao lead time, e "Excesso de material" é a mais frequente e a que mais atrasa. Com ocorrência, 22,0% das entregas não são concluídas; sem ela, 0,7%.
- **Condutores, assistentes e turnos têm desempenho equivalente:** as diferenças de % no SLA ficam dentro da variação aleatória.
- **Figurino responde por 73% dos itens transportados**, e os carrinhos saem em média com 44% da capacidade ocupada.

## A operação

Carrinhos elétricos levam materiais de produção (figurino, objetos de cena, mobiliário, caracterização etc.) entre 23 locais: 10 estúdios internos, 4 MGs, 4 cidades cenográficas, os acervos e armazéns (Guarda-roupa central, Galpão Santa Cruz e Frota cenográfica) e outros pontos (BBB e Co-geração).

- **Frota:** 5 Carryall 700 abertos (caçamba, 580 L) e 3 Carryall 700 van box (2.900 L).
- **Funcionamento:** de segunda a sexta, das 8h às 22h; aos sábados, das 8h às 14h.
- **Equipe:** dois turnos, cada um com 4 condutores e 3 assistentes de logística. O turno A trabalha nos dias úteis das 8h às 17h; o turno B, nos dias úteis das 17h às 22h e aos sábados. As equipes trocam de turno toda semana.
- **Status:** concluída, não concluída ou cancelada. A cancelada é a desistência do solicitante antes do despacho e não tem registro de tempos.

Cada entrega registra cinco marcos de tempo (A a E), que definem as etapas:

| Etapa | Trecho | Entra no SLA |
|---|---|---|
| Espera p/ despacho | requisição → A (início da condução até a coleta) | não |
| Deslocamento até a coleta | A → B (início da coleta) | sim |
| Carregamento | B → C (fim da coleta) | sim |
| Deslocamento até a entrega | C → D (fim da condução até a entrega) | sim |
| Descarregamento | D → E (fim da entrega) | sim |

O **lead time** é o tempo de A a E. A entrega está **dentro do SLA** quando ele é de no máximo 20 min.

## Do dado ao relatório

```mermaid
flowchart LR
    A["inputs/data.xlsx<br/>parâmetros"] --> B["script.py<br/>simulação"]
    B --> C[("mro.db<br/>SQLite")]
    C --> D["utils/dataset-queries.sql<br/>datasets"]
    D --> E["Google Sheets<br/>entregas · itens_entregas"]
    E --> F["Power BI<br/>Power Query → modelo estrela → 6 páginas"]
```

```
.
├── inputs/data.xlsx           parâmetros da simulação
├── script.py                  gera o banco mro.db
├── utils/dataset-queries.sql  consultas que montam os datasets do Power BI
├── powerbi/                   projeto Power BI (PBIP)
├── assets/                    prints das páginas do relatório
└── requirements.txt
```

### 1. Parâmetros (`inputs/data.xlsx`)

| Aba | O que define |
|---|---|
| `locais` | coordenadas, peso de cada local na demanda e temporada (início, fim e força) |
| `status` | proporção de concluídas (75%), não concluídas (3%) e canceladas (22%) |
| `observações` | os 10 tipos de ocorrência e a frequência de cada um |
| `carrinhos`, `carrinhos_detalhes` | frota e capacidade de cada modelo |
| `condutores`, `assistentes` | equipe |
| `acervos`, `categorias`, `armazenagem` | 9 acervos, 31 categorias, quantidade de SKUs e exemplos de itens por categoria |
| `entregas` | proporção de cada etapa no lead time, antes e depois da melhoria |
| `infos` | regras de negócio da operação |

### 2. Simulação (`script.py`)

O script lê a planilha e grava o banco `mro.db`. A semente é fixa (42), então o resultado é reproduzível.

1. **Catálogo:** 620.200 itens (SKUs), na quantidade definida para cada categoria. Cada item recebe um nome no formato `Categoria - exemplo #nnnnn` e uma cubagem sorteada dentro da faixa do seu acervo, que vai de 1–15 L (caracterização) a 450–1.400 L (mobiliário pesado).
2. **Demanda:** cerca de 1,5 entrega por condutor por hora, distribuída ao longo do dia. Nos dias úteis, o pico é às 14h; aos sábados, a demanda é maior até as 10h e cai depois.
3. **Origem e destino:** sorteados pelo peso de cada local, que aumenta durante a temporada do local (×1,25 se fraca, ×1,6 se mediana, ×2,2 se forte). A distância entre os locais é calculada pela fórmula de Haversine.
4. **Frota e equipe:** a van box é usada em 85% das viagens que passam pelo Guarda-roupa central e em 30% das demais. Condutor e assistente são sorteados entre os da equipe do turno.
5. **Tempos:** a espera para despacho segue uma distribuição Gama com média de 2 min. O lead time base segue uma distribuição de Poisson com mediana de 22 min até out/2020, que cai em linha reta até 16 min em mai/2021 (curva de aprendizado). Esse tempo é repartido entre as etapas pelas proporções de cada momento:

   | Etapa | Até out/2020 | A partir de jun/2021 |
   |---|---|---|
   | Deslocamento até a coleta | 27% | 20% |
   | Carregamento | 38% | 22% |
   | Deslocamento até a entrega | 20% | 20% |
   | Descarregamento | 15% | 38% |

   Depois entram os ajustes: a distância pesa nos deslocamentos, a van box aumenta o tempo de manuseio em 15% e a caçamba o reduz em 8%, e cada etapa recebe um ruído de cerca de 10%.
6. **Ocorrências:** recebem uma observação 85% das entregas não concluídas e 12% das concluídas. "Excesso de material" aumenta o manuseio em 35%. Pista interditada, carrinho enguiçado, carrinho sem bateria, bloqueio por gravação e setor fechado aumentam os deslocamentos em 30%. Acidente, pneu furado, avaria de material e carga em risco não alteram os tempos.
7. **Itens de cada entrega:** a van box leva figurino. Nas demais viagens, o acervo depende do local de coleta: a Frota cenográfica envia itens de frota; o Galpão Santa Cruz, mobiliário, peças modulares e vegetação; os outros locais, objetos de cena, mobiliário leve, caracterização, vegetação e almoxarifado. Os itens entram até o carrinho atingir uma ocupação-alvo, que cresce com o tempo de manuseio (85% a 99% quando há excesso de material), sem passar da capacidade.

### 3. Banco gerado (`mro.db`)

```mermaid
erDiagram
    acervos {
        INTEGER ID PK
        TEXT acervo
    }
    assistentes {
        INTEGER ID PK
        TEXT nome
    }
    carrinhos {
        INTEGER ID PK
        INTEGER detalheID FK
    }
    carrinhos_detalhes {
        INTEGER ID PK
        TEXT Modelo
        REAL cubagem
    }
    categorias {
        INTEGER ID PK
        TEXT categoria
        INTEGER acervoID FK
    }
    condutores {
        INTEGER ID PK
        TEXT nome
    }
    distancias {
        INTEGER coleta_localID PK,FK
        INTEGER entrega_localID PK,FK
        REAL distancia_m
    }
    entregas {
        INTEGER ID PK
        INTEGER assistenteID FK
        INTEGER condutorID FK
        INTEGER carrinhoID FK
        INTEGER coleta_localID FK
        INTEGER entrega_localID FK
        TEXT horario_requisicao
        TEXT inicio_conducao_coleta
        TEXT inicio_coleta
        TEXT fim_coleta
        TEXT fim_conducao_entrega
        TEXT fim_entrega
        INTEGER statusID FK
        INTEGER observacaoID FK
    }
    itens {
        INTEGER ID PK
        TEXT nome
        INTEGER categoriaID FK
        REAL cubagem
    }
    itens_entregas {
        INTEGER ID PK
        INTEGER entregaID FK
        INTEGER itemID FK
    }
    locais {
        INTEGER ID PK
        TEXT Local
        REAL lat
        REAL long
    }
    observacoes {
        INTEGER ID PK
        TEXT observacao
    }
    status {
        INTEGER ID PK
        TEXT status
    }
    carrinhos_detalhes ||..o{ carrinhos : "fk_carrinhos_detalhes_0"
    acervos ||..o{ categorias : "fk_acervos_0"
    locais ||--o{ distancias : "fk_locais_0"
    locais ||--o{ distancias : "fk_locais_1"
    observacoes |o..o{ entregas : "fk_observacoes_0"
    status ||..o{ entregas : "fk_status_1"
    locais ||..o{ entregas : "fk_locais_2"
    locais ||..o{ entregas : "fk_locais_3"
    carrinhos ||..o{ entregas : "fk_carrinhos_4"
    condutores ||..o{ entregas : "fk_condutores_5"
    assistentes ||..o{ entregas : "fk_assistentes_6"
    categorias ||..o{ itens : "fk_categorias_0"
    itens ||..o{ itens_entregas : "fk_itens_0"
    entregas ||..o{ itens_entregas : "fk_entregas_1"
```

O banco tem 47.676 entregas, 917.717 vínculos entre item e entrega (as canceladas não levam itens), 620.200 itens no catálogo e 529 pares de distância entre os 23 locais.

### 4. Datasets (`utils/dataset-queries.sql`)

- **Consulta 1 → aba `entregas`:** uma linha por solicitação (47.676), já com nomes, status, ocorrência, coordenadas e distância.
- **Consulta 2 → aba `itens_entregas`:** uma linha por item em cada entrega (917.717), com acervo, categoria e cubagem.
- **Consulta 3:** catálogo completo de itens (não é usada no relatório).

Os resultados das duas primeiras consultas vão para uma planilha no Google Sheets, que é a fonte do Power BI.

### 5. Modelo no Power BI (`powerbi/`)

O projeto está salvo no formato PBIP: o modelo semântico em TMDL e o relatório em PBIR. Os dois são arquivos de texto, o que permite versionar e revisar as mudanças pelo git.

No Power Query, as consultas de staging definem os tipos das colunas e calculam a duração de cada etapa, o lead time, o turno, a faixa de lead time e a situação do SLA. Dois parâmetros controlam a fonte: `UrlPlanilha` (o endereço da planilha) e `MetaSLA_min` (a meta de 20 min, que deve ficar igual à medida `[Meta SLA (min)]`).

As duas abas viram um modelo em estrela:

| Tabela | Conteúdo |
|---|---|
| `fEntregas` | uma linha por solicitação: marcos, duração das etapas, lead time, turno, situação do SLA e distância |
| `fEtapas` | uma linha por etapa de cada entrega; base dos histogramas e da composição do lead time |
| `fItensEntregas` | uma linha por item transportado, com a cubagem |
| `dCalendario`, `dHora` | datas (marcada como tabela de datas) e horas do dia |
| `dCondutor`, `dAssistente`, `dCarrinho` | equipe e frota, com o modelo e a capacidade de cada carrinho |
| `dLocalColeta`, `dLocalEntrega` | o mesmo cadastro de locais nos papéis de origem e de destino, com coordenadas e grupo |
| `dStatus`, `dObservacao` | status e tipos de ocorrência, agrupados em acesso e vias, equipamento, carga e acidente |
| `dEtapa` | as cinco etapas, em ordem, indicando quais entram no lead time |
| `dItem` | hierarquia Acervo › Categoria › Tipo de material › Item (o tipo de material é extraído do nome do item) |
| `_Medidas` | 42 medidas DAX organizadas em pastas |

`fEtapas` e `fItensEntregas` se ligam a `fEntregas` pelo ID da entrega, então os filtros de data, turno, equipe e local também valem para elas.

Regras de cálculo:

- Lead time e SLA consideram só as entregas concluídas.
- % não concluídas e % com ocorrência são calculadas sobre as entregas despachadas (concluídas e não concluídas). As canceladas ficam de fora porque não chegaram a sair.
- Impacto no LT = lead time médio das entregas com ocorrência − lead time médio das entregas sem ocorrência.
- Velocidade média = distância entre a coleta e a entrega ÷ tempo do deslocamento até a entrega.
- Ocupação do carrinho = cubagem dos itens ÷ capacidade do carrinho, em média por entrega.

O tema (`MRO_Tema.json`) usa azul-marinho e verde. Verde, âmbar e vermelho ficam reservados para status e SLA, e as etapas seguem uma escala de azul, da mais clara à mais escura.

## Análise por página

Todas as páginas têm as mesmas segmentações, sincronizadas entre si: período, turno, tipo de carrinho, condutor e local de entrega.

### Visão geral

![Página Visão geral](assets/1_visao_geral.png)

Indicadores do período, evolução mensal de volume, lead time e % no SLA, solicitações por status e um mapa de calor da demanda por dia da semana e hora.

- **Volume estável:** entre 1.300 e 1.650 entregas concluídas por mês, cerca de 57 por dia de operação. A sazonalidade aparece na distribuição entre os locais, não no total (ver *Locais e fluxos*).
- **Dois momentos de desempenho:** o lead time médio fica acima da meta até out/2020, cai entre nov/2020 e mai/2021 e se estabiliza abaixo dela.

  | Período | Entregas concluídas | LT médio | LT P90 | % no SLA |
  |---|---|---|---|---|
  | jan a out/2020 | 14.928 | 22,8 min | 30,1 min | 32,6% |
  | nov/2020 a mai/2021 (transição) | 10.424 | 19,9 min | 27,0 min | 53,8% |
  | jun a dez/2021 | 10.460 | 16,7 min | 22,8 min | 77,9% |

  Mesmo no melhor período, cerca de 1 em cada 5 entregas passa dos 20 min.
- **Cancelamentos:** 21,9% das solicitações são canceladas pelo solicitante, ou seja, 1 em cada 5 pedidos não chega a sair.
- **Demanda:** nos dias úteis, as solicitações sobem de cerca de 4 por hora às 8h para 8,3 a 8,8 às 14h e caem para menos de 4 às 21h. No sábado, a demanda começa no pico (8,1 às 8h) e cai até 4,5 às 13h. O turno B (17h às 22h) atende a parte menos movimentada do dia com o mesmo tamanho de equipe do turno A.

### Lead time e SLA

![Página Lead time e SLA](assets/2_lead_time_sla.png)

Distribuição do lead time total (verde dentro do SLA, vermelho fora), distribuição de cada etapa, tempo médio por etapa e composição do lead time mês a mês.

- **A meta fica no pico da distribuição.** As faixas mais frequentes são as de 17, 18 e 19 min, logo abaixo dos 20, então pequenas variações tiram muitas entregas do SLA. A cauda acima de 30 min (5,8% das entregas) é quase toda de 2020 (86%) e concentra van box (67%) e ocorrências (27%, contra 12% no total).
- **No período todo, o carregamento é a etapa mais longa** (6,5 min), seguido do deslocamento até a coleta (4,9), do descarregamento (4,8) e do deslocamento até a entrega (4,0). A espera para despacho (2,0 min) não entra no SLA.
- **A média do período esconde uma inversão.** A composição mês a mês mostra de onde veio o ganho:

  | Etapa | jan a out/2020 | jun a dez/2021 | Diferença |
  |---|---|---|---|
  | Deslocamento até a coleta | 6,1 min | 3,3 min | −2,8 |
  | Carregamento | 8,7 min | 3,7 min | −5,0 |
  | Deslocamento até a entrega | 4,5 min | 3,3 min | −1,2 |
  | Descarregamento | 3,5 min | 6,4 min | +2,9 |
  | **Lead time** | **22,8 min** | **16,7 min** | **−6,1** |

  Em 2021, o descarregamento passou a ser a etapa mais longa (38% do lead time) e é o próximo ponto a atacar.
- **Tipo de carrinho:** com o filtro de tipo de carrinho, a van box (45% das entregas concluídas) aparece com lead time médio de 21,4 min e 43,4% no SLA, contra 19,2 min e 59,0% da caçamba. A diferença está no manuseio: carregamento de 7,3 contra 5,9 min e descarregamento de 5,4 contra 4,3 min.

### Locais e fluxos

![Página Locais e fluxos](assets/3_locais_fluxos.png)

Mapa dos pontos de entrega (bolha proporcional às entregas concluídas), ranking de destinos e matriz de fluxos entre grupos de locais.

- **Destinos concentrados:** Guarda-roupa central (4.630), MG2 (4.427), MG4 (4.257) e Galpão Santa Cruz (4.208) recebem 48,9% das entregas. Cada um dos 10 estúdios internos recebe cerca de 800.
- **Fluxos:** os MGs são o maior grupo tanto na origem (13.403 entregas) quanto no destino (13.128). Os fluxos mais intensos ligam os MGs aos acervos e armazéns, nos dois sentidos (4.142 e 4.069), e os MGs entre si (4.044).
- **Temporadas:** comparando períodos, aparecem as temporadas dos locais. O BBB recebe 9,1% das entregas de janeiro a abril e 5,2% no resto do ano. O Galpão Santa Cruz recebe 13,3% de novembro a maio e 9,6% fora desse período. Os estúdios A a F têm mais demanda de janeiro a julho, e os estúdios G a J, de agosto a dezembro.

### Condutores e assistentes

![Página Condutores e assistentes](assets/4_condutores_assistentes.png)

Tabela de desempenho por condutor, produtividade × % no SLA, lead time de cada condutor por etapa e tabela por assistente.

- **Nenhum condutor se destaca.** Os 8 condutores fizeram entre 4.400 e 4.549 entregas (7,7 a 7,9 por dia trabalhado), com lead time médio de 20,1 a 20,3 min e de 50,9% a 53,4% no SLA. Com cerca de 4.450 entregas por condutor, a margem de erro (95%) em torno de 52% é de ±1,5 ponto percentual, então essa faixa é compatível com variação aleatória: um ranking com esses dados premiaria o acaso. O eixo do gráfico de dispersão começa em 50,5%, o que faz as diferenças parecerem maiores do que são.
- **A composição por etapa é igual para todos.** O mesmo vale para os assistentes (5.864 a 6.092 entregas, com 6,5 min de carregamento e 4,8 min de descarregamento para todos) e para os turnos (51,9% no SLA no turno A e 52,2% no turno B).
- **Distância:** 18.081 km em dois anos, de 2.210 a 2.310 km por condutor, a uma velocidade média de 7,6 km/h no trecho até a entrega. A distância é medida em linha reta entre os locais (ver *Limitações*).

Na simulação, o condutor é sorteado e não influencia os tempos. Com dados reais, esta página serve para identificar quem foge do padrão.

### Ocorrências

![Página Ocorrências](assets/5_ocorrencias.png)

Volume por tipo de ocorrência, impacto no lead time, % de não concluídas por tipo, evolução mensal por grupo e tabela-resumo.

- **14,5% das entregas despachadas têm ocorrência** (5.407). O grupo de equipamento (carrinho sem bateria, carrinho enguiçado e pneu furado) é o maior, com 2.082 casos (38,5%).
- **Seis tipos atrasam a entrega e quatro não:**

  | Ocorrência | Entregas | Impacto no lead time |
  |---|---|---|
  | Excesso de material | 1.038 | +4,1 min |
  | Carrinho enguiçado | 819 | +3,0 min |
  | Pista interditada | 779 | +2,7 min |
  | Setor fechado | 457 | +2,5 min |
  | Carrinho sem bateria | 986 | +2,5 min |
  | Bloqueio por gravação | 451 | +2,3 min |
  | Pneu furado, acidente, avaria de material e carga em risco | 877 | de −0,3 a +0,1 min |

  "Excesso de material" é a ocorrência mais frequente e a que mais atrasa, então é a prioridade natural.
- **Ocorrência e não conclusão andam juntas:** 22,0% das entregas com ocorrência não são concluídas, contra 0,7% das entregas sem ocorrência. A variação entre os tipos (de 19,9% a 25,7%) está dentro da margem esperada para grupos de 150 a 1.000 entregas.
- **As ocorrências não caíram com a melhoria do lead time:** ficam entre 200 e 280 por mês nos dois anos.

### Materiais

![Página Materiais](assets/6_materiais.png)

Volume de itens e cubagem, itens por acervo, os 15 tipos de material mais transportados, a matriz de acervo e categoria e a origem de cada acervo.

- **Escala:** 882.751 itens em 35.812 entregas concluídas (24,6 por entrega), 308.383 SKUs distintos (metade do catálogo de 620.200) e 16.318 m³ transportados.
- **Figurino domina:** 641.166 itens (73%) em 16.046 entregas (45%). São peças pequenas, que viajam em grande quantidade a cada entrega. Em seguida vêm objetos de cena (16%) e caracterização e visagismo (8%). Os acervos volumosos viajam quase um item por vez: o mobiliário pesado teve 655 itens em 655 entregas.
- **Tipos mais transportados:** os 11 primeiros são de figurino. As peças principais (moda praia e íntima, vestuário casual, gala e festa, blazers e alfaiataria) somam cerca de 48 mil itens cada; os calçados, cerca de 24 mil cada. Em seguida vêm os óculos de grau, de caracterização. "1950" e "1980 etc." são sobras de nomes cortados na geração dos dados (ver *Limitações*).
- **Ocupação de 44%:** em média, os carrinhos saem com menos da metade da capacidade, o que indica espaço para consolidar cargas.
- **Origem:** a matriz de local de coleta × acervo mostra figurino saindo de todos os locais, porque na simulação o acervo segue o tipo de carrinho (ver *Limitações*).

## Limitações da simulação

Algumas regras do gerador simplificam a operação, e isso aparece nos resultados:

- **Sem fila:** o lead time não depende do volume de pedidos, então os picos de demanda não pioram o SLA.
- **Equipe neutra:** condutor, assistente e turno são sorteados e não afetam os tempos. As diferenças entre eles são ruído.
- **Fluxos simétricos:** origem e destino são sorteados de forma independente, com os mesmos pesos, então o volume de A para B é parecido com o de B para A.
- **Acervo definido pelo carrinho:** toda van box leva figurino, o que faz o figurino sair de qualquer local de coleta.
- **Status antes da ocorrência:** o status é sorteado primeiro, e a ocorrência depois, com chance maior para as não concluídas. A relação entre ocorrência e não conclusão é uma associação, não uma causa.
- **Distância em linha reta:** a distância entre locais é geodésica (Haversine), então a distância percorrida e a velocidade média ficam subestimadas.
- **Nomes de itens:** o script separa os exemplos de cada categoria por vírgula, inclusive dentro de parênteses, e gera nomes como "Alfaiataria (ternos" e "1950". O Power Query corrige a maior parte, mas alguns fragmentos sobram no tipo de material.

## Como reproduzir

1. Gerar o banco, a partir da raiz do repositório:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   python script.py              # cria mro.db
   ```

2. Rodar as consultas 1 e 2 de `utils/dataset-queries.sql` no `mro.db` e carregar os resultados numa planilha do Google Sheets, nas abas `entregas` e `itens_entregas`. A planilha usada no relatório publicado está [aqui](https://docs.google.com/spreadsheets/d/1YChPYTXjziNsMoVfl1v4pfm8PPxdth6_zz0QxIu6UsI/edit?usp=sharing); uma nova execução do script pode gerar números um pouco diferentes dos dela.
3. Abrir `powerbi/lojistics.pbip` no Power BI Desktop. Para usar outra planilha, troque o parâmetro `UrlPlanilha` em *Transformar dados › Editar parâmetros*. Depois, clique em *Atualizar*.
