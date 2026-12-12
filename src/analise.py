"""Análise de inflação, juros e câmbio no Brasil desde 2000, com pandas e matplotlib.

Lê data/raw/*.csv (gerados por coleta.py) e produz:
  resultados/indicadores_mensais.csv   a tabela mensal com todos os indicadores calculados
  resultados/resumo.json               os números principais
  figuras/*.png                        os gráficos
  README.md                            a seção de resultados, entre os marcadores
"""
import json
import os
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw")
FIG = os.path.join(BASE, "figuras")
RES = os.path.join(BASE, "resultados")

AZUL, LARANJA, VERDE_AGUA = "#257de0", "#f47230", "#00b894"
TEXTO, TEXTO2, CINZA = "#191919", "#666666", "#9a9a9a"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
FONTE = "Fonte: Banco Central do Brasil, SGS (séries 433, 4390, 3698 e 13521). Cálculos próprios."

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 160, "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#b0b0b0",
    "axes.labelcolor": TEXTO2, "xtick.color": TEXTO2, "ytick.color": TEXTO2,
    "axes.grid": True, "grid.color": "#e8e8e8", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "lines.linewidth": 2, "figure.facecolor": "white", "axes.facecolor": "white",
})


# ------------------------------------------------------------------ utilidades
def br(x, casas=1):
    """Número no formato brasileiro: 1.234,5"""
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def mes_ano(ts):
    return f"{MESES[ts.month - 1]}/{ts.year}"


def carregar(nome):
    s = pd.read_csv(os.path.join(RAW, f"{nome}.csv"), parse_dates=["data"]).set_index("data")["valor"]
    return pd.to_numeric(s, errors="coerce")


def acumulado_12m(taxa_mensal):
    """Junta 12 taxas mensais (%) em uma taxa de 12 meses (%), por juros compostos."""
    return (np.exp(np.log1p(taxa_mensal / 100).rolling(12).sum()) - 1) * 100


def cabecalho(fig, titulo, subtitulo):
    fig.text(0.012, 0.975, titulo, fontsize=13.5, weight="bold", color=TEXTO, va="top")
    fig.text(0.012, 0.905, subtitulo, fontsize=10, color=TEXTO2, va="top")
    fig.text(0.012, 0.015, FONTE, fontsize=8, color=CINZA)


def anos_no_eixo(ax, inicio, fim):
    """Marca os anos de 4 em 4 só até o último dado (a sobra à direita é para os rótulos)."""
    anos = list(range(inicio.year, fim.year + 1, 4))
    ax.set_xticks([pd.Timestamp(year=a, month=1, day=1) for a in anos], [str(a) for a in anos])


def salvar(fig, nome):
    os.makedirs(FIG, exist_ok=True)
    fig.savefig(os.path.join(FIG, nome), bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)


# -------------------------------------------------------------------- dados
def montar():
    df = pd.concat({"ipca": carregar("ipca"), "selic": carregar("selic"), "dolar": carregar("dolar")}, axis=1)
    df = df.sort_index()
    mes_atual = pd.Timestamp.today().normalize().replace(day=1)
    df = df[df.index < mes_atual].dropna()          # só meses fechados e com as três séries

    meta = carregar("meta")
    meta.index = meta.index.year

    df["ipca_12m"] = acumulado_12m(df["ipca"])
    df["selic_12m"] = acumulado_12m(df["selic"])
    df["juro_real_12m"] = ((1 + df["selic_12m"] / 100) / (1 + df["ipca_12m"] / 100) - 1) * 100
    df["dolar_var_12m"] = df["dolar"].pct_change(12) * 100
    df["meta_do_ano"] = df.index.year.map(meta.to_dict())
    return df, meta


