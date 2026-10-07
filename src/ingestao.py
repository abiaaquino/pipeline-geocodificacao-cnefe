import duckdb
import os

def converter_cnefe():
    arquivo_parquet = 'data/processed/cnefe_ba.parquet'
    
    if not os.path.exists(arquivo_parquet):
        # o all_varchar=true preserva os zeros a esquerda em CEPs e códigos
        duckdb.sql(f"""
            COPY (
                SELECT * 
                FROM read_csv('data/raw/29_BA/29_BA.csv', delim=';', all_varchar=true)
            ) 
            TO '{arquivo_parquet}' (FORMAT PARQUET)
        """)
        print("conversão concluída")
    else:
        print("arquivo parquet já existe")

if __name__ == "__main__":
    converter_cnefe()