# Campus Helpdesk Multi-Agent Assistant (RAG + CrewAI + LangGraph + A2A + n8n)

A working Multi-Agent System with Retrieval-Augmented Generation (RAG) built for **Problem Statement 1: Campus Helpdesk Assistant** (Northbridge Institute of Technology). It answers student queries on **attendance**, **examinations**, **tuition fees**, and **library rules** using indexed college policy PDFs while demonstrating distinct agent roles, cross-process A2A communication, circular conflict detection, LangGraph conditional routing with persistent Human-in-the-Loop (HITL) approval/rejection, n8n workflow automation, and IMAP-verified email delivery.

---

## 1. Problem Statement & Core Capabilities

College rules often evolve across academic handbooks and subsequent circulars issued by different offices (Academic Council, Controller of Examinations, Dean of Academics, Chief Librarian, Finance Office). Automated helpdesks must:
1. Ground every rule in retrieved institutional documents with exact **source PDF, page number, and section** citations.
2. Consult an independent **Policy Specialist** over the **A2A (Agent-to-Agent) protocol** in a separate OS process.
3. Reconcile **superseding circulars** (temporal amendments) and flag **unresolved inter-office conflicts** or **missing evidence**.
4. Pause at a **Human-in-the-Loop (HITL)** staff approval gate for unresolved conflicts, missing evidence, and exceptional petitions (medical condonations, fee waivers/refunds).
5. Trigger intake, log outcomes, and dispatch **staff-approved** emails through **n8n**, then **verify real inbox receipt via IMAP**.

---

## 2. Agent Roles & Responsibilities

| Agent | Framework & Process | Responsibilities |
| :--- | :--- | :--- |
| **1. Enquiry Agent** (`Campus Helpdesk Enquiry Coordinator`) | CrewAI inside LangGraph (`enquiry_node`, FastAPI process `:8000`) | Triages student enquiries (`attendance`, `examinations`, `fees`, `library`, or `out_of_scope`), runs initial Hybrid RAG search (`CampusRetriever`), detects exception intent, and prepares a structured specialist consultation brief. |
| **2. Policy Specialist Agent** (`Senior Campus Policy Specialist`) | CrewAI inside standalone **A2A Protocol Server** (`src/a2a_specialist/server.py`, separate OS process `:8001`) | Reachable via `a2a-sdk` JSON-RPC (`SendMessage` + Agent Card `/.well-known/agent-card.json`). Runs deep RAG cross-checks, compares effective dates and issuing offices, classifies circular conflicts (`superseded_amendment` vs `unresolved_inter_office_conflict`), checks exceptional petitions & missing evidence, and returns validated citations. |
| **3. Response Reviewer Agent** (`Campus Response Reviewer & Compliance Auditor`) | CrewAI inside LangGraph (`reviewer_node`, FastAPI process `:8000`) | Audits the Policy Specialist's A2A output against retrieved passages, ensures inline `[Filename.pdf, Page X, Section Y]` citations and `Sources Cited:` block are present, enforces mandatory HITL escalation guardrails, and routes the state in LangGraph. |

---

## 3. Architecture & Workflow Diagram

![Campus Helpdesk Architecture](docs/workflow_diagram.png)

```mermaid
flowchart LR
    U["Student / Streamlit UI (:8501)"] -->|"Submit Enquiry"| N1["n8n Intake Webhook\nPOST /webhook/campus-enquiry"]
    N1 -->|"POST /api/enquiries"| LG1["LangGraph: enquiry_node\n(CrewAI Enquiry Agent + Hybrid RAG)"]
    LG1 -->|"A2A JSON-RPC SendMessage\nhttp://127.0.0.1:8001"| A2A["Separate-Process A2A Server\n(CrewAI Policy Specialist + RAG)"]
    A2A -->|"Agent Card + Task Artifacts"| LG2["LangGraph: reviewer_node\n(CrewAI Response Reviewer)"]
    LG2 -->|"Unresolved Conflict /\nMissing Evidence"| E1["escalate_triage_node"]
    LG2 -->|"Exceptional Petition"| E2["exceptional_triage_node"]
    LG2 -->|"Standard Grounded Match"| E3["standard_prepare_node"]
    E1 --> HITL["LangGraph HITL Interrupt\n(SqliteSaver Checkpoint)"]
    E2 --> HITL
    E3 -->|"Sign-off (or auto if configured)"| HITL
    HITL -->|"Staff Approved\nCommand(resume)"| N2["n8n Decision Webhook\nLog Outcome + Gmail SMTP"]
    HITL -->|"Staff Rejected\nCommand(resume)"| N3["n8n Decision Webhook\nLog Rejection (No Email)"]
    N2 -->|"Verify Delivery"| IMAP["IMAP SSL Inbox Verifier\n(Checks Message-ID & Body)"]
```

