import re
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

# ==============================================================================
# 1. CONFIGURAÇÕES GERAIS
# ==============================================================================
XLSX_PATH = Path("./inputs/data.xlsx")       # Planilha baixada do Google Drive
DB_PATH = Path("mro.db")                    # Banco SQLite de saída
SEED = 42                                   # Reprodutibilidade

DATA_INICIO = pd.Timestamp("2020-01-01")
DATA_FIM = pd.Timestamp("2021-12-31")
FATOR_ENTREGAS_HORA_CONDUTOR = 1.5  # Média efetiva por condutor ativo/hora

# Marcos da curva de aprendizado do Lead Time (22 min -> 16 min)
DT_PLATO_1_FIM = pd.Timestamp("2020-10-31 23:59:59")
DT_RAMPA_INICIO = pd.Timestamp("2020-11-01 00:00:00")
DT_RAMPA_FIM = pd.Timestamp("2021-05-31 23:59:59")

rng = np.random.default_rng(SEED)

# ==============================================================================
# 2. FUNÇÕES AUXILIARES DE PARSING E GEOLOCALIZAÇÃO
# ==============================================================================
def parse_pct(val) -> float:
    if pd.isna(val):
        return 0.0
    if isinstance(val, (int, float)):
        return float(val) if val <= 1.0 else float(val) / 100.0
    s = str(val).strip().replace("%", "").replace(",", ".")
    return float(s) / 100.0 if s else 0.0

def parse_num(val) -> float:
    if pd.isna(val):
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    elif re.match(r"^\d{1,3}(\.\d{3})+$", s):
        s = s.replace(".", "")
    return float(s)

def haversine_matrix_m(lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
    """Calcula a matriz de distâncias geodésicas (em metros) via fórmula de Haversine."""
    raio_terra_m = 6_371_000.0
    lat1 = np.radians(lats)[:, None]
    lon1 = np.radians(lons)[:, None]
    lat2 = np.radians(lats)[None, :]
    lon2 = np.radians(lons)[None, :]

    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2.0) ** 2
    dist = 2.0 * raio_terra_m * np.arcsin(np.minimum(1.0, np.sqrt(a)))
    np.fill_diagonal(dist, 0.0)
    return dist

MESES_PT = {
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3,
    "abril": 4, "maio": 5, "junho": 6, "julho": 7,
    "agosto": 8, "setembro": 9, "outubro": 10,
    "novembro": 11, "dezembro": 12,
}

FORCA_SAZONAL = {
    "fraca": 1.25,
    "mediana": 1.60,
    "forte": 2.20,
}

def mes_no_intervalo(mes: int, m_ini: int, m_fim: int) -> bool:
    if m_ini <= m_fim:
        return m_ini <= mes <= m_fim
    return mes >= m_ini or mes <= m_fim

