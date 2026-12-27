# SPI_agent

### Short Payment Investigation Agent

![Status](https://img.shields.io/badge/status-in%20development-orange)

An AI-powered investigation agent designed to automate the
analysis of short payments in accounts receivable workflows.

## Problem Statement

When a customer pays less than the invoiced amount, finance
teams must manually investigate the discrepancy by reviewing
invoices, purchase orders, shipment records, contracts and
customer communications.

This process is time-consuming and requires information
from multiple business systems.

## Proposed Solution

SPI_agent uses an AI agent to investigate payment discrepancies
by dynamically selecting tools, gathering evidence and
recommending a resolution.

The agent can recommend four possible outcomes:

- Issue a credit note
- Request the outstanding balance
- Issue a partial credit and request the remaining balance
- Escalate the case for manual investigation

All financial actions require human approval.

## Planned Features

- Automated payment extraction and invoice matching
- Autonomous investigation using LangGraph
- MCP-based business data retrieval
- Evidence-based decision-making
- Server-side business rule validation
- Human-in-the-loop approval
- Agent tracing and cost monitoring
- Comparative evaluation against baseline approaches

## Technology Stack

| Component | Technology |
|-----------|------------|
| Programming Language | Python |
| Agent Orchestration | LangGraph |
| Tool Integration | MCP / FastMCP |
| Backend | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Data Validation | Pydantic |
| User Interface | Streamlit |
| Observability | Langfuse |
| Containerisation | Docker Compose |
| CI/CD | GitHub Actions |
| Cloud Deployment | AWS |

## Investigation Workflow

1. Receive and extract payment information.
2. Match the payment against an invoice.
3. Identify payment discrepancies.
4. Create an investigation case.
5. Retrieve relevant business records through MCP tools.
6. Analyse evidence and propose a resolution.
7. Validate the proposal against business rules.
8. Submit the decision for human approval.

## Evaluation Strategy

The project will compare three approaches:

- Rule-based system
- Single-call LLM
- LangGraph agent with MCP tools

The evaluation will use 250 synthetic payment scenarios,
including 100 full payments and 150 short payments.

### Evaluation Metrics

- Decision accuracy
- Exact amount accuracy
- Incorrectly credited amounts
- Incorrectly requested amounts
- Escalation rate
- Number of investigation steps
- Token usage and cost
- Execution time

## Development Roadmap

- [ ] Project setup and database design
- [ ] Synthetic data generation
- [ ] Payment ingestion and matching
- [ ] MCP server implementation
- [ ] LangGraph agent implementation
- [ ] Business rule validation
- [ ] Human approval workflow
- [ ] Evaluation framework
- [ ] Streamlit dashboard
- [ ] Langfuse integration
- [ ] Testing and deployment
- [ ] Documentation and demo

## Limitations

This project uses synthetic business data and is intended
for learning, experimentation and evaluation of agentic
AI systems in financial workflows.

## Author

Aditya Batlawala