### Technology Stack
- **Collaborating Agents**: `crewai` (`>=1.15.0`)
- **Orchestration, Routing & HITL State**: `langgraph` (`>=1.2.0`) + `langgraph-checkpoint-sqlite` (`SqliteSaver`) + `campus_cases.sqlite`
- **Cross-Process Agent Protocol**: `a2a-sdk[http-server]` (`>=1.4.0`, Protocol v1.0 JSON-RPC + Agent Card)
- **RAG Pipeline**: `pdfplumber` page/section parser + `ollama/nomic-embed-text` dense embeddings stored in SQLite/NumPy + `rank-bm25` Hybrid Reciprocal Rank Fusion (RRF)
- **Workflow Automation & Email**: Docker `n8n` (`n8n/campus_helpdesk_workflow.json`) with Gmail SMTP node + Python `imaplib` IMAP SSL receipt verification
- **Backend & Optional GUI**: `fastapi` + `uvicorn` (`:8000`) and `streamlit` (`:8501`)
- **LLM**: Local Ollama (`llama3.2:latest`, configurable to OpenAI or Gemini in `.env`)

---

## 4. Sample Campus Policy Documents (`data/documents/`)

Generated via [`data/generate_sample_pdfs.py`](data/generate_sample_pdfs.py):

| Document | Code & Date | Issuing Authority | Key Contents & Test Purpose |
| :--- | :--- | :--- | :--- |
| [`Academic_Regulations_Handbook_2025.pdf`](data/documents/Academic_Regulations_Handbook_2025.pdf) | `HANDBOOK-2025` (2025-08-01) | Academic Council | 4-page base policy covering Attendance (pp. 1), Examinations (pp. 2), Tuition Fees & Refunds (pp. 3), and Library Rules (pp. 4). |
| [`Circular_Library_Update_2026_01.pdf`](data/documents/Circular_Library_Update_2026_01.pdf) | `LIB/2026/01` (2026-01-18) | Chief Librarian | **Supersedes Handbook §4.1–4.2**: raises UG limit to 6 books (14 days), PG to 8 books (21 days), adds 2-day grace + INR 10/day fine. |
| [`Circular_Fee_Installment_Scholarship_2026_01.pdf`](data/documents/Circular_Fee_Installment_Scholarship_2026_01.pdf) | `FIN/2026/01` (2026-01-25) | Finance & Accounts Office | 2-installment tuition option, 45-day scholarship deferment, and mandatory Staff approval for refunds > INR 10,000. |
| [`Circular_Attendance_Amendment_2026_02.pdf`](data/documents/Circular_Attendance_Amendment_2026_02.pdf) | `AC/2026/02` (2026-02-10) | Academic Council & Registrar | **Supersedes Handbook §1.2–1.3**: raises theory medical condonation floor to 70% (7-day certificate window) and bars routine lab condonation (<75% detained unless VC/Dean waiver). |
| [`Circular_Exam_Controller_2026_03.pdf`](data/documents/Circular_Exam_Controller_2026_03.pdf) | `COE/2026/03` (2026-03-05) | Controller of Examinations | **Amends Handbook §2.2–2.3**: late exam fee INR 1,500 (no counter waivers) and caps supplementary backlog exams at **2 papers**. |
| [`Circular_Dean_Academics_2026_03B.pdf`](data/documents/Circular_Dean_Academics_2026_03B.pdf) | `DA/2026/03B` (2026-03-08) | Dean of Academics | **Intentional Inter-Office Conflict with `COE/2026/03`**: grants accredited internship/competition students **100% late-fee waiver** and up to **4 supplementary papers** without rescinding `COE/2026/03`. |

