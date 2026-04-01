#!/usr/bin/env python3
"""
OpLab MCP Server
Servidor MCP para integração com as APIs do OpLab
"""
import os
import sys
from typing import Any, Optional
import httpx
from dotenv import load_dotenv
from fastmcp import FastMCP

# Carrega variáveis de ambiente do arquivo .env
load_dotenv()

# Inicializa o servidor MCP
mcp = FastMCP("OpLab API")

# Configuração da API
OPLAB_API_BASE = "https://api.oplab.com.br/v3"
ACCESS_TOKEN = os.getenv("OPLAB_ACCESS_TOKEN")

if not ACCESS_TOKEN:
    raise ValueError(
        "OPLAB_ACCESS_TOKEN não configurado. "
        "Configure a variável de ambiente ou crie um arquivo .env"
    )


def get_headers() -> dict[str, str]:
    """Retorna os headers necessários para as requisições à API do OpLab"""
    return {
        "Access-Token": ACCESS_TOKEN,
        "Accept": "application/json"
    }


async def make_request(endpoint: str, params: Optional[dict] = None) -> dict[str, Any]:
    """
    Faz uma requisição HTTP para a API do OpLab
    
    Args:
        endpoint: Endpoint da API (sem a base URL)
        params: Parâmetros de query string (opcional)
    
    Returns:
        Resposta JSON da API
    
    Raises:
        httpx.HTTPError: Em caso de erro na requisição
    """
    url = f"{OPLAB_API_BASE}{endpoint}"
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            url,
            headers=get_headers(),
            params=params or {},
            timeout=30.0
        )
        response.raise_for_status()
        return response.json()


@mcp.tool()
async def get_stock_info(
    symbol: str,
    with_financials: bool = True
) -> dict[str, Any]:
    """
    Obtém informações detalhadas de uma ação
    
    Args:
        symbol: Código de negociação da ação (ex: PETR4, VALE3)
        with_financials: Se True, inclui dados fundamentalistas
    
    Returns:
        Dicionário com informações da ação incluindo:
        - Dados de mercado (preço, volume, variação)
        - Volatilidades (EWMA, implícita)
        - Indicadores técnicos
        - Dados fundamentalistas (se with_financials=True)
    """
    params = {}
    if with_financials:
        params["with_financials"] = "name"
    
    return await make_request(f"/market/stocks/{symbol.upper()}", params)


@mcp.tool()
async def get_historical_data(
    symbol: str,
    from_date: str,
    to_date: str,
    resolution: str = "1d"
) -> dict[str, Any]:
    """
    Obtém dados históricos de um instrumento
    
    Args:
        symbol: Código de negociação do instrumento (ex: PETR4, VALE3)
        from_date: Data de início no formato YYYYMMDD (ex: 20240101)
        to_date: Data de fim no formato YYYYMMDD (ex: 20240131)
        resolution: Resolução dos dados. Padrão: "1d" (1 dia)
                   Formatos aceitos: 10 (minutos), 8h (horas), 20d (dias), 
                   4w (semanas), 3m (meses), 1y (anos)
    
    Returns:
        Dicionário com série histórica contendo:
        - symbol: Código do instrumento
        - name: Nome do instrumento
        - resolution: Resolução utilizada
        - data: Lista com dados históricos (open, high, low, close, volume, etc)
    """
    params = {
        "from": from_date,
        "to": to_date
    }
    
    return await make_request(
        f"/market/historical/{symbol.upper()}/{resolution}",
        params
    )


@mcp.tool()
async def get_options_chain(symbol: str) -> list[dict[str, Any]]:
    """
    Obtém a cadeia de opções de uma ação
    
    Args:
        symbol: Código de negociação da ação (ex: PETR4, VALE3)
    
    Returns:
        Lista de opções com informações incluindo:
        - symbol: Código da opção
        - name: Nome descritivo
        - strike: Preço de exercício
        - due_date: Data de vencimento
        - category: CALL ou PUT
        - Dados de mercado (preço, volume, bid, ask)
        - Dias para vencimento
    """
    return await make_request(f"/market/options/{symbol.upper()}")


@mcp.tool()
async def get_stock_quote(symbols: str) -> list[dict[str, Any]]:
    """
    Obtém cotações em tempo real de um ou mais instrumentos
    
    Args:
        symbols: Códigos separados por vírgula (ex: "PETR4,VALE3,ABEV3")
    
    Returns:
        Lista com cotações incluindo:
        - symbol: Código do instrumento
        - close: Último preço
        - variation: Variação percentual
        - volume: Volume negociado
        - bid/ask: Melhores ofertas
        - Máximas e mínimas do dia
    """
    params = {"tickers": symbols.upper()}
    return await make_request("/market/quote", params)


@mcp.tool()
async def search_instruments(
    query: str,
    limit: int = 10,
    instrument_type: str = "STOCK,OPTION",
    has_options: bool = False
) -> list[dict[str, Any]]:
    """
    Pesquisa instrumentos na B3
    
    Args:
        query: Termo de busca (código ou nome da empresa)
        limit: Número máximo de resultados (padrão: 10)
        instrument_type: Tipos separados por vírgula. 
                        Opções: STOCK, OPTION, INDEX, REAL_ESTATE_FUND
        has_options: Se True, retorna apenas ações com opções listadas
    
    Returns:
        Lista de instrumentos encontrados com:
        - symbol: Código de negociação
        - description: Nome/descrição
        - type: Tipo do instrumento
        - exchange: Bolsa (BOVESPA, BCB, etc)
    """
    params = {
        "expr": query,
        "limit": limit,
        "type": instrument_type,
        "has_options": str(has_options).lower()
    }
    
    return await make_request("/market/instruments/search", params)


@mcp.tool()
async def get_market_status() -> dict[str, Any]:
    """
    Obtém o status atual do mercado
    
    Returns:
        Dicionário com:
        - server_time: Data/hora do servidor
        - market_status: Status do mercado
          P = Pré abertura
          A = Abertura (sessão normal)
          PN = Pré fechamento
          N = Fechamento
          E = Pré abertura do after
          R = Abertura After
          NE = Fechamento do after
          F = Final
    """
    return await make_request("/market/status")


@mcp.tool()
async def get_interest_rates() -> list[dict[str, Any]]:
    """
    Obtém as taxas de juros atuais (SELIC, CDI)
    
    Returns:
        Lista com taxas incluindo:
        - uid: Identificador (SELIC, CETIP)
        - name: Nome da taxa
        - value: Valor percentual
        - updated_at: Data de atualização
    """
    return await make_request("/market/interest_rates")


if __name__ == "__main__":
    # Run the MCP server with specified transport
    mode = os.getenv("SERVER_MODE", "stdio").lower()
    port = int(os.getenv("SERVER_PORT", "8000"))
    host = os.getenv("SERVER_HOST", "0.0.0.0")
    
    if mode == "http":
        print(f"🚀 Starting OpLab MCP Server on HTTP at port {port}")
        print(f"🔌 Server will be accessible at http://{host}:{port}/mcp")
        print(f"")
        print(f"💡 Configure seus agentes MCP para conectar em:")
        print(f"   http://{host}:{port}/mcp")
        # Use FastMCP's built-in HTTP support
        mcp.run(transport="http", host=host, port=port)
    else:
        print("🚀 Starting OpLab MCP Server on stdio", file=sys.stderr)
        mcp.run()
