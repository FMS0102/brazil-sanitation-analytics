import pandas as pd
import numpy as np
import requests
from pathlib import Path

# ==========================================
# 1. CONFIGURAÇÃO DE CAMINHOS (sua estrutura)
# ==========================================
SRC_DIR = Path(__file__).resolve().parent
RAW_PARQUET = SRC_DIR / "api" / "sni" / "data" / "database" / "relatorio-saneamento-raw.parquet"
RAW_EXCEL = SRC_DIR / "api" / "sni" / "data" / "database" / "relatorio-saneamento.xlsx"

OUTPUT_DIR = SRC_DIR / "api" / "sni" / "data" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def fetch_ibge_municipios() -> pd.DataFrame:
    """Consome a API pública do IBGE para adicionar região e microrregião."""
    print("Buscando metadados dos municípios na API do IBGE...")
    url = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    dados = resp.json()

    registros = []
    for item in dados:
        microrregiao = item.get("microrregiao") or {}
        mesorregiao = microrregiao.get("mesorregiao") or {}
        uf = mesorregiao.get("UF") or {}
        regiao = uf.get("regiao") or {}

        registros.append({
            "id_municipio": str(item["id"]),
            "nome_municipio": item["nome"],
            "sigla_uf": uf.get("sigla"),
            "nome_estado": uf.get("nome"),
            "nome_regiao": regiao.get("nome"),
            "microrregiao": microrregiao.get("nome"),
        })
    return pd.DataFrame(registros)


def load_snis(ano_inicio: int = 2014) -> pd.DataFrame:
    """Carrega o arquivo gerado pelo consultaSni.py (prefere Parquet por velocidade)."""
    if RAW_PARQUET.exists():
        print(f"Lendo Parquet: {RAW_PARQUET}")
        df = pd.read_parquet(RAW_PARQUET)
    elif RAW_EXCEL.exists():
        print(f"Lendo Excel: {RAW_EXCEL}")
        df = pd.read_excel(RAW_EXCEL, dtype={"id_municipio": str})
    else:
        raise FileNotFoundError(
            f"Nenhum arquivo encontrado em {RAW_PARQUET} ou {RAW_EXCEL}"
        )

    df["id_municipio"] = df["id_municipio"].astype(str)
    df = df[df["ano"] >= ano_inicio].copy()
    return df