# ==============================================================================
# 3. LEITURA E NORMALIZAÇÃO DAS ABAS DA PLANILHA
# ==============================================================================
def carregar_planilha(xlsx_path: Path) -> dict:
    xl = pd.ExcelFile(xlsx_path)

    locais = pd.read_excel(xl, "locais").dropna(subset=["ID"]).copy()
    locais["ID"] = locais["ID"].astype(int)
    locais["lat"] = locais["lat"].apply(parse_num)
    locais["long"] = locais["long"].apply(parse_num)
    locais["proporcao"] = locais["proporção"].apply(parse_pct)

    status_df = pd.read_excel(xl, "status").dropna(subset=["ID"]).copy()
    status_df["ID"] = status_df["ID"].astype(int)
    status_df["proporcao"] = status_df["proporção"].apply(parse_pct)

    condutores = pd.read_excel(xl, "condutores").dropna(subset=["ID"]).copy()
    condutores["ID"] = condutores["ID"].astype(int)

    assistentes = pd.read_excel(xl, "assistentes").dropna(subset=["ID"]).copy()
    assistentes["ID"] = assistentes["ID"].astype(int)

    obs_df = pd.read_excel(xl, "observações").dropna(subset=["ID"]).copy()
    obs_df["ID"] = obs_df["ID"].astype(int)
    obs_df["proporcao"] = obs_df["proporção"].apply(parse_pct)

    carrinhos = pd.read_excel(xl, "carrinhos").dropna(subset=["ID"]).copy()
    carrinhos["ID"] = carrinhos["ID"].astype(int)
    carrinhos["detalheID"] = carrinhos["detalheID"].astype(int)

    carrinhos_det = pd.read_excel(xl, "carrinhos_detalhes").dropna(subset=["ID"]).copy()
    carrinhos_det["ID"] = carrinhos_det["ID"].astype(int)
    carrinhos_det["cubagem"] = carrinhos_det["Cubagem (L)"].apply(parse_num)

    # Matriz de distâncias calculada via Haversine a partir de lat/long
    raw_dist = haversine_matrix_m(locais["lat"].to_numpy(), locais["long"].to_numpy())
    local_ids = locais["ID"].to_numpy()
    max_id = int(local_ids.max())
    dist_matrix = np.zeros((max_id + 1, max_id + 1), dtype=float)

    for idx_i, id_i in enumerate(local_ids):
        for idx_j, id_j in enumerate(local_ids):
            dist_matrix[int(id_i), int(id_j)] = float(raw_dist[idx_i, idx_j])

    # Tabela relacional de distâncias (todos os pares coleta_localID x entrega_localID)
    linhas_dist = []
    for id_i in local_ids:
        for id_j in local_ids:
            linhas_dist.append({
                "coleta_localID": int(id_i),
                "entrega_localID": int(id_j),
                "distancia_m": round(float(dist_matrix[int(id_i), int(id_j)]), 2),
            })
    distancias_df = pd.DataFrame(linhas_dist)

    # Proporções dos tempos intermediários na aba entregas (colunas T:W)
    ent_sheet = pd.read_excel(xl, "entregas")
    lt_ref = ent_sheet[["lead time", "proporcao_1", "proporcao_2"]].dropna(subset=["lead time"]).copy()
    lt_ref = lt_ref[lt_ref["lead time"].str.strip().str.lower() != "total"]
    prop_1 = np.nan_to_num(lt_ref["proporcao_1"].apply(parse_pct).to_numpy(), nan=0.25)
    prop_2 = np.nan_to_num(lt_ref["proporcao_2"].apply(parse_pct).to_numpy(), nan=0.25)
    prop_1 = prop_1 / prop_1.sum()
    prop_2 = prop_2 / prop_2.sum()

    # Armazenagem e abas normalizadas (acervos e categorias)
    armaz = pd.read_excel(xl, "armazenagem").dropna(subset=["Tipo de Acervo", "Categoria"]).copy()
    armaz["SKUs na categoria"] = armaz["SKUs na categoria"].apply(parse_num).astype(int)

    categorias_dim = pd.read_excel(xl, "categorias").dropna(subset=["ID", "categoria", "acervoID"]).copy()
    categorias_dim["ID"] = categorias_dim["ID"].astype(int)
    categorias_dim["acervoID"] = categorias_dim["acervoID"].astype(int)

    acervos_dim = pd.read_excel(xl, "acervos").dropna(subset=["ID", "acervo"]).copy()
    acervos_dim["ID"] = acervos_dim["ID"].astype(int)

    return {
        "locais": locais,
        "status": status_df,
        "condutores": condutores,
        "assistentes": assistentes,
        "observacoes": obs_df,
        "carrinhos": carrinhos,
        "carrinhos_detalhes": carrinhos_det,
        "dist_matrix": dist_matrix,
        "distancias": distancias_df,
        "prop_1": prop_1,
        "prop_2": prop_2,
        "armazenagem": armaz,
        "categorias_dim": categorias_dim,
        "acervos_dim": acervos_dim,
    }

# ==============================================================================
# 4. ETAPA 1: GERAÇÃO DO CATÁLOGO DE ITENS (620.200 ITENS)
# ==============================================================================
CUBAGEM_POR_ACERVO = {
    1: (2.0, 35.0),     # Objetos de Cena
    2: (3.0, 25.0),     # Figurino
    3: (450.0, 1400.0), # Mobiliário Pesado
    4: (60.0, 280.0),   # Mobiliário Leve
    5: (1.0, 15.0),     # Caracterização e Visagismo
    6: (120.0, 650.0),  # Peças Cenográficas Modulares
    7: (150.0, 500.0),  # Frota Cenográfica
    8: (25.0, 220.0),   # Vegetação e Paisagismo
    9: (10.0, 180.0),   # Almoxarifado
}

