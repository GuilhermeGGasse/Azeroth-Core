# Azeroth Core
## Documentação técnica — Estado atual do projeto

**Data:** 14 de novembro de 2026  
**Status:** Infraestrutura, modelagem e módulo de ingestão da Warcraft Wiki implementados e validados. Próxima etapa: orquestração e RAG.

---

## 1. Visão geral

O Azeroth Core é um projeto de conhecimento estruturado sobre o universo de Warcraft, com foco em lore, personagens, locais, eventos, facções e suas relações históricas.

A proposta é construir um sistema que combine duas capacidades:

1. **Assistente RAG:** responder perguntas sobre Warcraft utilizando informações recuperadas de fontes documentais.
2. **Base estruturada de conhecimento:** armazenar entidades e relacionamentos para permitir consultas mais específicas e contextualizadas.

A fonte inicial de conhecimento será a Warcraft Wiki.

O objetivo não é apenas criar um chatbot que consulte páginas da wiki, mas estabelecer uma base de conhecimento que preserve contexto, referências, relações e informações cronológicas.

## 2. Arquitetura e tecnologias

### Stack definida

| Componente | Tecnologia |
|---|---|
| Frontend | Next.js + TypeScript |
| Backend | Python + FastAPI |
| ORM | SQLAlchemy |
| Banco de dados | PostgreSQL 17 |
| Extensão vetorial | pgvector |
| Migrações | Alembic |
| Embeddings | OpenAI `text-embedding-3-small` |
| Dimensão dos embeddings | 1536 |
| LLM inicial | `gpt-4o-mini` |
| Scraping | BeautifulSoup |
| Requisições HTTP | httpx |
| Testes | pytest |

### Diretrizes arquiteturais

- Utilizar o SDK da OpenAI diretamente, sem LangChain inicialmente.
- Manter controle sobre retrieval, metadados, contexto e construção de prompts.
- Separar a ingestão de conteúdo da API principal.
- Manter fontes originais, chunks vetorizados e entidades estruturadas em estruturas distintas.
- Preservar a proveniência das informações.
- Considerar busca híbrida (vetorial + textual) e reranking em etapas posteriores.

## 3. Estrutura atual do projeto

```text
C:\\Azeroth_Core
│
├── docker-compose.yml
│
└── backend
    ├── app
    │   ├── api
    │   ├── core
    │   │   └── config.py
    │   ├── database
    │   │   ├── base.py
    │   │   ├── connection.py
    │   │   └── models
    │   ├── ingestion
    │   │   ├── batch
    │   │   ├── category
    │   │   ├── collectors
    │   │   ├── discovery
    │   │   ├── repositories
    │   │   ├── wiki_ingestion_service.py
    │   │   └── pipeline.py
    │   ├── rag
    │   ├── entities
    │   └── main.py
    │
    ├── migrations
    │   ├── env.py
    │   └── versions
    ├── scripts
    │   ├── ingest_wiki_page.py
    │   └── ingest_wiki_category.py
    ├── tests
    │   └── ingestion
    ├── requirements.txt
    └── pytest.ini
```

A estrutura de ingestão está implementada e organizada por responsabilidades. Os diretórios `rag`, `entities` e `api` permanecem como áreas previstas para as próximas etapas de desenvolvimento.

## 4. Ambiente e infraestrutura

### PostgreSQL

O banco é executado em container Docker.

| Configuração | Valor |
|---|---|
| Container | `warcraft-postgres` |
| Imagem | `pgvector/pgvector:pg17` |
| PostgreSQL | 17.11 |
| pgvector | 0.8.6 |
| Banco | `warcraft_lore` |
| Usuário | `warcraft_admin` |
| Porta externa | `55432` |
| Porta interna | `5432` |
| Volume | `warcraft_data` |

A porta externa `55432` foi escolhida porque uma instalação local do PostgreSQL no Windows já utiliza a porta `5432`.

O mapeamento atual é:

```yaml
ports:
  - "55432:5432"
```

As extensões instaladas são:

- `vector`
- `pgcrypto`

### Conexão

A variável `DATABASE_URL` está configurada em `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://warcraft_admin:<senha>@localhost:55432/warcraft_lore
```

A chave `OPENAI_API_KEY` também é armazenada nesse arquivo.

**Observação:** nunca versionar o arquivo `.env` no GitHub.

### Validação

A conexão foi testada com sucesso por meio de SQLAlchemy e Psycopg.

O PostgreSQL retornou sua versão corretamente, confirmando que a aplicação está conectada ao container Docker, e não à instalação local do Windows.

## 5. Configuração da aplicação

### `app/core/config.py`

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    OPENAI_API_KEY: str

    EMBEDDING_MODEL: str = "text-embedding-3-small"
    LLM_MODEL: str = "gpt-4o-mini"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )


