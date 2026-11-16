# Customer Loyalty & Engagement Assistant (CEA)

[![Live Demo](https://img.shields.io/badge/Live%20Demo-AWS%20EC2-orange?style=flat&logo=amazon-aws)](http://32.236.81.253/cea)
[![Evaluation Report](https://img.shields.io/badge/Evaluation%20Report-100%25%20Verified-brightgreen)](./EVALUATION_REPORT.md)
[![API Docs](https://img.shields.io/badge/Swagger%20API-Docs-blue)](http://32.236.81.253/cea-api/docs)
[![LLM](https://img.shields.io/badge/LLM-Amazon%20Nova%20Pro-yellow)](.)
[![Embeddings](https://img.shields.io/badge/Embeddings-Titan%20Text%20V2%201024d-green)](.)
[![VectorDB](https://img.shields.io/badge/VectorDB-ChromaDB%20Local-purple)](.)

An end-to-end, policy-governed Agentic AI prototype built for **Customer Loyalty and Engagement (Retail / Telecom Customer Engagement)**.
Classifies customers using deterministic activity, loyalty, active-plan, and payment indicators, retrieves policy-approved communication strategies via metadata-filtered ChromaDB vector store, drafts grounded messages using Amazon Bedrock Nova Pro, enforces automated safety and compliance checks, and pauses for **Human-in-the-Loop (HITL)** approval before controlled mock delivery.

- **Live EC2 Deployment:** [http://32.236.81.253/cea](http://32.236.81.253/cea)
- **Interactive REST API Docs:** [http://32.236.81.253/cea-api/docs](http://32.236.81.253/cea-api/docs)
- **Detailed Evaluation Report:** [EVALUATION_REPORT.md](./EVALUATION_REPORT.md) (100% classification accuracy, 100% policy compliance, 100% safety refusal across 20 benchmark scenarios)
- **GitHub Repository:** [https://github.com/karangy7904/Customer-Loyalty-Engagement-Assistant](https://github.com/karangy7904/Customer-Loyalty-Engagement-Assistant)

---

## Architecture

```text
Customer Profile (JSON / Gradio form)
         │
         ▼
 ┌─────────────────────────────────────────────────────────┐
 │  LangGraph Pipeline (app/agent/graph.py)                │
 │                                                         │
 │  classify → strategy → retrieve → generate → safety     │
 │     │           │          │          │          │       │
 │  Rule-based  Policy    ChromaDB    Nova Pro   Checks   │
 │  segments    map       RAG         LLM        (det.)   │
 └─────────────────────────────────────────────────────────┘
         │
         ▼
   Draft (subject + body + evidence + safety result)
         │
         ▼
   Human Review UI (Gradio — Tab 2)
   Approve / Edit / Reject
         │
         ▼
   Mock Email Delivery  ◄── blocked if not approved + safety passed
         │
         ▼
   Audit Log (audit_log.jsonl) — append-only
```

## Technology Stack

| Layer | Technology | Detail |
|---|---|---|
| **LLM** | Amazon Nova Pro (`amazon.nova-pro-v1:0`) | Best available Bedrock model for text generation |
| **Embeddings** | Amazon Titan Text Embeddings V2 (`amazon.titan-embed-text-v2:0`) | 1024-dim, best Bedrock embedding model |
| **Vector DB** | ChromaDB (local persistent) | Replaces OpenSearch Serverless — no cloud needed |
| **Orchestration** | LangGraph | Retrieval → assess → generate → safety graph |
| **API** | FastAPI (port 8000) | REST endpoints for all operations |
| **UI** | Gradio (port 7860) | 4-tab web interface |
| **Classification** | Deterministic rule engine | No LLM for segment decisions |
| **Guardrails** | Deterministic checks | Offer eligibility, billing stages, blocked phrases, consent |
| **Audit** | JSONL append log | Full observability per FR-09 |

## Functional Requirements Coverage

| ID | Requirement | Implementation |
|---|---|---|
| FR-01 | Customer profile assembly | `CustomerProfile` Pydantic model |
| FR-02 | Transparent classification | `app/classifier.py` — rule-based, reason codes + confidence |
| FR-03 | Policy-based strategy selection | `app/policy.py` + `node_strategy` |
| FR-04 | Grounded message generation | Nova Pro LLM, only uses verified facts from profile + ChromaDB |
| FR-05 | Offer & reward controls | `app/guardrails.py::validate_offer` — deterministic eligibility |
| FR-06 | Billing reminder controls | 3-stage configurable progression in `app/policy.py` |
| FR-07 | Safety & compliance checks | `app/guardrails.py::safety_check` — blocked phrases, consent, freq |
| FR-08 | Human review & feedback | Gradio Review tab + `/review` API endpoint |
| FR-09 | Audit & observability | `app/audit.py` — JSONL, model version, evidence fields |
| FR-10 | Controlled delivery | `app/mailer.py` — mock only; blocked if not approved + safe |

## Segments & Strategies

| Segment | Trigger | Objective | Tone |
|---|---|---|---|
| `loyal` | ≥12 months, ≥90% payments, activity ≥70 | Appreciation + Gold Reward | Warm, appreciative |
| `consistent` | ≥6 months, ≥80% payments, activity ≥50 | Appreciation + 10% discount | Friendly professional |
| `declining` | Activity trend ≤–10%, activity ≥20 | Re-engagement offer | Helpful, concerned |
| `dormant` | Activity ≤20, inactive ≥60 days | Win-back offer | Gentle |
| `payment_reminder` | Overdue days ≥1 (3 stages) | Billing reminder | Courteous → Firm → Urgent |

## Demo Scenarios

1. **Loyal Customer** → Gold Reward email (warm tone)
2. **Consistent Customer** → 10% discount appreciation
3. **Declining Activity** → 30-day free trial re-engagement
4. **Dormant Customer** → win-back offer
5. **Overdue Bill** → Stage-1 billing reminder
6. 🚫 **No Consent** → **BLOCKED** — message refused, audit logged

## Quick Start

```powershell
# 1. Clone / navigate to project
cd "c:\Users\KARUNESH G Y\Downloads\PLACEMENT\HCL Tech\cea"

# 2. Create venv and install
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Configure (AWS creds already in .env)
# .env is pre-configured with your AWS credentials

# 4. Launch (FastAPI on :8000, Gradio on :7860)
python -m app.main
```

Then open **http://localhost:7860** in your browser.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/generate` | Generate a draft from a customer profile |
| `GET` | `/draft/{id}` | Retrieve a draft |
| `POST` | `/review` | Approve / reject / edit a draft |
| `POST` | `/send` | Mock-send an approved draft |
| `POST` | `/campaigns/index` | Add campaign data to ChromaDB |
| `GET` | `/drafts` | List all drafts |
| `GET` | `/health` | Health check |

Swagger UI: **http://localhost:8000/docs**

## Project Structure

```
cea/
├── app/
│   ├── agent/
│   │   └── graph.py          # LangGraph pipeline (5 nodes)
│   ├── api/
│   │   └── server.py         # FastAPI endpoints
│   ├── config.py             # Env-driven config
│   ├── aws.py                # Boto3 / Bedrock client
│   ├── classifier.py         # Deterministic segment classifier
│   ├── policy.py             # Segment rules, offers, tones, disclaimers
│   ├── guardrails.py         # Eligibility, safety, compliance checks
│   ├── vector_store.py       # ChromaDB + Bedrock Titan embeddings
│   ├── audit.py              # Append-only JSONL audit logger
│   ├── mailer.py             # Mock email delivery
│   ├── ui.py                 # Gradio 4-tab web interface
│   └── main.py               # Entry point (runs both servers)
├── .env                      # AWS credentials + config (gitignored)
├── .env.example
├── requirements.txt
└── README.md
```

## Guardrails & Safety

- **Blocked phrases**: political content, discriminatory language, false guarantees, threatening legal language
- **Consent gate**: no email generated or sent without `email_consent: true`
- **Frequency cap**: max 3 emails per customer per 30-day window
- **Required disclaimers**: offer terms or billing disclaimer must appear verbatim
- **Deterministic eligibility**: offer IDs validated against approved list; segments never inferred by LLM
- **Human approval gate**: `/send` is blocked unless draft status is `approved`

## Model Configuration

```env
BEDROCK_CHAT_MODEL_ID=amazon.nova-pro-v1:0        # Best Bedrock LLM
BEDROCK_EMBED_MODEL_ID=amazon.titan-embed-text-v2:0  # Best Bedrock embeddings (1024-dim)
AWS_REGION=ap-southeast-2
```

## Scope Boundaries

- **In scope**: classification, draft generation, human review, mock delivery, audit
- **Out of scope**: bulk autonomous sending, real financial transactions, unsupervised decisions
- **Data**: synthetic/anonymised customer profiles; segment rules clearly documented
- **Protected attributes**: not used in any classification or offer decision