# ------------------------------------------------------------------ análise
def analisar(df, meta):
    r = {"inicio": mes_ano(df.index[0]), "fim": mes_ano(df.index[-1])}

    # 1. inflação acumulada: quanto R$ 100 do começo da série precisam virar hoje
    fator = float(np.prod(1 + df["ipca"] / 100))
    r["ipca_acumulado_pct"] = (fator - 1) * 100
    r["r100_hoje"] = 100 * fator

    # 2. pico e vale da inflação em 12 meses
    ipca12 = df["ipca_12m"].dropna()
    r["ipca_12m_atual"] = float(ipca12.iloc[-1])
    r["ipca_12m_pico"], r["ipca_12m_pico_mes"] = float(ipca12.max()), mes_ano(ipca12.idxmax())
    r["ipca_12m_vale"], r["ipca_12m_vale_mes"] = float(ipca12.min()), mes_ano(ipca12.idxmin())

    # 3. inflação do ano (dezembro) contra o centro da meta
    dez = df.loc[df.index.month == 12, "ipca_12m"]
    dez.index = dez.index.year
    anos = pd.DataFrame({"ipca": dez, "meta": meta}).dropna()
    anos["diferenca"] = anos["ipca"] - anos["meta"]
    r["anos_comparados"] = int(len(anos))
    r["anos_acima_da_meta"] = int((anos["diferenca"] > 0).sum())
    r["primeiro_ano"], r["ultimo_ano"] = int(anos.index.min()), int(anos.index.max())
    pior = anos["diferenca"].idxmax()
    r["pior_ano"], r["pior_ano_ipca"], r["pior_ano_meta"] = int(pior), float(anos.loc[pior, "ipca"]), float(anos.loc[pior, "meta"])

    # 4. juro real: a Selic descontada a inflação
    jr = df["juro_real_12m"].dropna()
    r["juro_real_atual"] = float(jr.iloc[-1])
    r["juro_real_medio"] = float(jr.mean())
    r["juro_real_max"], r["juro_real_max_mes"] = float(jr.max()), mes_ano(jr.idxmax())
    negativo = jr < 0
    blocos = (negativo != negativo.shift()).cumsum()
    periodos = [(g.index[0], g.index[-1], len(g)) for _, g in jr[negativo].groupby(blocos[negativo])]
    r["meses_juro_real_negativo"] = int(negativo.sum())
    r["periodos_juro_real_negativo"] = [f"{mes_ano(a)} a {mes_ano(b)} ({n} meses)" for a, b, n in periodos]
    decadas = jr.groupby((jr.index.year // 10) * 10).mean()
    r["juro_real_por_decada"] = {f"{d}s": round(float(v), 2) for d, v in decadas.items()}

    # 5. repasse cambial: a alta do dólar de k meses atrás acompanha a inflação de hoje?
    correl = pd.Series({k: df["ipca_12m"].corr(df["dolar_var_12m"].shift(k)) for k in range(13)})
    r["correlacao_por_defasagem"] = {int(k): round(float(v), 3) for k, v in correl.items()}
    r["melhor_defasagem_meses"] = int(correl.idxmax())
    r["melhor_correlacao"] = float(correl.max())
    r["correlacao_sem_defasagem"] = float(correl.loc[0])

    # 6. dólar
    r["dolar_inicio"], r["dolar_fim"] = float(df["dolar"].iloc[0]), float(df["dolar"].iloc[-1])
    r["selic_12m_atual"] = float(df["selic_12m"].iloc[-1])
    return r, anos, correl


# ---------------------------------------------------------------- gráficos
def grafico_meta(df, r):
    fig, ax = plt.subplots(figsize=(10, 4.8))
    fig.subplots_adjust(top=0.80, bottom=0.12)
    ax.plot(df.index, df["meta_do_ano"], color=CINZA, linewidth=1.6, linestyle="--", drawstyle="steps-post")
    ax.plot(df.index, df["ipca_12m"], color=AZUL)
    ax.fill_between(df.index, df["meta_do_ano"], df["ipca_12m"], where=df["ipca_12m"] > df["meta_do_ano"],
                    color=AZUL, alpha=0.12, linewidth=0, interpolate=True)
    fim = df.index[-1]
    ax.annotate(f"IPCA 12 meses: {br(r['ipca_12m_atual'])}%", (fim, df["ipca_12m"].iloc[-1]),
                xytext=(6, 0), textcoords="offset points", va="center", fontsize=9, color=TEXTO)
    ax.annotate("centro da meta", (fim, df["meta_do_ano"].iloc[-1]), xytext=(6, -10),
                textcoords="offset points", va="center", fontsize=9, color=TEXTO2)
    pico = df["ipca_12m"].idxmax()
    ax.annotate(f"pico: {br(r['ipca_12m_pico'])}% ({r['ipca_12m_pico_mes']})", (pico, df["ipca_12m"].max()),
                xytext=(10, -2), textcoords="offset points", fontsize=9, color=TEXTO)
    ax.set_ylabel("% em 12 meses")
    ax.set_xlim(df.index[0], fim + pd.DateOffset(months=40))
    anos_no_eixo(ax, df.index[0], fim)
    ax.set_ylim(bottom=0)
    cabecalho(fig, f"A inflação fechou o ano acima do centro da meta em {r['anos_acima_da_meta']} de {r['anos_comparados']} anos",
              f"IPCA acumulado em 12 meses e centro da meta de inflação, {r['inicio']} a {r['fim']}")
    salvar(fig, "1_inflacao_vs_meta.png")


def grafico_juros(df, r):
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.6), sharex=True, gridspec_kw={"height_ratios": [1.35, 1]})
    fig.subplots_adjust(top=0.85, bottom=0.09, hspace=0.18)
    a1.plot(df.index, df["selic_12m"], color=AZUL)
    a1.plot(df.index, df["ipca_12m"], color=LARANJA)
    fim = df.index[-1]
    a1.annotate("Selic", (fim, df["selic_12m"].iloc[-1]), xytext=(6, 0), textcoords="offset points",
                va="center", fontsize=9.5, color=TEXTO)
    a1.annotate("IPCA", (fim, df["ipca_12m"].iloc[-1]), xytext=(6, 0), textcoords="offset points",
                va="center", fontsize=9.5, color=TEXTO)
    a1.set_ylabel("% em 12 meses")
    a1.set_ylim(bottom=0)
    jr = df["juro_real_12m"]
    a2.fill_between(df.index, 0, jr, where=jr >= 0, color=AZUL, alpha=0.75, linewidth=0, interpolate=True)
    a2.fill_between(df.index, 0, jr, where=jr < 0, color=LARANJA, alpha=0.9, linewidth=0, interpolate=True)
    a2.axhline(0, color="#7a7a7a", linewidth=0.8)
    a2.set_ylabel("juro real, % em 12 meses")
    a2.annotate(f"hoje: {br(r['juro_real_atual'])}%", (fim, jr.iloc[-1]), xytext=(6, 0),
                textcoords="offset points", va="center", fontsize=9, color=TEXTO)
    a2.set_xlim(df.index[0], fim + pd.DateOffset(months=30))
    anos_no_eixo(a2, df.index[0], fim)
    cabecalho(fig, f"O juro real ficou negativo em {r['meses_juro_real_negativo']} meses; hoje está em {br(r['juro_real_atual'])}% ao ano",
              "Em cima: Selic e IPCA acumulados em 12 meses. Embaixo: juro real (Selic descontada a inflação).")
    salvar(fig, "2_juros_e_inflacao.png")