def gerar_itens(dados: dict) -> pd.DataFrame:
    armaz = dados["armazenagem"].merge(
        dados["categorias_dim"], left_on="Categoria", right_on="categoria", how="inner"
    )

    blocos = []
    item_seq = 1
    for _, row in armaz.iterrows():
        qtd = int(row["SKUs na categoria"])
        cat_id = int(row["ID"])
        ac_id = int(row["acervoID"])
        cat_nome = str(row["Categoria"]).strip()
        exemplos = [e.strip() for e in str(row["Exemplos"]).split(",") if e.strip()]

        idx_local = np.arange(1, qtd + 1)
        ex_escolhidos = rng.choice(exemplos, size=qtd)
        nomes = [f"{cat_nome} - {ex} #{i:05d}" for ex, i in zip(ex_escolhidos, idx_local)]

        v_min, v_max = CUBAGEM_POR_ACERVO[ac_id]
        volumes = np.round(rng.uniform(v_min, v_max, size=qtd), 1)

        blocos.append(pd.DataFrame({
            "ID": np.arange(item_seq, item_seq + qtd, dtype=np.int64),
            "nome": nomes,
            "categoriaID": cat_id,
            "acervoID": ac_id,
            "cubagem": volumes,
        }))
        item_seq += qtd

    return pd.concat(blocos, ignore_index=True)

# ==============================================================================
# 5. ETAPA 2: SIMULAÇÃO DAS VIAGENS (entregas)
# ==============================================================================
def peso_hora_dia_util(hora: int) -> float:
    if hora < 14:
        return 0.70 + (hora - 8) * (0.75 / 6.0)
    return 1.45 - (hora - 14) * (0.95 / 8.0)

def peso_hora_sabado(hora: int) -> float:
    if hora <= 10:
        return 1.35
    return 1.35 - (hora - 10) * (0.75 / 4.0)

def curva_aprendizado_lt(ts: pd.Timestamp) -> tuple[float, float]:
    if ts <= DT_PLATO_1_FIM:
        return 22.0, 0.0
    if ts >= DT_RAMPA_FIM:
        return 16.0, 1.0
    alpha = (ts - DT_RAMPA_INICIO) / (DT_RAMPA_FIM - DT_RAMPA_INICIO)
    return 22.0 - 6.0 * float(alpha), float(alpha)

