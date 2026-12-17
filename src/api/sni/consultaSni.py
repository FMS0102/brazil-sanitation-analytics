from pathlib import Path
import pandas as pd
import basedosdados as bd

# Aponta direto para a pasta src/api/sni/
BASE_DIR = Path(__file__).resolve().parent

SQL_FILE = BASE_DIR / "sql" / "relatorio_saneamento.sql"
OUTPUT_DIR = BASE_DIR / "data" / "database"
RAW_FILE = OUTPUT_DIR / "relatorio-saneamento-raw.parquet"
EXCEL_FILE = OUTPUT_DIR / "relatorio-saneamento.xlsx"

# Garante que data/database exista antes de salvar
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Lê a query do arquivo .sql
query = SQL_FILE.read_text(encoding="utf-8")

# Executa no BigQuery apenas se o arquivo ainda não existir localmente
if not RAW_FILE.exists():
    billing_id = "relatorio-saneamento"
    df = bd.read_sql(query=query, billing_project_id=billing_id)
    df.to_parquet(RAW_FILE, index=False)
else:
    df = pd.read_parquet(RAW_FILE)

# exporta para excel
with pd.ExcelWriter(EXCEL_FILE, engine="openpyxl") as writer:
    df.to_excel(writer, sheet_name="Dados_SNIS", index=False)
    ws = writer.sheets["Dados_SNIS"]
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

print(f"Concluído! {len(df):,} linhas salvas em {EXCEL_FILE}")