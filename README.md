# Webscraping de Noticias

Aplicacao Django simples para buscar noticias por termo e periodo, salvar os resultados em SQLite e exibir as noticias no front conforme forem encontradas.

O objetivo do projeto e permitir que o usuario informe um texto curto, escolha um ano ou intervalo de anos, e acompanhe uma busca em portais de noticias da America do Sul, America do Norte e Europa. As noticias encontradas ficam salvas no banco e podem ser filtradas pela busca local da interface.

## Funcionalidades

- Formulario web para iniciar uma busca.
- Busca por ano unico ou intervalo de anos.
- Periodo anual completo: de 01 de janeiro ate 31 de dezembro.
- Scraping em background para nao bloquear o front.
- Salvamento das noticias em SQLite.
- Listagem progressiva das noticias encontradas.
- Pagina de detalhe para ler o conteudo salvo.
- Busca local entre as noticias ja coletadas.
- Comando CLI para executar buscas pelo terminal.
- Registro basico de logs da execucao.

## Fontes e Descoberta

A primeira versao usa duas estrategias:

- Google News RSS para descoberta de links, incluindo buscas restritas por dominio.
- GDELT para ampliar a cobertura global de noticias.

Os portais configurados ficam em `news/services/sources.py`.

Para reduzir risco de bloqueio dos portais, o download do corpo das noticias passa por uma camada de requisicoes responsaveis. Essa camada consulta e cacheia `robots.txt` por dominio no SQLite, respeita `Crawl-delay` quando informado, aplica um intervalo minimo padrao entre acessos ao mesmo dominio e usa backoff temporario quando recebe respostas como `429`, `403` ou erros `5xx`.

America do Sul:

- G1
- Folha de S.Paulo
- Clarin
- La Nacion
- El Tiempo
- El Comercio
- Emol
- La Tercera

America do Norte:

- CNN
- The New York Times
- The Washington Post
- NBC News
- Los Angeles Times
- CBC
- The Globe and Mail

Europa:

- BBC
- The Guardian
- Le Monde
- Deutsche Welle
- Der Spiegel
- El Pais
- Euronews
- ANSA

## Tecnologias

- Python
- Poetry
- Django
- SQLite
- HTTPX
- Feedparser
- Trafilatura
- Dateparser
- RapidFuzz

## Estrutura

```text
news_scraper/              Configuracao principal do Django
news/                      App de noticias
news/models.py             Modelos SearchJob, Article e ScrapeLog
news/services/sources.py   Lista de portais e geracao de feeds
news/services/scraper.py   Logica de busca, extracao e relevancia
templates/                 Templates HTML
static/                    CSS e arquivos estaticos
```

## Instalacao

```bash
poetry install
poetry run python manage.py migrate
```

## Rodar o Front

```bash
poetry run python manage.py runserver
```

Acesse:

```text
http://127.0.0.1:8000/
```

## Rodar Pelo Terminal

Buscar um intervalo:

```bash
poetry run python manage.py scrape_news "el nino climate" --from-year 2015 --to-year 2020
```

Buscar apenas um ano:

```bash
poetry run python manage.py scrape_news "el nino" --from-year 2023
```

## Como Funciona

1. O usuario cria uma busca informando termo, ano inicial e ano final.
2. O Django cria um `SearchJob`.
3. A busca roda em uma thread em background.
4. O scraper consulta Google News RSS e GDELT.
5. Para cada link encontrado, o projeto tenta extrair o corpo da noticia.
6. Antes de baixar o corpo, o projeto verifica a politica do dominio e respeita `robots.txt`, delay e backoff.
7. A noticia recebe um score de relevancia.
8. Noticias relevantes sao salvas em SQLite.
9. O front atualiza a lista periodicamente sem bloquear a navegacao.

## Limitacoes Da Primeira Versao

- Alguns portais podem bloquear scraping ou esconder conteudo atras de paywall.
- Nem sempre o corpo completo da noticia sera extraido.
- `threading.Thread` e suficiente para uma versao local simples, mas nao e a melhor opcao para producao.
- Para maior volume, o ideal e trocar SQLite por PostgreSQL e usar Celery, RQ ou Django-Q2 para filas.

## Proximos Passos Sugeridos

- Adicionar testes automatizados.
- Melhorar busca textual com SQLite FTS5.
- Adicionar cancelamento mais robusto de jobs.
- Criar pagina de logs por busca.
- Adicionar configuracao de fontes por pais/regiao no front.
- Evoluir para uma fila real de tarefas em background.