def apply_business_intelligence(df: pd.DataFrame) -> pd.DataFrame:
    """Aplica regras de negócio do setor de saneamento e gera os insights."""
    print("Calculando indicadores avançados e auditoria de dados...")

    # Garantir tipos numéricos
    cols_texto = ["ano", "id_municipio", "id_municipio_nome", "sigla_uf", "sigla_uf_nome"]
    num_cols = [c for c in df.columns if c not in cols_texto]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    # 1. Custo Invisível da Perda (R$ / ano)
    # Volume perdido = produzido - consumido (no SNIS geralmente em 1.000 m³)
    vol_prod = df["volume_agua_produzido"].replace(0, np.nan)
    df["volume_perdido_1000m3"] = (df["volume_agua_produzido"] - df["volume_agua_consumido"]).clip(lower=0)
    
    # Despesa de exploração por 1.000 m³ produzido (mesma unidade do volume)
    df["custo_exploracao_1000m3"] = df["despesa_exploracao"] / vol_prod
    df["custo_invisivel_perda_rs"] = df["volume_perdido_1000m3"] * df["custo_exploracao_1000m3"]

    # 2. Diagnóstico: Perda Física (Vazamento) vs. Perda Comercial (Medição/Fraude)
    condicoes = [
        df["indice_perda_distribuicao_agua"].isna(),
        (df["indice_perda_distribuicao_agua"] > 40) & (df["indice_hidrometracao"] < 80),
        (df["indice_perda_distribuicao_agua"] > 40) & (df["indice_hidrometracao"] >= 80),
        (df["indice_perda_distribuicao_agua"] <= 25),
    ]
    rotulos = [
        "Sem Informação",
        "Crítico - Comercial/Medição (Troca de Hidrômetros)",
        "Crítico - Física/Rede (Vazamentos e Pressão)",
        "Referência de Eficiência",
    ]
    df["diagnostico_perda"] = np.select(condicoes, rotulos, default="Em Atenção (Misto)")

    # 3. Cobertura Urbana (%) e Tratamento de Esgoto (%)
    pop_urb = df["populacao_urbana"].replace(0, np.nan)
    df["cobertura_agua_pct"] = (df["populacao_urbana_atendida_agua"] / pop_urb * 100).clip(upper=100)
    df["cobertura_esgoto_pct"] = (df["populacao_urbana_atendida_esgoto"] / pop_urb * 100).clip(upper=100)

    vol_esg_col = df["volume_esgoto_coletado"].replace(0, np.nan)
    df["indice_tratamento_esgoto_pct"] = (df["volume_esgoto_tratado"] / vol_esg_col * 100).clip(upper=100)

    # 4. Densidade de Rede (ligações ativas por km de rede)
    rede_agua = df["extensao_rede_agua"].replace(0, np.nan)
    df["densidade_ligacoes_km"] = df["quantidade_ligacao_ativa_agua"] / rede_agua

    # 5. Auditoria de Confiabilidade do Dado (Score A, B, C, D)
    campos_chave = [
        "indice_perda_distribuicao_agua",
        "populacao_urbana_atendida_agua",
        "populacao_urbana_atendida_esgoto",
        "despesa_total_servico",
    ]
    df["qtd_campos_preenchidos"] = df[campos_chave].notna().sum(axis=1)
    total_campos = len(campos_chave)

    inconsistente = (df["populacao_urbana_atendida_agua"] > df["populacao_urbana"] * 1.15).fillna(False).astype(bool)
    cond_score = [
        inconsistente,
        df["qtd_campos_preenchidos"] == total_campos,
        df["qtd_campos_preenchidos"] >= (total_campos - 1),
    ]
    
    notas = ["D - Inconsistente", "A - Alta Confiabilidade", "B - Média Confiabilidade"]
    df["score_confiabilidade"] = np.select(cond_score, notas, default="C - Baixa Confiabilidade")

    return df


def main():
    df_ibge = fetch_ibge_municipios()
    df_snis = load_snis(ano_inicio=2014)
    df_fato = apply_business_intelligence(df_snis)

    # Remove nomes redundantes da tabela fato (ficam na dim_municipio para um Star Schema limpo)
    cols_drop_fato = [c for c in ["id_municipio_nome", "sigla_uf", "sigla_uf_nome"] if c in df_fato.columns]
    df_fato_clean = df_fato.drop(columns=cols_drop_fato)

    # Dimensão Município (apenas os municípios presentes no SNIS)
    municipios_validos = df_fato_clean["id_municipio"].dropna().unique()
    dim_municipio = df_ibge[df_ibge["id_municipio"].isin(municipios_validos)].copy()

    # Dimensão Calendário (Anual)
    anos = sorted(df_fato_clean["ano"].dropna().unique())
    dim_calendario = pd.DataFrame({
        "ano": anos,
        "meta_agua_marco_legal": 99.0,
        "meta_esgoto_marco_legal": 90.0,
    })

    # Exporta em CSV (pronto para importar no Power BI)
    df_fato_clean.to_csv(OUTPUT_DIR / "fato_saneamento.csv", index=False, encoding="utf-8")
    dim_municipio.to_csv(OUTPUT_DIR / "dim_municipio.csv", index=False, encoding="utf-8")
    dim_calendario.to_csv(OUTPUT_DIR / "dim_calendario.csv", index=False, encoding="utf-8")
    
    #Export em parquet
    df_fato_clean.to_parquet(OUTPUT_DIR / "fato_saneamento.parquet", index=False)
    dim_municipio.to_parquet(OUTPUT_DIR / "dim_municipio.parquet", index=False)
    dim_calendario.to_parquet(OUTPUT_DIR / "dim_calendario.parquet", index=False)

    print("Concluído! Tabelas prontas para o Power BI em:", OUTPUT_DIR)
    print(f" - fato_saneamento.csv ({len(df_fato_clean):,} linhas)")
    print(f" - dim_municipio.csv ({len(dim_municipio):,} municípios)")
    print(f" - dim_calendario.csv ({len(dim_calendario)} anos)")


if __name__ == "__main__":
    main()