settings = Settings()
```

### `app/database/base.py`

```python
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
```

### `app/database/connection.py`

```python
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


def test_connection():
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT version()")
        )
        return result.scalar()
```

## 6. Modelagem do banco de dados

O schema inicial foi ampliado para incluir o controle de revisões das fontes. Atualmente, o modelo de persistência contempla `sources`, `source_revisions`, `document_chunks`, `entities`, `entity_relations` e `chunk_entities`.

### 6.1 `sources`

Armazena as fontes originais de conhecimento.

Principais campos:

| Campo | Finalidade |
|---|---|
| `id` | Identificador UUID |
| `title` | Título da fonte |
| `source_type` | Tipo: wiki, book ou other |
| `source_key` | Identificador único da fonte |
| `url` | Endereço original |
| `language` | Idioma |
| `content_hash` | Hash do conteúdo |
| `status` | Estado do processamento |
| `last_fetched_at` | Última coleta |
| `metadata` | Metadados JSONB |
| `created_at` / `updated_at` | Datas de controle |

O campo `source_key` possui restrição de unicidade.

Os estados permitidos são `pending`, `processing`, `completed` e `failed`.

### 6.2 `document_chunks`

Armazena os fragmentos de conteúdo utilizados pelo RAG.

Principais campos:

| Campo | Finalidade |
|---|---|
| `id` | Identificador UUID |
| `source_id` | Referência à fonte original |
| `chunk_index` | Posição do fragmento |
| `section_path` | Hierarquia de seções |
| `content` | Conteúdo textual |
| `content_hash` | Hash do fragmento |
| `token_count` | Quantidade de tokens |
| `embedding` | Vetor de 1536 dimensões |
| `embedding_model` | Modelo de embedding |
| `metadata` | Metadados JSONB |
| `created_at` | Data de criação |

Existe uma restrição de unicidade para `source_id` e `chunk_index`.

O relacionamento com `sources` utiliza `ON DELETE CASCADE`.

Índices:

- `idx_chunks_embedding`: HNSW com distância cosseno.
- `idx_chunks_metadata`: GIN para metadados.
- `idx_chunks_source`: índice B-tree para `source_id`.

### 6.3 `entities`

Armazena entidades identificadas no universo Warcraft.

Tipos atualmente permitidos:

- `character`
- `location`
- `faction`
- `event`
- `item`
- `race`
- `organization`
- `other`

Principais campos:

| Campo | Finalidade |
|---|---|
| `id` | Identificador UUID |
| `name` | Nome da entidade |
| `entity_type` | Tipo |
| `description` | Descrição |
| `aliases` | Nomes alternativos |
| `metadata` | Metadados JSONB |
| `created_at` / `updated_at` | Datas de controle |

Índices:

- `idx_entities_aliases`: GIN.
- `idx_entities_name`: B-tree.
- `idx_entities_type`: B-tree.

### 6.4 `entity_relations`

Representa relacionamentos entre entidades.

Principais campos:

| Campo | Finalidade |
|---|---|
| `id` | Identificador UUID |
| `source_entity_id` | Entidade de origem |
| `target_entity_id` | Entidade de destino |
| `relation_type` | Tipo de relacionamento |
| `description` | Descrição da relação |
| `source_chunk_id` | Fragmento que fundamenta a relação |
| `metadata` | Metadados JSONB |
| `created_at` | Data de criação |

As referências às entidades utilizam `ON DELETE CASCADE`.

A referência a `document_chunks` utiliza `ON DELETE SET NULL`.

Existe uma restrição que impede que uma entidade seja relacionada consigo mesma.

Índices:

- `idx_relations_source`
- `idx_relations_target`

### 6.5 `chunk_entities`

Relaciona fragmentos documentais às entidades mencionadas neles.

Campos:

| Campo | Finalidade |
|---|---|
| `chunk_id` | Referência ao fragmento |
| `entity_id` | Referência à entidade |
| `mention_text` | Texto da menção |

A chave primária é composta por `chunk_id` e `entity_id`.

As duas chaves estrangeiras utilizam `ON DELETE CASCADE`.

Índice:

- `idx_chunk_entities_entity`

## 7. Relacionamentos entre as tabelas

A estrutura atual pode ser resumida assim:

```text
sources
   │
   └── document_chunks
           │
           ├── chunk_entities
           │       │
           │       └── entities
           │
           └── entity_relations
                   │
                   ├── entities (origem)
                   └── entities (destino)
