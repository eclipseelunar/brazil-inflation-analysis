"""Baixa as séries do Banco Central (API pública do SGS) e grava em data/raw/.

Séries usadas:
  433    IPCA, variação mensal (%)
  4390   Selic acumulada no mês (%)
  3698   Dólar (venda), média mensal (R$ por US$)
  13521  Meta de inflação do ano (%)

Se a API não responder, os CSVs que já estão no repositório continuam valendo
e a análise roda com eles (o script avisa e não apaga nada).
"""
import csv
import json
import os
import time
import urllib.request
from datetime import date, datetime

SERIES = {"ipca": 433, "selic": 4390, "dolar": 3698, "meta": 13521}
URL = ("https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
       "?formato=json&dataInicial=01/01/2000&dataFinal={fim}")
PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")


def baixar(codigo, tentativas=4):
    url = URL.format(codigo=codigo, fim=date.today().strftime("%d/%m/%Y"))
    for n in range(1, tentativas + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "brazil-inflation-analysis",
                                                       "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                dados = json.load(r)
            if not dados:
                raise ValueError("resposta vazia")
            return dados
        except Exception as erro:  # noqa: BLE001 - qualquer falha de rede vira nova tentativa
            print(f"  série {codigo}: tentativa {n} falhou ({erro})")
            time.sleep(5 * n)
    return None


def main():
    os.makedirs(PASTA, exist_ok=True)
    for nome, codigo in SERIES.items():
        dados = baixar(codigo)
        if dados is None:
            print(f"AVISO: {nome} não foi atualizada; fica o arquivo anterior")
            continue
        with open(os.path.join(PASTA, f"{nome}.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["data", "valor"])
            for linha in dados:
                dia = datetime.strptime(linha["data"], "%d/%m/%Y").date()
                w.writerow([dia.isoformat(), linha["valor"]])
        print(f"{nome}: {len(dados)} registros, de {dados[0]['data']} a {dados[-1]['data']}")


if __name__ == "__main__":
    main()
