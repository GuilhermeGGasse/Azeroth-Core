# Azeroth Core
## Documentação técnica — Estado atual do projeto

**Data:** 7 de novembro de 2026  
**Status:** Infraestrutura e modelagem inicial concluídas. Próxima etapa: implementação da ingestão de conteúdo.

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
C:\Azeroth_Core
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
    │   │       ├── __init__.py
    │   │       ├── source.py
    │   │       ├── document_chunk.py
    │   │       ├── entity.py
    │   │       ├── entity_relation.py
    │   │       └── chunk_entity.py
    │   ├── ingestion
    │   ├── rag
    │   ├── entities
    │   └── main.py
    │
    ├── migrations
    │   ├── env.py
    │   └── versions
    │       └── 46b7c6f44d22_baseline_existing_schema.py
    │
    ├── tests
    ├── requirements.txt
    ├── .env
    ├── .venv
    ├── test_connection.py
    └── test_models.py
```

Os diretórios `api`, `ingestion`, `rag` e `entities` já estão previstos na arquitetura, mas ainda não possuem suas implementações funcionais completas.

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

O schema inicial possui cinco tabelas.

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

## 8. Estratégia de ingestão

A ingestão será implementada separadamente da API principal.

A fonte inicial será a Warcraft Wiki.

O processamento deverá contemplar:

1. Descoberta e coleta de páginas.
2. Extração do conteúdo HTML.
3. Parsing e preservação da estrutura documental.
4. Identificação de títulos, headings, seções, tabelas e referências.
5. Normalização do conteúdo.
6. Chunking.
7. Geração de embeddings.
8. Persistência no PostgreSQL.
9. Extração e associação de entidades.

**Diretriz importante:** não armazenar apenas texto bruto. A hierarquia das seções, as referências e o contexto original devem ser preservados sempre que possível.

Também será necessário controlar alterações nas fontes, utilizando identificadores e hashes para evitar reprocessamentos desnecessários.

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

Como as cinco tabelas foram criadas manualmente antes da configuração do histórico de migrações, foi criada uma revisão inicial vazia:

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

- [x] Definição da arquitetura inicial.
- [x] Definição da stack tecnológica.
- [x] Criação da estrutura inicial de diretórios.
- [x] Configuração do ambiente virtual Python.
- [x] Instalação das dependências.
- [x] Configuração do Docker Compose.
- [x] Inicialização do PostgreSQL 17 com pgvector.
- [x] Instalação das extensões `vector` e `pgcrypto`.
- [x] Criação das cinco tabelas iniciais.
- [x] Criação dos índices e restrições.
- [x] Configuração do SQLAlchemy.
- [x] Criação dos cinco modelos ORM.
- [x] Validação do registro dos cinco modelos em `Base.metadata`.
- [x] Validação da conexão com o PostgreSQL.
- [x] Configuração do Alembic.
- [x] Alinhamento dos modelos com o schema real.
- [x] Validação com `alembic check`.
- [x] Criação e registro do baseline inicial.

### Próximas etapas

**Prioridade imediata — Ingestão**

- [ ] Definir a estratégia de descoberta de páginas.
- [ ] Implementar o coletor HTTP.
- [ ] Implementar o parser HTML.
- [ ] Preservar a estrutura documental.
- [ ] Implementar normalização e hashing.
- [ ] Implementar chunking.
- [ ] Persistir fontes e fragmentos.
- [ ] Implementar geração e armazenamento de embeddings.

**Etapas posteriores**

- [ ] Implementar extração de entidades.
- [ ] Implementar normalização e resolução de entidades.
- [ ] Criar relacionamentos entre entidades.
- [ ] Implementar retrieval vetorial.
- [ ] Avaliar busca híbrida.
- [ ] Implementar construção de contexto e prompts.
- [ ] Desenvolver a API FastAPI.
- [ ] Desenvolver a interface Next.js.
- [ ] Implementar testes unitários e de integração.

## 13. Orientações para continuidade

O próximo desenvolvimento deve começar pelo módulo:

```text
backend/app/ingestion/
```

A primeira etapa será definir sua organização interna e implementar a coleta de páginas da Warcraft Wiki.

Recomendações para a continuidade:

1. Trabalhar em etapas pequenas e validar cada implementação.
2. Preservar as decisões arquiteturais já estabelecidas.
3. Não recriar tabelas ou apagar dados do banco existente.
4. Registrar alterações de schema por meio do Alembic.
5. Não misturar ingestão, extração de entidades e RAG em um único módulo.
6. Priorizar qualidade, rastreabilidade e integridade do conhecimento.

---

**Estado de referência:** em 7 de novembro de 2026, a infraestrutura, o banco de dados, os modelos ORM e o baseline do Alembic estão configurados e validados. O desenvolvimento funcional da ingestão ainda não foi iniciado.