def gerar_entregas(dados: dict) -> pd.DataFrame:
    locais = dados["locais"]
    dist_matrix = dados["dist_matrix"]
    off_diag = dist_matrix[dist_matrix > 0]
    dist_media = float(off_diag.mean())

    slots = []
    for dia in pd.date_range(DATA_INICIO, DATA_FIM, freq="D"):
        wd = dia.weekday()
        if wd == 6:
            continue
        semana_iso = (dia - DATA_INICIO).days // 7
        equipe_a_ids = [1, 2, 3, 4] if semana_iso % 2 == 0 else [5, 6, 7, 8]
        equipe_b_ids = [5, 6, 7, 8] if semana_iso % 2 == 0 else [1, 2, 3, 4]
        assis_a_ids = [1, 2, 3] if semana_iso % 2 == 0 else [4, 5, 6]
        assis_b_ids = [4, 5, 6] if semana_iso % 2 == 0 else [1, 2, 3]

        horas = range(8, 22) if wd < 5 else range(8, 14)
        for h in horas:
            if wd < 5 and h < 17:
                turno = "A"
                cond_pool, assis_pool = equipe_a_ids, assis_a_ids
                peso_h = peso_hora_dia_util(h)
            else:
                turno = "B"
                cond_pool, assis_pool = equipe_b_ids, assis_b_ids
                peso_h = peso_hora_dia_util(h) if wd < 5 else peso_hora_sabado(h)

            slots.append({
                "dt_hora": dia + pd.Timedelta(hours=h),
                "mes": dia.month,
                "turno": turno,
                "cond_pool": cond_pool,
                "assis_pool": assis_pool,
                "peso": peso_h,
            })

    slots_df = pd.DataFrame(slots)
    total_alvo = int(round(len(slots_df) * 4 * FATOR_ENTREGAS_HORA_CONDUTOR))
    pesos_norm = slots_df["peso"].to_numpy()
    pesos_norm = pesos_norm / pesos_norm.sum()
    contagens_slot = rng.multinomial(total_alvo, pesos_norm)

    probs_local_por_mes = {}
    for m in range(1, 13):
        p = locais["proporcao"].to_numpy().copy()
        for idx, row in locais.iterrows():
            ini_s = str(row["sazonalidade início"]).strip().lower()
            fim_s = str(row["sazonalidade fim"]).strip().lower()
            forca_s = str(row["sazonalidade força"]).strip().lower()
            if ini_s in MESES_PT and fim_s in MESES_PT and forca_s in FORCA_SAZONAL:
                if mes_no_intervalo(m, MESES_PT[ini_s], MESES_PT[fim_s]):
                    p[idx] *= FORCA_SAZONAL[forca_s]
        probs_local_por_mes[m] = p / p.sum()

    local_ids = locais["ID"].to_numpy()
    carrinhos_abertos = dados["carrinhos"].loc[dados["carrinhos"]["detalheID"] == 1, "ID"].to_numpy()
    carrinhos_van = dados["carrinhos"].loc[dados["carrinhos"]["detalheID"] == 2, "ID"].to_numpy()

    status_ids = dados["status"]["ID"].to_numpy()
    status_probs = dados["status"]["proporcao"].to_numpy()
    status_probs = status_probs / status_probs.sum()
    id_cancelada = int(
        dados["status"].loc[dados["status"]["status"].str.strip().str.lower() == "cancelada", "ID"].iloc[0]
    )
    id_nao_concluida = int(
        dados["status"].loc[dados["status"]["status"].str.strip().str.lower() == "não concluída", "ID"].iloc[0]
    )

    obs_ids = dados["observacoes"]["ID"].to_numpy()
    obs_probs = dados["observacoes"]["proporcao"].to_numpy()
    obs_probs = obs_probs / obs_probs.sum()

    registros = []
    ent_id = 1

    for slot_idx, n_ent in enumerate(contagens_slot):
        if n_ent == 0:
            continue
        slot = slots_df.iloc[slot_idx]
        m = int(slot["mes"])
        p_loc = probs_local_por_mes[m]
        mins_req = np.sort(rng.uniform(0, 60, size=n_ent))

        for k in range(n_ent):
            ts_req = slot["dt_hora"] + pd.Timedelta(minutes=float(mins_req[k]))
            coleta_id, entrega_id = rng.choice(local_ids, size=2, replace=False, p=p_loc)
            dist_m = dist_matrix[int(coleta_id), int(entrega_id)]

            if coleta_id == 20 or entrega_id == 20:
                usa_van = rng.random() < 0.85
            else:
                usa_van = rng.random() < 0.30
            carrinho_id = int(rng.choice(carrinhos_van if usa_van else carrinhos_abertos))

            cond_id = int(rng.choice(slot["cond_pool"]))
            assis_id = int(rng.choice(slot["assis_pool"]))
            status_id = int(rng.choice(status_ids, p=status_probs))

            if status_id == id_cancelada:
                registros.append({
                    "ID": ent_id,
                    "assistenteID": assis_id,
                    "condutorID": cond_id,
                    "carrinhoID": carrinho_id,
                    "coleta_localID": int(coleta_id),
                    "entrega_localID": int(entrega_id),
                    "horario_requisicao": ts_req.strftime("%Y-%m-%d %H:%M:%S"),
                    "inicio_conducao_coleta": None,
                    "inicio_coleta": None,
                    "fim_coleta": None,
                    "fim_conducao_entrega": None,
                    "fim_entrega": None,
                    "statusID": status_id,
                    "observacaoID": None,
                    "delta_carga_min": 0.0,
                    "delta_descarga_min": 0.0,
                })
                ent_id += 1
                continue

            tem_obs = (rng.random() < 0.85) if status_id == id_nao_concluida else (rng.random() < 0.12)
            obs_id = int(rng.choice(obs_ids, p=obs_probs)) if tem_obs else None

            espera_despacho = float(rng.gamma(shape=2.0, scale=1.0))
            ts_a = ts_req + pd.Timedelta(minutes=espera_despacho)

            lt_mediana_alvo, alpha = curva_aprendizado_lt(ts_req)
            w_etapas = (1.0 - alpha) * dados["prop_1"] + alpha * dados["prop_2"]
            w_etapas = w_etapas / w_etapas.sum()

            lt_base = float(rng.poisson(lam=lt_mediana_alvo + 0.33)) + rng.uniform(-0.4, 0.4)
            lt_base = max(6.0, lt_base)

            fator_dist = 0.70 + 0.30 * (dist_m / dist_media)
            fator_manuseio = 1.15 if usa_van else 0.92
            if obs_id == 10:
                fator_manuseio *= 1.35
            elif obs_id in (1, 4, 6, 7, 8):
                fator_dist *= 1.30

            ruido = rng.normal(loc=1.0, scale=0.10, size=4).clip(0.75, 1.30)
            d_ate_coleta = lt_base * w_etapas[0] * fator_dist * ruido[0]
            d_carga = lt_base * w_etapas[1] * fator_manuseio * ruido[1]
            d_ate_entrega = lt_base * w_etapas[2] * fator_dist * ruido[2]
            d_descarga = lt_base * w_etapas[3] * fator_manuseio * ruido[3]

            deltas_min = [d_ate_coleta, d_carga, d_ate_entrega, d_descarga]
            if not all(np.isfinite(x) and x >= 0 for x in deltas_min):
                base_fallback = max(6.0, float(lt_mediana_alvo)) if np.isfinite(lt_mediana_alvo) else 18.0
                d_ate_coleta, d_carga, d_ate_entrega, d_descarga = [
                    float(base_fallback * w) for w in w_etapas
                ]
            else:
                d_ate_coleta = float(d_ate_coleta)
                d_carga = float(d_carga)
                d_ate_entrega = float(d_ate_entrega)
                d_descarga = float(d_descarga)

            ts_b = ts_a + pd.Timedelta(minutes=d_ate_coleta)
            ts_c = ts_b + pd.Timedelta(minutes=d_carga)
            ts_d = ts_c + pd.Timedelta(minutes=d_ate_entrega)
            ts_e = ts_d + pd.Timedelta(minutes=d_descarga)

            registros.append({
                "ID": ent_id,
                "assistenteID": assis_id,
                "condutorID": cond_id,
                "carrinhoID": carrinho_id,
                "coleta_localID": int(coleta_id),
                "entrega_localID": int(entrega_id),
                "horario_requisicao": ts_req.strftime("%Y-%m-%d %H:%M:%S"),
                "inicio_conducao_coleta": ts_a.strftime("%Y-%m-%d %H:%M:%S"),
                "inicio_coleta": ts_b.strftime("%Y-%m-%d %H:%M:%S"),
                "fim_coleta": ts_c.strftime("%Y-%m-%d %H:%M:%S"),
                "fim_conducao_entrega": ts_d.strftime("%Y-%m-%d %H:%M:%S"),
                "fim_entrega": ts_e.strftime("%Y-%m-%d %H:%M:%S"),
                "statusID": status_id,
                "observacaoID": obs_id,
                "delta_carga_min": round(d_carga, 2),
                "delta_descarga_min": round(d_descarga, 2),
            })
            ent_id += 1

    return pd.DataFrame(registros)

