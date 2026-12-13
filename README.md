# Quantum Supplier Compass

### Mapping Post-Quantum Cryptography Readiness Across Supplier Networks

**Quantum Supplier Compass** is a supplier-network intelligence platform designed to help organizations identify, assess, and prioritize quantum-computing-related cryptographic risks across their supply chains.

As quantum computing advances, widely used public-key cryptographic systems may become vulnerable to future quantum attacks. Organizations need visibility into their suppliers' cryptographic readiness, especially when critical services depend on multiple layers of third-party partners.

Quantum Supplier Compass transforms fragmented supplier evidence into an actionable network-level readiness assessment.

**Live Demo:** [Add your Vercel deployment URL]

**Backend API:** https://qrypton-api.onrender.com

**Repository:** https://github.com/shreyach52/quantum-supplier-compass

---

## The Problem

Organizations increasingly depend on interconnected supplier networks. However, assessing Post-Quantum Cryptography (PQC) readiness across these networks is challenging because:

- Supplier cryptographic information is often incomplete or unavailable.
- Traditional security assessments focus on individual organizations rather than interconnected dependencies.
- Public TLS scans alone cannot establish an organization's complete cryptographic readiness.
- Unverified supplier claims can create misleading confidence.
- A vulnerability in one supplier can introduce risks across downstream dependencies.

Organizations therefore need a way to assess not just individual suppliers, but the potential impact of cryptographic weaknesses across their entire partner network.

## Our Solution

Quantum Supplier Compass provides a network-oriented approach to quantum-readiness assessment.

The platform combines supplier information, cryptographic evidence, risk assessment, confidence estimation, and dependency analysis to help organizations:

- Visualize interconnected supplier networks.
- Identify suppliers requiring priority attention.
- Assess cryptographic readiness using available evidence.
- Understand uncertainty caused by missing or incomplete evidence.
- Identify which additional evidence would be most valuable.
- Explore hypothetical migration timelines and PQC mandates.
- Evaluate the stability of supplier rankings under changing assumptions.

The objective is to support informed, evidence-driven PQC migration planning.

---

## Key Features

### 1. Supplier Network Visualization
- Interactive supplier network representation.
- Visibility into supplier relationships and dependencies.
- Identification of important suppliers across network tiers.
- Network-level risk exploration.

### 2. Quantum Readiness Assessment
- Supplier-level risk assessment.
- Confidence-aware evaluation.
- Evidence-based assessment explanations.
- Identification of missing cryptographic evidence.
- Prioritization of suppliers requiring attention.

### 3. Evidence Intelligence
The platform works with multiple evidence categories:

- Public TLS scan results.
- Supplier attestations.
- Security questionnaires.
- Contract-related evidence.

It distinguishes between available evidence and missing information instead of assuming that a lack of evidence means a supplier is secure.

### 4. Ask Next — Value of Information
Identifies which additional evidence requests could provide the greatest reduction in uncertainty.

This helps organizations prioritize evidence collection instead of requesting every possible document from every supplier.

### 5. Downstream Risk Analysis
Explores how supplier dependencies can influence downstream organizations and highlights the potential impact of upgrading individual suppliers.

### 6. Scenario Analysis
Supports what-if exploration through configurable assumptions, quantum-readiness timelines, and migration mandates.

Organizations can examine how different scenarios affect supplier assessments and rankings.

### 7. Benchmarking and Sensitivity Analysis
Includes benchmarking against alternative assessment approaches and evaluates how stable supplier rankings remain under changes in model assumptions.

### 8. Supplier Attestation Portal
Provides an offline-capable supplier attestation interface for submitting readiness information and evidence.

---

## Technical Architecture

The project follows a modular architecture consisting of a frontend, backend, assessment engine, and benchmarking subsystem.

| Component | Technology | Responsibility |
|---|---|---|
| Frontend | React, TypeScript, TanStack Start | Dashboard and visualization |
| UI | Tailwind CSS, shadcn/ui, Recharts | Interface and charts |
| Backend | Python, FastAPI | API and application services |
| Data Models | Pydantic | Structured data contracts |
| Assessment Engine | Python, NumPy | Supplier risk assessment |
| Benchmarking | Python | Model evaluation and calibration |
| Deployment | Vercel, Render | Frontend and backend hosting |

### Architecture Overview

```text
                USER
                  |
                  v
       React + TypeScript Frontend
                  |
                  | REST API
                  v
           FastAPI Backend
                  |
          +-------+-------+
          |       |       |
          v       v       v
        Network Evidence Scenario
          |       |       |
          +-------+-------+
                  |
                  v
        Supplier Assessment Engine
                  |
          +-------+-------+
          |               |
          v               v
    Risk Assessment   Confidence Analysis
          |               |
          +-------+-------+
                  |
                  v
       Rankings and Recommendations
                  |
                  v
          Frontend Dashboard
```

## Post-Quantum Cryptography Context

The project considers the transition towards post-quantum cryptographic standards published by NIST.

Relevant standards include:

| Standard | Algorithm | Purpose |
|---|---|---|
| FIPS 203 | ML-KEM | Key encapsulation |
| FIPS 204 | ML-DSA | Digital signatures |
| FIPS 205 | SLH-DSA | Hash-based digital signatures |

These standards provide the cryptographic context for evaluating supplier migration readiness.

---

## Project Structure

```text
quantum-supplier-compass/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── models/
│   │   ├── routes/
│   │   ├── services/
│   │   └── templates/
│   │
│   ├── engine/
│   ├── data/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
│
├── person_b/
│   ├── generator.py
│   ├── scanner.py
│   ├── benchmark.py
│   ├── calibration.py
│   ├── coverage_analysis.py
│   ├── metrics.py
│   ├── outputs/
│   └── tests/
│
├── public/
│
├── src/
│   ├── components/
│   ├── data/
│   ├── hooks/
│   ├── lib/
│   └── routes/
│
├── package.json
├── vite.config.ts
└── README.md
```

---

## Getting Started

### Prerequisites

- Node.js and npm
- Python 3
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/shreyach52/quantum-supplier-compass.git

cd quantum-supplier-compass
```

### 2. Set Up the Frontend

Install dependencies:

```bash
npm install
```

Create a `.env.local` file in the project root:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Start the development server:

```bash
npm run dev
```

### 3. Set Up the Backend

Open another terminal:

```bash
cd backend
```

Create and activate a virtual environment:

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the FastAPI server:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The backend API will be available at:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

Health check:

```text
http://localhost:8000/health
```

---

## API End
