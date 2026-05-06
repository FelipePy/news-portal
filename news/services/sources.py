from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote_plus


@dataclass(frozen=True)
class NewsSite:
    name: str
    domain: str
    region: str
    country: str
    language: str
    country_code: str


NEWS_SITES = [
    NewsSite("G1", "g1.globo.com", "America do Sul", "Brasil", "pt-BR", "BR"),
    NewsSite("Folha de S.Paulo", "folha.uol.com.br", "America do Sul", "Brasil", "pt-BR", "BR"),
    NewsSite("Clarin", "clarin.com", "America do Sul", "Argentina", "es-AR", "AR"),
    NewsSite("La Nacion", "lanacion.com.ar", "America do Sul", "Argentina", "es-AR", "AR"),
    NewsSite("El Tiempo", "eltiempo.com", "America do Sul", "Colombia", "es-CO", "CO"),
    NewsSite("El Comercio", "elcomercio.pe", "America do Sul", "Peru", "es-PE", "PE"),
    NewsSite("Emol", "emol.com", "America do Sul", "Chile", "es-CL", "CL"),
    NewsSite("La Tercera", "latercera.com", "America do Sul", "Chile", "es-CL", "CL"),
    NewsSite("CNN", "cnn.com", "America do Norte", "Estados Unidos", "en-US", "US"),
    NewsSite("The New York Times", "nytimes.com", "America do Norte", "Estados Unidos", "en-US", "US"),
    NewsSite("The Washington Post", "washingtonpost.com", "America do Norte", "Estados Unidos", "en-US", "US"),
    NewsSite("NBC News", "nbcnews.com", "America do Norte", "Estados Unidos", "en-US", "US"),
    NewsSite("Los Angeles Times", "latimes.com", "America do Norte", "Estados Unidos", "en-US", "US"),
    NewsSite("CBC", "cbc.ca", "America do Norte", "Canada", "en-CA", "CA"),
    NewsSite("The Globe and Mail", "theglobeandmail.com", "America do Norte", "Canada", "en-CA", "CA"),
    NewsSite("BBC", "bbc.com", "Europa", "Reino Unido", "en-GB", "GB"),
    NewsSite("The Guardian", "theguardian.com", "Europa", "Reino Unido", "en-GB", "GB"),
    NewsSite("Le Monde", "lemonde.fr", "Europa", "Franca", "fr-FR", "FR"),
    NewsSite("Deutsche Welle", "dw.com", "Europa", "Alemanha", "en", "DE"),
    NewsSite("Der Spiegel", "spiegel.de", "Europa", "Alemanha", "de-DE", "DE"),
    NewsSite("El Pais", "elpais.com", "Europa", "Espanha", "es-ES", "ES"),
    NewsSite("Euronews", "euronews.com", "Europa", "Europa", "en", "EU"),
    NewsSite("ANSA", "ansa.it", "Europa", "Italia", "it-IT", "IT"),
]


def google_news_search_urls(query: str, start_year: int, end_year: int) -> list[tuple[str, NewsSite | None]]:
    urls: list[tuple[str, NewsSite | None]] = []
    after = f"{start_year}-01-01"
    before = f"{end_year + 1}-01-01"
    base_query = f'{query} after:{after} before:{before}'
    urls.append((_google_url(base_query, "en-US", "US"), None))

    for site in NEWS_SITES:
        site_query = f'{query} site:{site.domain} after:{after} before:{before}'
        urls.append((_google_url(site_query, site.language, site.country_code), site))
    return urls


def _google_url(query: str, language: str, country_code: str) -> str:
    encoded = quote_plus(query)
    return (
        "https://news.google.com/rss/search"
        f"?q={encoded}&hl={language}&gl={country_code}&ceid={country_code}:{language.split('-')[0]}"
    )