# ==============================================================================
# 6. ETAPA 3: VINCULAÇÃO INTELIGENTE DE ITENS (itens_entregas)
# ==============================================================================
def gerar_itens_entregas(entregas: pd.DataFrame, dim_itens: pd.DataFrame, dados: dict) -> pd.DataFrame:
    itens_por_acervo = {}
    for ac_id, grp in dim_itens.groupby("acervoID"):
        itens_por_acervo[int(ac_id)] = (
            grp["ID"].to_numpy(),
            grp["cubagem"].to_numpy(),
        )

    carrinho_det = dict(zip(dados["carrinhos"]["ID"], dados["carrinhos"]["detalheID"]))
    det_cubagem = dict(zip(dados["carrinhos_detalhes"]["ID"], dados["carrinhos_detalhes"]["cubagem"]))
    id_cancelada = int(
        dados["status"].loc[dados["status"]["status"].str.strip().str.lower() == "cancelada", "ID"].iloc[0]
    )

    linhas_itens = []
    rel_id = 1

    for row in entregas.itertuples(index=False):
        if row.statusID == id_cancelada:
            continue

        det_id = carrinho_det[row.carrinhoID]
        cap_max = det_cubagem[det_id]

        if det_id == 2:
            acervo_escolhido = 2
        elif row.coleta_localID == 19:
            acervo_escolhido = 7
        elif row.coleta_localID == 21:
            acervo_escolhido = int(rng.choice([3, 4, 6, 8], p=[0.25, 0.35, 0.25, 0.15]))
        else:
            acervo_escolhido = int(rng.choice([1, 4, 5, 8, 9], p=[0.45, 0.20, 0.12, 0.08, 0.15]))

        tempo_manuseio = row.delta_carga_min + row.delta_descarga_min
        if row.observacaoID == 10:
            ocupacao_alvo = rng.uniform(0.85, 0.99)
        else:
            fator_t = np.clip(tempo_manuseio / 18.0, 0.20, 0.85)
            ocupacao_alvo = np.clip(rng.normal(loc=fator_t, scale=0.12), 0.15, 0.90)

        vol_alvo = cap_max * ocupacao_alvo
        ids_pool, vols_pool = itens_por_acervo[acervo_escolhido]

        n_cand = 40 if acervo_escolhido in (1, 2, 5) else 12
        idx_cands = rng.integers(0, len(ids_pool), size=n_cand)

        vol_acum = 0.0
        itens_selecionados = []
        for idx_c in idx_cands:
            v = float(vols_pool[idx_c])
            item_id = int(ids_pool[idx_c])
            if item_id in itens_selecionados:
                continue
            if vol_acum + v <= cap_max:
                itens_selecionados.append(item_id)
                vol_acum += v
                if vol_acum >= vol_alvo:
                    break

        if not itens_selecionados:
            validos = np.where(vols_pool <= cap_max)[0]
            escolhido = int(rng.choice(validos))
            itens_selecionados.append(int(ids_pool[escolhido]))

        for item_id in itens_selecionados:
            linhas_itens.append((rel_id, int(row.ID), item_id))
            rel_id += 1

    return pd.DataFrame(linhas_itens, columns=["ID", "entregaID", "itemID"])