def grafico_cambio(correl, r):
    fig, ax = plt.subplots(figsize=(10, 4.4))
    fig.subplots_adjust(top=0.78, bottom=0.16)
    cores = [AZUL if k == r["melhor_defasagem_meses"] else "#c9c9c9" for k in correl.index]
    ax.bar(correl.index, correl.values, color=cores, width=0.62)
    for k, v in correl.items():
        if k in (0, r["melhor_defasagem_meses"]):
            ax.annotate(br(v, 2), (k, v), xytext=(0, 4), textcoords="offset points", ha="center", fontsize=9, color=TEXTO)
    ax.axhline(0, color="#7a7a7a", linewidth=0.8)
    ax.set_xticks(list(correl.index))
    ax.set_xlabel("meses de defasagem do dólar")
    ax.set_ylabel("correlação com o IPCA 12 meses")
    ax.grid(axis="x", visible=False)
    cabecalho(fig, f"A alta do dólar de {r['melhor_defasagem_meses']} meses atrás é a que mais acompanha a inflação de hoje",
              "Correlação entre o IPCA em 12 meses e a variação do dólar em 12 meses, deslocada de 0 a 12 meses")
    salvar(fig, "3_repasse_cambial.png")


def grafico_calor(df):
    tabela = df.assign(ano=df.index.year, mes=df.index.month).pivot(index="ano", columns="mes", values="ipca")
    fig, ax = plt.subplots(figsize=(10, 8.6))
    fig.subplots_adjust(top=0.86, bottom=0.07)
    # o cinza neutro fica exatamente no zero (meio da escala); laranja = deflação, azul = inflação
    mapa = LinearSegmentedColormap.from_list(
        "ipca", [(0, LARANJA), (0.5, "#f2f2f2"), (0.62, "#9cc3ef"), (0.82, AZUL), (1, "#0f3f7a")])
    vmin = min(float(np.nanmin(tabela.values)), -0.1)
    norma = TwoSlopeNorm(vmin=vmin, vcenter=0, vmax=float(np.nanmax(tabela.values)))
    img = ax.imshow(tabela.values, cmap=mapa, norm=norma, aspect="auto")
    ax.set_xticks(range(12), MESES)
    ax.set_yticks(range(len(tabela.index)), tabela.index)
    ax.tick_params(length=0)
    ax.grid(False)
    for lado in ax.spines.values():
        lado.set_visible(False)
    barra = fig.colorbar(img, ax=ax, shrink=0.6, pad=0.02)
    barra.set_label("IPCA no mês (%)", color=TEXTO2)
    barra.outline.set_visible(False)
    maior = tabela.stack().idxmax()
    cabecalho(fig, f"O mês de maior inflação foi {MESES[maior[1] - 1]}/{maior[0]}: {br(tabela.stack().max(), 2)}%",
              "IPCA de cada mês. Laranja: deflação (os preços caíram). Azul mais escuro: mais inflação.")
    salvar(fig, "4_ipca_mes_a_mes.png")