```

Essa estrutura permite relacionar o conhecimento documental ao conhecimento estruturado.

Um fragmento pode mencionar várias entidades. Uma entidade pode aparecer em diversos fragmentos. As entidades também podem possuir relacionamentos fundamentados em fragmentos documentais.

## 8. Módulo de ingestão

O módulo de ingestão da Warcraft Wiki está implementado. A comunicação com a fonte é realizada pela API MediaWiki:

```text
https://warcraft.wiki.gg/api.php
```

O fluxo foi dividido em componentes com responsabilidades específicas.

### 8.1 Coleta e descoberta

- `WikiClient`: cliente assíncrono baseado em `httpx`, responsável pelas requisições à API MediaWiki, paginação, timeouts e retentativas.
- `PageCollector`: coleta dados de páginas e revisões, incluindo a possibilidade de recuperar uma revisão específica.
- `CategoryCollector`: percorre categorias e subcategorias por busca em largura (BFS), com paginação e deduplicação de páginas.
- A descoberta exclui arquivos e considera páginas e subcategorias.

### 8.2 Processamento de uma página

`WikiIngestionService` coordena o processamento individual:

1. Resolve o identificador da página a partir de um título ou URL suportada.
2. Obtém os metadados da página e identifica a revisão.
3. Recupera o conteúdo da revisão específica.
4. Calcula o hash do conteúdo para identificar alterações.
5. Persiste a fonte e os dados da revisão.
6. Processa o Wikitext e encaminha o conteúdo ao pipeline de ingestão quando necessário.

O controle de revisão e hash permite evitar o reprocessamento de conteúdo que já foi ingerido sem alterações.

### 8.3 Pipeline e persistência

O `IngestionPipeline` coordena as etapas de parsing, chunking, geração de embeddings e persistência dos fragmentos.

Os embeddings são gerados com `text-embedding-3-small`, com dimensão de 1536, e armazenados em `document_chunks` por meio do pgvector.

Os repositórios isolam as operações de persistência das fontes, revisões e chunks.

### 8.4 Ingestão em lote e por categoria

Foram implementados dois serviços adicionais:

- `BatchIngestionService`: processa uma sequência de páginas, remove identificadores duplicados, cria uma sessão/transação por página e registra falhas individualmente sem interromper o lote inteiro.
- `CategoryIngestionService`: combina a descoberta recursiva de uma categoria com o processamento em lote das páginas encontradas.

A concorrência é configurável e possui valor padrão conservador. O cliente da Wiki pode ser compartilhado entre as tarefas do lote.

### 8.5 Execução por linha de comando

Foram criados dois scripts:

- `scripts/ingest_wiki_page.py`: ingestão de uma página individual.
- `scripts/ingest_wiki_category.py`: ingestão de uma categoria e suas subcategorias.

Os scripts permitem selecionar explicitamente o banco de dados de destino. O modo de teste é o padrão; a execução em produção exige seleção explícita. No modo de teste, o nome do banco é validado para terminar em `_test`, reduzindo o risco de executar testes ou experimentos contra o banco de produção.

### 8.6 Logs e acompanhamento

O processo registra:

- Requisições HTTP e respostas da Wiki e da API de embeddings.
- Retentativas de requisições com o motivo e o tempo de espera.
- Categorias visitadas e páginas descobertas durante a exploração.
- Progresso do lote, com total concluído, identificador da página e status `SUCCESS` ou `FAILED`.

Essa instrumentação permite acompanhar a execução de lotes longos pelo terminal.

### 8.7 Validação com dados reais

A ingestão real da categoria `Priest_abilities` foi concluída com o seguinte resultado:

| Indicador | Resultado |
|---|---:|
| Páginas descobertas | 426 |
| Páginas processadas | 426 |
| Sucessos | 426 |
| Falhas | 0 |
| Taxa de sucesso | 100% |

O resultado confirma a execução integrada da descoberta recursiva, coleta, processamento em lote e persistência para essa categoria.

## 9. Diretrizes para o conhecimento de Warcraft

A cronologia e os retcons são aspectos importantes do projeto.

A base deverá preservar informações como:

- Origem da informação.
- Contexto histórico.
- Relação entre eventos.
- Referências documentais.
- Versões ou perspectivas narrativas, quando identificáveis.

Não devemos tratar uma simples classificação de peso de canon como critério suficiente para determinar a verdade de uma informação.

É importante preservar a proveniência e permitir que o sistema reconheça divergências entre fontes e versões da narrativa.

## 10. Alembic e controle de schema

O Alembic foi inicializado e configurado para utilizar os modelos SQLAlchemy.

Arquivo de configuração:

- `backend/migrations/env.py`

A metadata utilizada é:

```python
target_metadata = Base.metadata
```

### Baseline inicial

Como as tabelas iniciais foram criadas manualmente antes da configuração do histórico de migrações, foi criada uma revisão inicial vazia:

`46b7c6f44d22_baseline_existing_schema.py`

Seu conteúdo possui `pass` em `upgrade()` e `downgrade()`.

O baseline foi registrado com:

```powershell
alembic stamp head
```

A confirmação foi:

```text
46b7c6f44d22 (head)
```

### Validação dos modelos

O comando:

```powershell
alembic check
```

retornou:

```text
No new upgrade operations detected.
```

Isso confirma que o Alembic não identificou diferenças entre os modelos SQLAlchemy e o schema existente.

**Problema a evitar:** não gerar uma migração inicial com autogenerate para recriar as tabelas existentes. O baseline já foi estabelecido.

A partir de agora, novas alterações no schema devem ser registradas por migrações incrementais.

## 11. Dependências instaladas

O `requirements.txt` atual contém:

```text
fastapi
uvicorn[standard]
sqlalchemy
psycopg[binary]
pgvector
alembic
openai
pydantic-settings
beautifulsoup4
httpx
pytest
```

O ambiente virtual utiliza Python 3.12.

## 12. Estado atual do projeto

### Concluído

- [x] Definição da arquitetura inicial e da stack tecnológica.
- [x] Configuração do ambiente Python 3.12 e das dependências.
- [x] Configuração do Docker Compose e do PostgreSQL 17 com pgvector.
- [x] Instalação das extensões `vector` e `pgcrypto`.
- [x] Criação dos modelos SQLAlchemy e configuração do banco.
- [x] Configuração do Alembic e registro do baseline inicial.
- [x] Implementação do cliente assíncrono para a API MediaWiki.
- [x] Implementação da coleta de páginas e revisões.
- [x] Implementação da descoberta recursiva de categorias e subcategorias.
- [x] Implementação do processamento individual de páginas.
- [x] Implementação do controle de revisões e hashing para evitar reprocessamento desnecessário.
- [x] Implementação do pipeline de parsing, chunking, embeddings e persistência.
- [x] Implementação dos repositórios de fontes, revisões e chunks.
- [x] Implementação do processamento em lote com isolamento transacional por página.
- [x] Implementação da ingestão por categoria.
- [x] Criação dos scripts CLI para ingestão individual e por categoria.
- [x] Proteção para evitar que a execução de teste utilize acidentalmente o banco de produção.
- [x] Instrumentação de logs para retentativas, descoberta e progresso do processamento.
- [x] Validação real de `Priest_abilities`: 426 páginas processadas, 426 sucessos e nenhuma falha.
- [x] Execução da suíte completa: 491 testes aprovados.

### Próxima etapa — Orquestração e RAG

- [ ] Definir a arquitetura interna do módulo `app/rag`.
- [ ] Implementar recuperação vetorial a partir dos chunks persistidos.
- [ ] Definir critérios de relevância e seleção de contexto.
- [ ] Implementar construção de contexto e prompts com fundamentação nas fontes recuperadas.
- [ ] Implementar geração de respostas e integração com o modelo de linguagem.
- [ ] Criar testes unitários e de integração para o fluxo de retrieval e geração.
- [ ] Avaliar busca híbrida e reranking em etapas posteriores.

### Etapas posteriores

- [ ] Implementar extração de entidades a partir do conteúdo ingerido.
- [ ] Implementar normalização e resolução de entidades.
- [ ] Criar relacionamentos entre entidades e associá-los às fontes documentais.
- [ ] Desenvolver a API FastAPI.
- [ ] Desenvolver a interface Next.js.
- [ ] Avaliar mecanismos de atualização incremental e ampliação da cobertura de fontes.

## 13. Orientações para continuidade

A próxima frente de desenvolvimento é o módulo:

```text
backend/app/rag/
```

A ingestão já fornece a base documental e vetorial necessária para iniciar a implementação do retrieval e da orquestração. O desenvolvimento do RAG deve permanecer separado dos serviços de coleta e ingestão.

Diretrizes para a continuidade:

1. Trabalhar em etapas pequenas e validar cada implementação com testes.
2. Preservar a proveniência das informações recuperadas.
3. Não misturar coleta, persistência, retrieval e geração em um único componente.
4. Manter a construção de contexto e prompts sob controle explícito da aplicação.
5. Não recriar tabelas nem apagar dados existentes.
6. Registrar alterações de schema por meio de migrações incrementais do Alembic.
7. Priorizar respostas fundamentadas no conteúdo recuperado e permitir identificar as fontes utilizadas.

---

**Estado de referência:** em 14 de novembro de 2026, a infraestrutura, o schema inicial, o módulo de ingestão da Warcraft Wiki e seus testes estão implementados e validados. A ingestão real da categoria `Priest_abilities` processou 426 páginas sem falhas. A próxima etapa de desenvolvimento é a orquestração/RAG.