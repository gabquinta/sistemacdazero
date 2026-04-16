import streamlit as st
import requests
import os
import io
from pdfminer.high_level import extract_text as pdf_extract

# ── Configuração da página ────────────────────────────────────────────────────

st.set_page_config(
    page_title="Analisador de Execução Fiscal",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS personalizado ─────────────────────────────────────────────────────────

st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #1a3a5c 0%, #2d6a9f 100%);
        padding: 2rem;
        border-radius: 12px;
        margin-bottom: 2rem;
        text-align: center;
        color: white;
    }
    .main-header h1 { font-size: 2rem; margin: 0; font-weight: 700; }
    .main-header p  { font-size: 1rem; margin: 0.5rem 0 0; opacity: 0.85; }

    .section-box {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 1.2rem 1.5rem;
        margin-bottom: 1rem;
    }
    .section-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: #1a3a5c;
        margin-bottom: 0.6rem;
        border-bottom: 2px solid #2d6a9f;
        padding-bottom: 0.3rem;
    }
    .alert-error   { background:#fff5f5; border-left:4px solid #e53e3e; padding:1rem; border-radius:6px; }
    .alert-warning { background:#fffbeb; border-left:4px solid #d97706; padding:1rem; border-radius:6px; }
    .alert-success { background:#f0fff4; border-left:4px solid #38a169; padding:1rem; border-radius:6px; }
    .alert-info    { background:#ebf8ff; border-left:4px solid #3182ce; padding:1rem; border-radius:6px; }

    .stButton > button {
        background: linear-gradient(135deg, #1a3a5c, #2d6a9f);
        color: white;
        border: none;
        padding: 0.7rem 2rem;
        font-size: 1rem;
        font-weight: 600;
        border-radius: 8px;
        width: 100%;
        cursor: pointer;
        transition: opacity 0.2s;
    }
    .stButton > button:hover { opacity: 0.9; }

    .badge-ok   { background:#c6f6d5; color:#276749; padding:2px 8px; border-radius:20px; font-size:0.8rem; font-weight:600; }
    .badge-warn { background:#fefcbf; color:#744210; padding:2px 8px; border-radius:20px; font-size:0.8rem; font-weight:600; }
    .badge-err  { background:#fed7d7; color:#822727; padding:2px 8px; border-radius:20px; font-size:0.8rem; font-weight:600; }

    footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

# ── Prompt do sistema (base jurídica) ─────────────────────────────────────────

SYSTEM_PROMPT = """
Você é um especialista em Direito Tributário brasileiro, com profundo conhecimento em
execução fiscal, Certidão de Dívida Ativa (CDA), decadência, prescrição e prescrição
intercorrente. Sua análise deve ser fundamentada nas normas abaixo e na jurisprudência
consolidada do STJ e STF.

══════════════════════════════════════════════════════════════════
REQUISITOS DA CDA — art. 202 do CTN e art. 2º, §5º da LEF 6.830/80
══════════════════════════════════════════════════════════════════

O termo de inscrição em dívida ativa DEVE conter, sob pena de nulidade (art. 203 CTN):

  I.   Nome do devedor e co-responsáveis
  II.  Domicílio ou residência do devedor
  III. Valor originário da dívida, forma de cálculo de juros de mora e de correção monetária
  IV.  Natureza e fundamento legal da dívida (dispositivos específicos: art., inciso, alínea)
  V.   Data e número da inscrição em dívida ativa (livro e folha)
  VI.  Número do processo administrativo ou do auto de infração que originou o crédito
  VII. Indicação de parcelamento, remissão ou qualquer outro ato que modifique o crédito

Obs.: A nulidade da CDA somente gera extinção da execução fiscal se causar prejuízo
concreto ao direito de defesa do devedor (STJ, AgRg no Ag 485548/RJ).
A CDA pode ser substituída até a sentença de embargos, salvo para modificar o sujeito
passivo ou o fundamento legal (Súmula 392/STJ; STJ, Tema 1350).

══════════════════════════════════════════════════════════════════
DECADÊNCIA
══════════════════════════════════════════════════════════════════

Conceito: perda do direito do fisco CONSTITUIR o crédito tributário (art. 156, V, CTN).
A simples prática do lançamento sem NOTIFICAÇÃO ao sujeito passivo não constitui o
crédito, podendo ocorrer decadência.

Regras:
  - Regra geral (art. 173, I, CTN): prazo de 5 anos a partir do 1º dia do exercício
    seguinte àquele em que o lançamento poderia ter sido efetuado.
  - Lançamento por homologação (art. 150, §4º, CTN): 5 anos contados do fato gerador,
    salvo dolo, fraude ou simulação (aplica-se art. 173 nesses casos).
  - Impede a decadência: a notificação válida do sujeito passivo antes do prazo final.
  - Após a decadência, não cabe lançamento substitutivo; o crédito está extinto.

Atenção: a Súmula Vinculante 8 (STF) declarou inconstitucionais prazos de decadência
e prescrição fixados por lei ordinária para contribuições sociais — aplica-se o CTN.

══════════════════════════════════════════════════════════════════
PRESCRIÇÃO
══════════════════════════════════════════════════════════════════

Conceito: perda do direito do fisco COBRAR JUDICIALMENTE o crédito já constituído
(art. 174, CTN). Prazo: 5 anos a partir da constituição definitiva do crédito.

Marcos do prazo prescricional:
  - Lançamento de ofício: da notificação válida do sujeito passivo.
  - Lançamento por homologação: da entrega da declaração (DCTF, GIA, etc.) — Súmula 436/STJ.
  - Após decisão administrativa definitiva desfavorável ao contribuinte.

Causas de INTERRUPÇÃO (art. 174, parágrafo único, CTN):
  I.   Despacho do juiz que ordenar a citação (retroage ao protocolo — Súmula 106/STJ).
  II.  Protesto judicial ou extrajudicial (LC 208/2024).
  III. Qualquer ato judicial que constitua em mora o devedor.
  IV.  Confissão da dívida (ex.: adesão a parcelamento com confissão — REFIS).

Causas de SUSPENSÃO:
  - As hipóteses do art. 151 do CTN.
  - A suspensão por inscrição em dívida ativa (art. 2º, §3º, LEF — 180 dias) NÃO se aplica
    à dívida ativa TRIBUTÁRIA, pois prescrição tributária é matéria de lei complementar.

══════════════════════════════════════════════════════════════════
PRESCRIÇÃO INTERCORRENTE
══════════════════════════════════════════════════════════════════

Base legal: art. 40 da LEF (Lei 6.830/80). Não exige lei complementar — regra processual
(STF, Tema 390).

Dinâmica (STJ, REsp 1.340.553/RS — recurso repetitivo):
  1. Não localizados o devedor OU bens penhoráveis: inicia-se AUTOMATICAMENTE a suspensão
     da execução por 1 (um) ano (art. 40, caput, LEF).
  2. Findo o prazo de 1 ano sem localização: arquivam-se os autos e RECOMEÇA o prazo
     prescricional de 5 anos (Súmula 314/STJ — contagem automática).
  3. O prazo reiniciado é interrompido por:
     - Efetiva citação do devedor (ainda que por edital).
     - Efetiva constrição patrimonial: penhora, arresto, bloqueio SISBAJUD/CNIB.
     - Simples peticionamento, sem resultado frutífero, NÃO interrompe.
  4. Interrupção retroage à data do PROTOCOLO da petição que requereu a diligência frutífera.
  5. Inércia total da Fazenda por ≥ 5 anos: o juiz pode decretar a prescrição intercorrente
     de ofício, após ouvir a Fazenda Pública (art. 40, §4º, LEF).
  6. Ao reconhecer a prescrição intercorrente, o magistrado deve delimitar os marcos legais
     usados na contagem (REsp 1.340.553/RS, tese 4.5).

══════════════════════════════════════════════════════════════════
INSTRUÇÃO DE ANÁLISE
══════════════════════════════════════════════════════════════════

Ao receber o texto extraído de uma execução fiscal, produza um relatório jurídico com
EXATAMENTE as seguintes seções, usando esses cabeçalhos:

## [1] REQUISITOS DA CDA
## [2] DECADÊNCIA
## [3] PRESCRIÇÃO
## [4] PRESCRIÇÃO INTERCORRENTE
## [5] PARECER FINAL

Em cada seção:
- Cite os dispositivos legais aplicáveis.
- Use linguagem objetiva e técnica.
- Indique claramente se há vício, risco ou conformidade.
- Se algum dado essencial estiver ausente no PDF, informe expressamente.

No PARECER FINAL, liste os vícios em ordem de gravidade (🚨 crítico, ⚠️ grave, ℹ️ observação)
e inclua recomendações práticas para a defesa ou para a Fazenda.
"""

# ── Funções auxiliares ────────────────────────────────────────────────────────

def extrair_texto(arquivo) -> str:
    """Extrai texto de um PDF usando pdfminer."""
    try:
        texto = pdf_extract(arquivo)
        return texto.strip()
    except Exception as e:
        return f"ERRO_EXTRACAO: {e}"


def chamar_claude(api_key: str, texto_pdf: str) -> str:
    """Chama a API Claude e retorna a análise."""
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    mensagem = (
        "A seguir está o texto extraído de uma execução fiscal. "
        "Analise-o conforme as instruções e produza o relatório jurídico completo.\n\n"
        "══════════════════════════════════════\n"
        "TEXTO DA EXECUÇÃO FISCAL\n"
        "══════════════════════════════════════\n\n"
        + texto_pdf
    )

    payload = {
        "model": "claude-sonnet-4-6",
        "max_tokens": 4096,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": mensagem}],
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=180)
    resp.raise_for_status()
    return resp.json()["content"][0]["text"]


def renderizar_secao(titulo: str, conteudo: str, icone: str = "📋"):
    """Renderiza uma seção do relatório em um box estilizado."""
    st.markdown(f"""
    <div class="section-box">
        <div class="section-title">{icone} {titulo}</div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown(conteudo)


def extrair_secoes(texto: str) -> dict:
    """Divide o texto do relatório nas 5 seções."""
    import re
    secoes = {}
    padrao = r"##\s*\[(\d)\]\s*([^\n]+)\n([\s\S]*?)(?=##\s*\[\d\]|$)"
    for m in re.finditer(padrao, texto):
        num   = m.group(1)
        titulo = m.group(2).strip()
        corpo  = m.group(3).strip()
        secoes[num] = {"titulo": titulo, "corpo": corpo}
    return secoes


# ── Interface principal ───────────────────────────────────────────────────────

# Cabeçalho
st.markdown("""
<div class="main-header">
    <h1>⚖️ Analisador de Execução Fiscal</h1>
    <p>Análise automática de vícios de CDA · Decadência · Prescrição · Prescrição Intercorrente</p>
</div>
""", unsafe_allow_html=True)

# Sidebar — configurações
with st.sidebar:
    st.markdown("### ⚙️ Configuração")
    st.markdown("---")

    api_key_env = os.environ.get("ANTHROPIC_API_KEY", "")
    if api_key_env:
        st.markdown('<div class="alert-success">✅ Chave de API configurada pelo administrador.</div>', unsafe_allow_html=True)
        api_key = api_key_env
    else:
        api_key = st.text_input(
            "🔑 Chave de API Anthropic",
            type="password",
            placeholder="sk-ant-...",
            help="Obtenha sua chave em console.anthropic.com",
        )
        if api_key:
            st.markdown('<div class="alert-success">✅ Chave inserida.</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="alert-warning">⚠️ Insira sua chave de API para continuar.</div>', unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### ℹ️ Sobre")
    st.markdown("""
    Este agente analisa PDFs de execuções fiscais com base em:
    - **Art. 202 CTN** e **Art. 2º, §5º LEF**
    - **Art. 173/150 CTN** — Decadência
    - **Art. 174 CTN** — Prescrição
    - **Art. 40 LEF** — Prescrição Intercorrente
    - Súmulas 314, 392, 436/STJ
    - REsp 1.340.553/RS (repetitivo)
    """)
    st.markdown("---")
    st.caption("Powered by Claude · Anthropic")

# Área principal
col1, col2 = st.columns([1, 1], gap="large")

with col1:
    st.markdown("### 📂 Upload do PDF")
    arquivo = st.file_uploader(
        "Arraste ou selecione o PDF da execução fiscal",
        type=["pdf"],
        help="Aceita petições iniciais, certidões de dívida ativa, autos completos, etc.",
    )

    if arquivo:
        st.markdown(f"""
        <div class="alert-info">
            📄 <strong>{arquivo.name}</strong><br>
            Tamanho: {arquivo.size / 1024:.1f} KB
        </div>
        """, unsafe_allow_html=True)

with col2:
    st.markdown("### 🔍 O que será analisado")
    st.markdown("""
    <div class="section-box">
    <b>[1] Requisitos da CDA</b> — Verifica todos os itens obrigatórios do art. 202 CTN e art. 2º, §5º LEF.<br><br>
    <b>[2] Decadência</b> — Calcula o prazo de 5 anos para constituição do crédito.<br><br>
    <b>[3] Prescrição</b> — Verifica o prazo de 5 anos para cobrança judicial com causas interruptivas/suspensivas.<br><br>
    <b>[4] Prescrição Intercorrente</b> — Analisa a dinâmica do art. 40 LEF e Súmula 314/STJ.<br><br>
    <b>[5] Parecer Final</b> — Vícios por grau de gravidade e recomendações práticas.
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# Botão de análise
col_btn = st.columns([1, 2, 1])[1]
with col_btn:
    analisar = st.button("⚖️ Analisar Execução Fiscal", disabled=(not arquivo or not api_key))

# Processamento e exibição dos resultados
if analisar:
    if not arquivo:
        st.error("Por favor, faça o upload de um PDF antes de analisar.")
    elif not api_key:
        st.error("Por favor, insira sua chave de API Anthropic na barra lateral.")
    else:
        with st.spinner("📖 Extraindo texto do PDF..."):
            texto = extrair_texto(io.BytesIO(arquivo.read()))

        if texto.startswith("ERRO_EXTRACAO"):
            st.error(f"Não foi possível extrair o texto do PDF. {texto}")
        elif len(texto) < 100:
            st.warning("⚠️ O texto extraído é muito curto. O PDF pode ser uma imagem escaneada sem OCR.")
        else:
            chars = len(texto)
            st.success(f"✅ Texto extraído com sucesso — {chars:,} caracteres")

            # Limitar tamanho
            if chars > 80000:
                texto = texto[:80000] + "\n\n[... texto truncado por limite de tamanho ...]"
                st.info("ℹ️ O PDF é muito longo. Apenas os primeiros 80.000 caracteres foram analisados.")

            with st.spinner("🤖 Analisando com Claude... isso pode levar até 1 minuto."):
                try:
                    resultado = chamar_claude(api_key, texto)
                except requests.exceptions.HTTPError as e:
                    if e.response.status_code == 401:
                        st.error("❌ Chave de API inválida. Verifique e tente novamente.")
                    else:
                        st.error(f"❌ Erro na API: {e}")
                    st.stop()
                except Exception as e:
                    st.error(f"❌ Erro inesperado: {e}")
                    st.stop()

            st.markdown("---")
            st.markdown("## 📋 Relatório de Análise")
            st.markdown(f"**Arquivo analisado:** {arquivo.name}")
            st.markdown("---")

            # Renderizar seções
            secoes = extrair_secoes(resultado)
            icones = {
                "1": "📄", "2": "⏳", "3": "⏱️", "4": "🔄", "5": "⚖️"
            }

            if secoes:
                for num in ["1", "2", "3", "4", "5"]:
                    if num in secoes:
                        s = secoes[num]
                        with st.expander(
                            f"{icones.get(num,'📋')} [{num}] {s['titulo']}",
                            expanded=(num == "5")
                        ):
                            st.markdown(s["corpo"])
            else:
                # Fallback: exibe tudo junto
                st.markdown(resultado)

            # Botão de download do relatório
            st.markdown("---")
            nome_saida = arquivo.name.replace(".pdf", "_analise_fiscal.txt")
            relatorio_txt = (
                f"RELATÓRIO DE ANÁLISE — EXECUÇÃO FISCAL\n"
                f"Arquivo: {arquivo.name}\n"
                f"{'='*60}\n\n"
                + resultado
            )
            st.download_button(
                label="💾 Baixar Relatório Completo (.txt)",
                data=relatorio_txt.encode("utf-8"),
                file_name=nome_saida,
                mime="text/plain",
            )

# Rodapé
st.markdown("---")
st.caption(
    "⚖️ Analisador de Execução Fiscal · "
    "Baseado em CTN, LEF 6.830/80, Súmulas STJ e jurisprudência consolidada · "
    "Este relatório tem caráter auxiliar e não substitui a análise do advogado responsável."
)
