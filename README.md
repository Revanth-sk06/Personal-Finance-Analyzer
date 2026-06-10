# 💰 Personal Finance Analyzer

An AI-powered Personal Finance Analyzer that leverages Large Language Models (LLMs), vector search, and agentic workflows to help users understand spending patterns, categorize expenses, track budgets, and generate actionable financial insights.

## 🚀 Features

### 📥 Transaction Processing
- Import and store financial transactions
- Transaction normalization and cleaning
- User-specific transaction management

### 🤖 Agentic AI Architecture

#### M3: Transaction Retrieval Agent
- Intelligent transaction retrieval
- Date-range filtering
- Category-based querying
- Natural language financial queries

#### M4: Expense Categorization Agent
- Multi-stage categorization pipeline:
  - Rule-based classification
  - Vector similarity matching using pgvector
  - LLM fallback categorization
- User-personalized category inheritance
- Confidence scoring

#### M5: Budget Advisor Agent
- Budget adherence analysis
- Overspending detection
- Spending trend analysis
- Financial health scoring
- Personalized financial recommendations

### 🔍 Vector Search
- OpenAI Embeddings (`text-embedding-3-small`)
- PostgreSQL pgvector integration
- Semantic similarity matching
- Historical spending pattern recognition

### 📊 Financial Intelligence
- Spending trend analysis
- Budget tracking
- Period-over-period comparisons
- Financial health scoring system
- AI-generated recommendations

---

# 🏗️ Architecture

```text
User
 │
 ▼
FastAPI
 │
 ▼
Orchestrator
 ├──────────────► Transaction Retrieval Agent
 │
 ├──────────────► Expense Categorization Agent
 │                   ├─ Rule Engine
 │                   ├─ pgvector Similarity Search
 │                   └─ LLM Categorization
 │
 └──────────────► Budget Advisor Agent
                     ├─ Overspending Analysis
                     ├─ Trend Analysis
                     ├─ Financial Health Score
                     └─ Recommendations
 │
 ▼
PostgreSQL + pgvector
````

---

# 🛠 Tech Stack

## Backend

* FastAPI
* Python 3.11+
* SQLAlchemy
* Alembic

## Database

* PostgreSQL
* pgvector

## AI & Agents

* Phidata
* OpenAI Embeddings
* Gemini
* Claude
* OpenAI GPT Models

## Infrastructure

* Docker
* Docker Compose
* Nginx

## Testing

* Pytest
* Unit Testing

---

# 📂 Project Structure

```text
Personal-Finance-Analyzer/
│
├── app/
│   ├── agents/
│   │   ├── transaction_retrieval/
│   │   ├── expense_categorization/
│   │   └── budget_advisor/
│   │
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── schemas/
│   └── services/
│
├── migrations/
├── tests/
├── scripts/
├── docker/
│
├── docker-compose.yml
├── pyproject.toml
└── requirements.txt
```

---

# 🧠 Expense Categorization Pipeline

### Stage 1 — Rule-Based Matching

Fast and deterministic categorization using merchant and keyword mappings.

Example:

```text
McDonalds → food-dining
Uber → transportation
Netflix → entertainment
```

### Stage 2 — Vector Similarity Search

Uses:

```text
merchant_name + normalized_description
```

to generate embeddings.

Example:

```text
Starbucks Coffee Purchase
```

compared against previously categorized transactions.

### Stage 3 — LLM Categorization

Only uncategorized transactions are sent to the LLM, minimizing token costs.

---

# 📈 Financial Health Score

Score Range:

```text
0 - 100
```

Components:

| Metric                  | Weight |
| ----------------------- | ------ |
| Budget Adherence        | 40%    |
| Savings Rate            | 30%    |
| Fixed vs Variable Ratio | 20%    |
| Spending Trend          | 10%    |

---

# 🔐 Environment Variables

Create a `.env` file:

```env
DATABASE_URL=postgresql://user:password@localhost:5432/pfa

OPENAI_API_KEY=your_key

GOOGLE_API_KEY=your_key

ANTHROPIC_API_KEY=your_key

JWT_SECRET_KEY=your_secret
```

---

# 🚀 Local Development

### Clone Repository

```bash
git clone https://github.com/Revanth-sk06/Personal-Finance-Analyzer.git

cd Personal-Finance-Analyzer
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Start Database

```bash
docker-compose up -d
```

### Run Migrations

```bash
alembic upgrade head
```

### Start API

```bash
uvicorn app.main:app --reload
```

---

# 🧪 Running Tests

```bash
pytest
```

Run a specific suite:

```bash
pytest tests/unit/test_agents/
```

---

# 🗺️ Development Roadmap

## ✅ M1

* Architecture Design
* Database Schema
* API Specification

## ✅ M2

* FastAPI Foundation
* Docker Infrastructure
* PostgreSQL Setup

## ✅ M3

* Transaction Retrieval Agent

## ✅ M4

* Expense Categorization Agent
* pgvector Integration

## ✅ M5

* Budget Advisor Agent
* Recommendation Engine

## 🚧 M6

* REST API Layer
* WebSocket Streaming
* Integration Tests

## ⏳ M7

* Security Hardening
* Observability
* Documentation
* Production Readiness

---

# 👨‍💻 Author

**Revanth S K**

B.Tech Computer Science & Business Systems
Founder | AI Developer | Entrepreneur

GitHub: [https://github.com/Revanth-sk06](https://github.com/Revanth-sk06)

---

# 📜 License

This project is licensed under the MIT License.

````

After adding this README, also add a repository description:

> **AI-powered Personal Finance Analyzer using FastAPI, PostgreSQL, pgvector, Phidata Agents, and LLM-driven financial insights.**

And topics:

```text
fastapi
python
postgresql
pgvector
ai
llm
agentic-ai
phidata
finance
personal-finance
openai
gemini
anthropic
machine-learning
````
