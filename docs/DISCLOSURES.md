# AI Assistance and Reuse Record

Living disclosure record for the OVO Hack 48 submission. It is updated whenever a tool, model, dataset or reused asset enters the project. The final Devpost disclosure is prepared from this record by W9.

> Rules require full disclosure of AI tools and their roles, reused code/templates, and proper attribution. When in doubt, disclose.

## AI tools and roles

| Tool / model | Role in this project | Where used |
|---|---|---|
| OpenCode coding agent (SubQ Savant 1.4 Free model) | AI implementation partner: architecture proposals, contract and schema design, code, tests, documentation review | W0 foundation and assigned work packages |
| ChatGPT | Founder's planning and research collaborator: competition research, project-planning interview, concept development | Planning documents and decisions; no code imported |
| Adaption AI | Sponsor platform (hosted inference, Adaptive Data, AutoScientist) | Not used yet. If used, W7 records models, datasets, costs and any trained model here. |
| DevGrid | Founder-owned local development infrastructure: skills, repository index and engineering guidance | Consulted for skill routing; no third-party code imported |

AI tools are not human contributors. The founder remains the author and owner of the submission and is responsible for every claim in it.

## Reused code and templates

- **None imported at W0.** The project starts from a fresh git history in this repository.
- Generic open-source libraries are used as dependencies, not copied implementations. They are listed below.
- If any external snippet, template or dataset is added later, record: source URL, author, license, what was reused, and how it was modified.

## Open-source dependencies

| Dependency | License | Status |
|---|---|---|
| Python 3.10 | PSF License | Runtime |
| Pydantic | MIT | Used |
| pytest | MIT | Development |
| SQLite | Public domain | Runtime |
| FastAPI / Uvicorn | MIT / BSD-3-Clause | Declared, installed by W5 |
| React / Vite / Tailwind CSS | MIT | Planned by W6 |

Licenses are re-verified before submission.

## Data

- All current fixtures are synthetic. Names, brands and emails are invented; email examples use the reserved `.example` domain.
- No real creator, brand, talent-manager or personal contact data is included.
- No private communications, credentials or access keys are included.
- Adaption-generated data, if used, will be synthetic or authorized public data with licensing verified.

## Competition compliance notes

- All application code is written inside the authorized build window (Dec 18, 7:00 PM - Dec 20, 7:00 AM ET).
- No preexisting git history was imported and no commit timestamps are manipulated.
- The repository is public: https://github.com/AdamEddahmouni/adaptive-deal-intelligence
- Internal benchmark results are never presented as OVO Arena results.
