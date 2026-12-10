# MRO (developing)

Repo com projeto simulado de projetos feitos em uma empresa de logística (MRO) para o contrato Globo no Projac. Os quais:

- Dados fictícios mas com estrutura real da situação enfrentada.
- Dashboard para análise e acompanhamento do setor de transportes interno no Projac.
- ML de classificação de SKUs do setor de armazenagem. Com o intuito de limpar/padronizar nomes catalogados dos itens.
- link gsheets [aqui](https://docs.google.com/spreadsheets/d/1-xdnfX95SeCDszOfjWtWjhtj6zJ_phzKmWX406hnSPQ/edit?gid=785901843#gid=785901843). Deve baixar MRO.xlsx e colocar na raíz.
- Arquivo [script.py](/script.py) randomiza os dados e cria [mro.db](/mro.db).

ERD:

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