# ------------------------------------------------------------------- saída
def escrever_readme(r):
    periodos = "; ".join(r["periodos_juro_real_negativo"]) or "nenhum"
    texto = f"""<!-- resultados -->
_Dados de {r['inicio']} a {r['fim']}. Esta seção é escrita pelo `src/analise.py` a cada atualização._

- **Inflação acumulada:** desde {r['inicio']}, o IPCA somou **{br(r['ipca_acumulado_pct'])}%**. O que custava R$ 100,00 passou a custar cerca de **R$ {br(r['r100_hoje'], 2)}**.
- **Inflação em 12 meses:** hoje em **{br(r['ipca_12m_atual'])}%**. O pico foi {br(r['ipca_12m_pico'])}% ({r['ipca_12m_pico_mes']}) e o vale, {br(r['ipca_12m_vale'])}% ({r['ipca_12m_vale_mes']}).
- **Meta de inflação:** o IPCA fechou o ano acima do centro da meta em **{r['anos_acima_da_meta']} de {r['anos_comparados']} anos** ({r['primeiro_ano']} a {r['ultimo_ano']}). A maior distância foi em {r['pior_ano']}: {br(r['pior_ano_ipca'])}% contra uma meta de {br(r['pior_ano_meta'])}%.
- **Juro real:** a Selic descontada a inflação está em **{br(r['juro_real_atual'])}%** em 12 meses (média do período: {br(r['juro_real_medio'])}%). Ficou negativo em {r['meses_juro_real_negativo']} meses: {periodos}.
- **Dólar e inflação:** a correlação entre a alta do dólar e o IPCA é {br(r['correlacao_sem_defasagem'], 2)} no mesmo mês e chega a **{br(r['melhor_correlacao'], 2)} com {r['melhor_defasagem_meses']} meses de defasagem**. O dólar (média mensal) foi de R$ {br(r['dolar_inicio'], 2)} para R$ {br(r['dolar_fim'], 2)}.
<!-- /resultados -->"""
    caminho = os.path.join(BASE, "README.md")
    with open(caminho, encoding="utf-8") as f:
        readme = f.read()
    readme = re.sub(r"<!-- resultados -->.*?<!-- /resultados -->", lambda _: texto, readme, flags=re.S)
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.write(readme)


def main():
    df, meta = montar()
    r, anos, correl = analisar(df, meta)
    os.makedirs(RES, exist_ok=True)
    df.round(4).to_csv(os.path.join(RES, "indicadores_mensais.csv"), index_label="mes")
    anos.round(2).to_csv(os.path.join(RES, "inflacao_anual_vs_meta.csv"), index_label="ano")
    with open(os.path.join(RES, "resumo.json"), "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=2)
    grafico_meta(df, r)
    grafico_juros(df, r)
    grafico_cambio(correl, r)
    grafico_calor(df)
    escrever_readme(r)
    print(json.dumps(r, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
