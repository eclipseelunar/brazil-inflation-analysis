# Inflação, juros e câmbio no Brasil (2000 até hoje)

Análise de dados públicos do **Banco Central** com **Python (pandas e matplotlib)**. O projeto responde a quatro perguntas:

1. Quanto os preços subiram desde 2000, e quantas vezes a inflação passou da meta?
2. O juro básico (Selic) ganha da inflação? Quando o **juro real** ficou negativo?
3. A alta do dólar aparece na inflação? **Com quantos meses de atraso?**
4. Quais meses tiveram mais inflação, e quando houve deflação?

Os dados são atualizados sozinhos: todo dia 15, o GitHub Actions busca as séries novas na API do Banco Central, refaz os cálculos e os gráficos e reescreve a seção de resultados abaixo.

## Principais resultados

<!-- resultados -->
_Dados de jan/2000 a nov/2026. Esta seção é escrita pelo `src/analise.py` a cada atualização._

- **Inflação acumulada:** desde jan/2000, o IPCA somou **386,9%**. O que custava R$ 100,00 passou a custar cerca de **R$ 486,88**.
- **Inflação em 12 meses:** hoje em **4,8%**. O pico foi 17,2% (mai/2003) e o vale, 1,9% (mai/2020).
- **Meta de inflação:** o IPCA fechou o ano acima do centro da meta em **20 de 26 anos** (2000 a 2025). A maior distância foi em 2002: 12,5% contra uma meta de 3,5%.
- **Juro real:** a Selic descontada a inflação está em **8,9%** em 12 meses (média do período: 5,7%). Ficou negativo em 22 meses: out/2020 a jul/2022 (22 meses).
- **Dólar e inflação:** a correlação entre a alta do dólar e o IPCA é 0,21 no mesmo mês e chega a **0,44 com 7 meses de defasagem**. O dólar (média mensal) foi de R$ 1,80 para R$ 5,66.
<!-- /resultados -->

## Gráficos

![Inflação em 12 meses contra o centro da meta](figuras/1_inflacao_vs_meta.png)

![Selic, IPCA e juro real](figuras/2_juros_e_inflacao.png)

![Correlação entre a alta do dólar e a inflação, por defasagem](figuras/3_repasse_cambial.png)

![IPCA de cada mês desde 2000](figuras/4_ipca_mes_a_mes.png)

## Os conceitos, em uma linha cada

| Termo | O que é |
|---|---|
| **IPCA** | A inflação oficial do Brasil: quanto os preços subiram no mês. |
| **IPCA em 12 meses** | As 12 últimas taxas mensais juntas, por juros compostos: (1 + a) × (1 + b) × ... − 1. |
| **Meta de inflação** | O número que o Conselho Monetário Nacional define para cada ano. A comparação aqui usa o centro da meta, sem a margem de tolerância. |
| **Selic** | O juro básico da economia. A série usada é a taxa acumulada em cada mês. |
| **Juro real** | Quanto o dinheiro rende acima da inflação: (1 + Selic) / (1 + IPCA) − 1, em 12 meses. |
| **Repasse cambial** | Quando o dólar sobe, produtos importados e insumos ficam mais caros e isso chega aos preços com algum atraso. |

## Como foi feito

| Etapa | Arquivo | O que acontece |
|---|---|---|
| Coleta | [`src/coleta.py`](src/coleta.py) | Busca 4 séries na API pública do Banco Central (SGS), com novas tentativas se a API falhar. Se ela não responder, a análise usa os dados que já estão no repositório. |
| Tratamento | [`src/analise.py`](src/analise.py) | Junta as séries por mês, descarta o mês ainda incompleto e calcula os acumulados em 12 meses com `rolling` e soma de logaritmos. |
| Análise | [`src/analise.py`](src/analise.py) | Compara o ano com a meta, encontra os períodos de juro real negativo e testa a correlação do dólar com 0 a 12 meses de defasagem (`shift`). |
| Saída | [`resultados/`](resultados) e [`figuras/`](figuras) | Tabela mensal com todos os indicadores, comparação ano a ano com a meta, resumo em JSON e 4 gráficos. |

| Série (SGS) | Código |
|---|---|
| IPCA, variação mensal (%) | 433 |
| Selic acumulada no mês (%) | 4390 |
| Dólar comercial (venda), média mensal | 3698 |
| Meta de inflação (%) | 13521 |

**Cuidados na leitura:** correlação não prova causa. A inflação depende de muitas coisas ao mesmo tempo (alimentos, energia, juros, salários), e séries acumuladas em 12 meses andam devagar, o que deixa a correlação alta mesmo entre coisas pouco ligadas. O resultado do câmbio mostra uma **pista** de repasse, não uma medida dele.

## Como rodar

```bash
pip install -r requirements.txt
python src/coleta.py     # baixa as séries para data/raw/
python src/analise.py    # gera resultados/, figuras/ e atualiza este README
```

## Estrutura

```
src/coleta.py                      coleta na API do Banco Central (só biblioteca padrão)
src/analise.py                     tratamento, análise e gráficos (pandas, NumPy, matplotlib)
data/raw/                          séries como vieram da API
resultados/indicadores_mensais.csv a tabela mensal com todos os indicadores
resultados/inflacao_anual_vs_meta.csv
resultados/resumo.json
figuras/                           os gráficos
.github/workflows/atualizar.yml    atualização automática todo dia 15
```

**Tecnologias:** Python, pandas (`rolling`, `pct_change`, `shift`, `groupby`, `pivot`), NumPy, matplotlib, API REST do Banco Central, GitHub Actions.

<sub>Dados públicos do Banco Central do Brasil. Feito com o Claude Code como apoio na escrita e na revisão do código.</sub>