# ==============================================================================
# 7. PERSISTÊNCIA EM SQLITE
# ==============================================================================
def salvar_sqlite(db_path: Path, dados: dict, dim_itens: pd.DataFrame, entregas: pd.DataFrame, itens_entregas: pd.DataFrame):
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.executescript("""
    PRAGMA journal_mode = OFF;
    PRAGMA synchronous = OFF;
    PRAGMA foreign_keys = ON;

    CREATE TABLE locais (
        ID INTEGER PRIMARY KEY,
        Local TEXT NOT NULL,
        lat REAL,
        long REAL
    );

    CREATE TABLE distancias (
        coleta_localID INTEGER NOT NULL REFERENCES locais(ID),
        entrega_localID INTEGER NOT NULL REFERENCES locais(ID),
        distancia_m REAL NOT NULL,
        PRIMARY KEY (coleta_localID, entrega_localID)
    );

    CREATE TABLE status (
        ID INTEGER PRIMARY KEY,
        status TEXT NOT NULL
    );

    CREATE TABLE condutores (
        ID INTEGER PRIMARY KEY,
        nome TEXT NOT NULL
    );

    CREATE TABLE assistentes (
        ID INTEGER PRIMARY KEY,
        nome TEXT NOT NULL
    );

    CREATE TABLE observacoes (
        ID INTEGER PRIMARY KEY,
        observacao TEXT NOT NULL
    );

    CREATE TABLE carrinhos_detalhes (
        ID INTEGER PRIMARY KEY,
        Modelo TEXT NOT NULL,
        cubagem REAL NOT NULL
    );

    CREATE TABLE carrinhos (
        ID INTEGER PRIMARY KEY,
        detalheID INTEGER NOT NULL REFERENCES carrinhos_detalhes(ID)
    );

    CREATE TABLE acervos (
        ID INTEGER PRIMARY KEY,
        acervo TEXT NOT NULL
    );

    CREATE TABLE categorias (
        ID INTEGER PRIMARY KEY,
        categoria TEXT NOT NULL,
        acervoID INTEGER NOT NULL REFERENCES acervos(ID)
    );

    CREATE TABLE itens (
        ID INTEGER PRIMARY KEY,
        nome TEXT NOT NULL,
        categoriaID INTEGER NOT NULL REFERENCES categorias(ID),
        cubagem REAL
    );

    CREATE TABLE entregas (
        ID INTEGER PRIMARY KEY,
        assistenteID INTEGER NOT NULL REFERENCES assistentes(ID),
        condutorID INTEGER NOT NULL REFERENCES condutores(ID),
        carrinhoID INTEGER NOT NULL REFERENCES carrinhos(ID),
        coleta_localID INTEGER NOT NULL REFERENCES locais(ID),
        entrega_localID INTEGER NOT NULL REFERENCES locais(ID),
        horario_requisicao TEXT NOT NULL,
        inicio_conducao_coleta TEXT,
        inicio_coleta TEXT,
        fim_coleta TEXT,
        fim_conducao_entrega TEXT,
        fim_entrega TEXT,
        statusID INTEGER NOT NULL REFERENCES status(ID),
        observacaoID INTEGER REFERENCES observacoes(ID)
    );

    CREATE TABLE itens_entregas (
        ID INTEGER PRIMARY KEY,
        entregaID INTEGER NOT NULL REFERENCES entregas(ID),
        itemID INTEGER NOT NULL REFERENCES itens(ID)
    );
    """)

    dados["locais"][["ID", "Local", "lat", "long"]].to_sql("locais", conn, if_exists="append", index=False)
    dados["distancias"].to_sql("distancias", conn, if_exists="append", index=False)
    dados["status"][["ID", "status"]].to_sql("status", conn, if_exists="append", index=False)
    dados["condutores"][["ID", "nome"]].to_sql("condutores", conn, if_exists="append", index=False)
    dados["assistentes"][["ID", "nome"]].to_sql("assistentes", conn, if_exists="append", index=False)

    obs_ins = dados["observacoes"][["ID", "observação"]].copy()
    obs_ins.columns = ["ID", "observacao"]
    obs_ins.to_sql("observacoes", conn, if_exists="append", index=False)

    dados["carrinhos_detalhes"][["ID", "Modelo", "cubagem"]].to_sql("carrinhos_detalhes", conn, if_exists="append", index=False)
    dados["carrinhos"][["ID", "detalheID"]].to_sql("carrinhos", conn, if_exists="append", index=False)

    dados["acervos_dim"][["ID", "acervo"]].to_sql("acervos", conn, if_exists="append", index=False)
    dados["categorias_dim"][["ID", "categoria", "acervoID"]].to_sql("categorias", conn, if_exists="append", index=False)

    dim_itens[["ID", "nome", "categoriaID", "cubagem"]].to_sql(
        "itens", conn, if_exists="append", index=False, chunksize=50_000
    )

    colunas_entregas = [
        "ID", "assistenteID", "condutorID", "carrinhoID",
        "coleta_localID", "entrega_localID", "horario_requisicao",
        "inicio_conducao_coleta", "inicio_coleta", "fim_coleta",
        "fim_conducao_entrega", "fim_entrega", "statusID", "observacaoID",
    ]
    entregas[colunas_entregas].to_sql("entregas", conn, if_exists="append", index=False, chunksize=25_000)

    itens_entregas.to_sql("itens_entregas", conn, if_exists="append", index=False, chunksize=50_000)

    cur.executescript("""
    CREATE INDEX idx_entregas_req ON entregas(horario_requisicao);
    CREATE INDEX idx_entregas_status ON entregas(statusID);
    CREATE INDEX idx_entregas_locais ON entregas(coleta_localID, entrega_localID);
    CREATE INDEX idx_itens_entrega ON itens_entregas(entregaID);
    CREATE INDEX idx_itens_item ON itens_entregas(itemID);
    """)
    conn.commit()
    conn.close()

# ==============================================================================
# 8. EXECUÇÃO PRINCIPAL
# ==============================================================================
if __name__ == "__main__":
    print("1/4 Lendo planilha...")
    dados = carregar_planilha(XLSX_PATH)

    print("2/4 Gerando catálogo de 620.200 itens...")
    dim_itens = gerar_itens(dados)

    print("3/4 Simulando viagens de transporte (2020-2021)...")
    entregas = gerar_entregas(dados)

    print("4/4 Vinculando itens às entregas e gravando SQLite...")
    itens_entregas = gerar_itens_entregas(entregas, dim_itens, dados)
    salvar_sqlite(DB_PATH, dados, dim_itens, entregas, itens_entregas)

    print("\nConcluído!")
    print(f" - SQLite:  {DB_PATH.resolve()}")
    print(f" - Distâncias pares: {len(dados['distancias']):,}")
    print(f" - Itens gerados:    {len(dim_itens):,}")
    print(f" - Entregas geradas: {len(entregas):,}")
    print(f" - Itens vinculados: {len(itens_entregas):,}")