---

## 5. Setup, Dependencies & Configuration

### Prerequisites
- Python 3.12+
- [Ollama](https://ollama.com/) running locally (`llama3.2:latest` and `nomic-embed-text`) — or an OpenAI / Gemini API key
- Docker Desktop (for running local `n8n`)
- A Gmail account with 2FA enabled + a **Gmail App Password** for real SMTP dispatch & IMAP verification

### 1. Python Virtual Environment & Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

> **Windows Note:** Always invoke tools via `.\.venv\Scripts\python.exe -m ...` (e.g., `-m pip`, `-m uvicorn`, `-m streamlit`, `-m pytest`) to avoid Windows Application Control blocking generated `.exe` script shims.

### 2. Pull Local Ollama Models
```powershell
ollama pull llama3.2:latest
ollama pull nomic-embed-text
```

### 3. Environment Configuration (`.env`)
Copy [`.env.example`](.env.example) to `.env` and populate your real local settings (**never commit `.env`**):
```powershell
Copy-Item .env.example .env
```
Key variables in `.env`:
- `LLM_PROVIDER=ollama` (`ollama` | `openai` | `gemini`)
- `OLLAMA_MODEL=llama3.2:latest`, `OLLAMA_EMBED_MODEL=nomic-embed-text`
- `A2A_SERVER_URL=http://127.0.0.1:8001`
- `BACKEND_URL=http://127.0.0.1:8000`
- `N8N_ENQUIRY_WEBHOOK_URL=http://127.0.0.1:5678/webhook/campus-enquiry`
- `N8N_DECISION_WEBHOOK_URL=http://127.0.0.1:5678/webhook/campus-decision`
- `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `TEST_INBOX_EMAIL`

### 4. Generate Sample PDFs & Build RAG Index
```powershell
.\.venv\Scripts\python.exe data/generate_sample_pdfs.py
.\.venv\Scripts\python.exe -c "from src.rag.ingestion import ingest_documents; print(ingest_documents(True))"
```

---

## 6. Running the Application & n8n Workflow

### Step A: Start n8n in Docker & Import Workflow
```powershell
docker compose -f n8n/docker-compose.yml up -d
```
1. Open `http://127.0.0.1:5678` in your browser and complete local n8n owner setup.
2. Import [`n8n/campus_helpdesk_workflow.json`](n8n/campus_helpdesk_workflow.json).
3. Open the **`Send Email (Gmail SMTP)`** node, create an SMTP credential:
   - **Host**: `smtp.gmail.com` | **Port**: `587` | **SSL/TLS**: Off (STARTTLS)
   - **User**: your `GMAIL_USER` | **Password**: your 16-char `GMAIL_APP_PASSWORD`
4. **Activate** (Publish) the workflow in n8n so both webhooks (`/webhook/campus-enquiry` and `/webhook/campus-decision`) are live.

### Step B: Start All Python Services (Separate Processes)
Run [`scripts/start_all.ps1`](scripts/start_all.ps1) or launch each service in its own terminal:
```powershell
# Terminal 1: Separate-process A2A Policy Specialist Server (Port 8001)
.\.venv\Scripts\python.exe -m src.a2a_specialist.server

# Terminal 2: FastAPI Backend & LangGraph Orchestrator (Port 8000)
.\.venv\Scripts\python.exe -m src.backend.api

# Terminal 3: Streamlit Web UI (Port 8501)
.\.venv\Scripts\python.exe -m streamlit run src/ui/app.py --server.port 8501
```

### Step C: Run Tests & Automated E2E Demo
```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/
.\.venv\Scripts\python.exe scripts/run_e2e_demo.py
```

### Option 2: Run the Entire Stack in Docker (`docker-compose.yml`)
Uses [`Dockerfile`](Dockerfile) and [`docker-compose.yml`](docker-compose.yml) to run `a2a-specialist` (`:8001`), `backend` (`:8000`), `streamlit-ui` (`:8501`), and `n8n` (`:5678`) in separate containers:
1. Ensure Docker Desktop is running and stop any local Python servers occupying ports `8000`, `8001`, or `8501`.
2. Copy `.env.example` to `.env` and fill your SMTP/IMAP (Gmail App Password or Ethereal test inbox) and LLM settings.
3. If using your host Windows Ollama from containers, allow host-gateway access (`$env:OLLAMA_HOST="0.0.0.0:11434"`, restart Ollama) — or include the bundled Ollama container with `--profile ollama`.
4. Build and start all services:
   ```powershell
   docker compose up -d --build
   ```
5. Open n8n at `http://127.0.0.1:5678`, import [`n8n/campus_helpdesk_workflow.json`](n8n/campus_helpdesk_workflow.json), attach SMTP credentials to the `Send Email (Gmail SMTP)` node, and **Publish/Activate** the workflow.
6. Open the Streamlit UI at `http://localhost:8501`.

---

## 7. Evidence of Execution

Full JSON execution traces and n8n webhook JSONL logs from the latest Docker + n8n + IMAP live run are stored under [`docs/evidence/`](docs/evidence):
- **RAG Citations, Temporal Amendment Resolution & IMAP Verified Email**: [`1_library_superseded_amendment.json`](docs/evidence/1_library_superseded_amendment.json) (`ENQ-20261221-7EAF54`, A2A task `0930fb8a-ed61-486b-8fda-1111fd1d6bc2`, `8562.6 ms`) — reconciles `Academic_Regulations_Handbook_2025.pdf` vs `Circular_Library_Update_2026_01.pdf` (`Page 1, Sections 1 & 2`), completes HITL approval, sends SMTP email via n8n (`<8ec63a79-1724-51f2-ee20-084247026323@ethereal.email>`), and verifies `INBOX` receipt via IMAP (`verified=True`).
- **Unresolved Inter-Office Conflict, Staff Approval & IMAP Verified Email**: [`2_exam_circular_conflict.json`](docs/evidence/2_exam_circular_conflict.json) (`ENQ-20261221-E8ABE4`, A2A task `ab79eb79-a5fd-47f3-9077-e4372615ef93`, `7311.83 ms`, `6` citations) — flags unresolved conflict between `COE/2026/03` and `DA/2026/03B`, pauses at `awaiting_human_approval`, resumes on Dean Academics approval, sends SMTP email (`<d3ed1e01-f658-5566-ab87-f33da1238b3c@ethereal.email>`), and verifies `INBOX` receipt via IMAP (`uid: "2"`, `verified=True`).
- **Exceptional Case Escalation & Staff Rejection (Held in n8n)**: [`3_attendance_exceptional_reject.json`](docs/evidence/3_attendance_exceptional_reject.json) (`ENQ-20261221-F06C94`, A2A task `d0d2ddaa-7b6e-4903-8943-1edd19a1ff02`, `10064.8 ms`) — routes to `escalate_exceptional` (`AC/2026/02`, `2` handbook citations), logs staff rejection (`rejected_logged`) in n8n outcomes with `email_sent: false`.
- **Missing Evidence Escalation**: [`4_missing_evidence.json`](docs/evidence/4_missing_evidence.json) (`ENQ-20261221-74CC0E`, A2A task `dc632742-96c3-46f9-87a9-618298da7ad3`, `124.47 ms`) — returns zero supporting documents (`Citations: 0`), logs intake in n8n, and routes to `escalate_conflict_or_missing` (`awaiting_human_approval`) without hallucinating policy rules.
- **n8n Intake & Decision Outcome Logs**: [`n8n_intake_log.jsonl`](docs/evidence/n8n_intake_log.jsonl) (`4` webhook intake records) and [`n8n_outcomes_log.jsonl`](docs/evidence/n8n_outcomes_log.jsonl) (`2` `human_approved_dispatch` records with SMTP Message-IDs and `1` `human_rejected_hold` record).
- **Workflow Architecture Diagram**: [`docs/workflow_diagram.png`](docs/workflow_diagram.png) and [`docs/workflow_diagram.svg`](docs/workflow_diagram.svg).
