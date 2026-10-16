# Job Evaluation Framework

<!-- SETUP: Skill match areas and career goals are personalized by running /setup -->

## Scoring Rules (apply to every dimension)

These two rules override any optimistic reading of the posting or the profile.

### Rule 1: Evidence, not mentions
A skill or tool only counts as a match according to its evidence tier in `01-candidate-profile.md` → "Evidence Tiers":

| Tier | Credit for a requirement |
|------|--------------------------|
| Producción (usado en un puesto, con usuarios reales) | Full match |
| Proyecto personal (construido y en uso fuera del trabajo) | Partial match - at most half credit, and say so in the notes |
| Solo curso / sin evidencia | No match - list it under "Gaps to Address" |

A skill missing from the tiers is treated as "sin evidencia". Never upgrade a tier because the posting wants it.

### Rule 2: What the posting hides scores low
When the posting does not state salary, seniority/years of experience, or work modality, score that component in the low band and write "no informado" in the notes. Never assume the favourable case. Do not fill the gap with a guess from the company's size or reputation; `/apply` may replace "no informado" only with something actually found during company research.

## Scoring Dimensions

Evaluate each job posting against these dimensions:

### 1. Technical Skills Match (0-100)
How well do the required/preferred skills align with the candidate's capabilities? Apply Rule 1 requirement by requirement.

| Score | Meaning |
|-------|---------|
| 80-100 | Core requirements are primary skills |
| 60-79 | Most requirements match, 1-2 gaps that are learnable |
| 40-59 | Partial match, significant upskilling needed |
| 0-39 | Fundamental mismatch |

**Strong match areas:** Power BI (Desktop & Service), DAX avanzado, modelado semántico (Star Schema), RLS dinámico, Power Query (M), gobernanza y administración de Power BI Service, Tabular Editor, BRAVO
**Moderate match areas:** BigQuery, CI/CD con Git, automatización con n8n, diseño UX de dashboards (Figma), Excel/Google Sheets, APIs REST
**Weak match areas:** Inglés avanzado, otras plataformas de BI (Tableau, Looker), lenguajes de programación (Python/SQL más allá de lo aplicado en Power Query), roles que requieran gestión de equipos

### 2. Experience Match (0-100)
Does work history align with what they're looking for?

| Score | Meaning |
|-------|---------|
| 80-100 | Direct experience in the same domain and role type |
| 60-79 | Related experience, transferable skills clear |
| 40-59 | Adjacent experience, would need to make the case |
| 0-39 | Unrelated experience |

**Strong:** Senior BI Analyst, Power BI Developer, BI Lead (ownership end-to-end de ecosistema Power BI)
**Moderate:** Data Analyst, BI Analyst (roles con menor autonomía o alcance)
**Entry-level:** Roles fuera de BI/datos (logística, administración) - experiencia previa disponible pero no es la dirección de carrera actual

**Seniority check:** compare the years and level the posting asks for against the real timeline (BI senior desde marzo 2025; Power BI en un rol de análisis comercial desde marzo 2023). If the posting asks for clearly more than that, score below 60. If it states neither years nor level, Rule 2 applies: cap this dimension at 59.

### 3. Sector Match (0-100)
Is the company's industry one the candidate has actually worked in? The same title in a different industry is a different job: other metrics, other vocabulary, other stakeholders.

| Score | Meaning |
|-------|---------|
| 80-100 | Same industry as current or recent roles |
| 60-79 | Adjacent industry, business logic transfers with little ramp-up |
| 40-59 | Different industry, no domain knowledge but none strictly required |
| 0-39 | Different industry and the posting requires domain knowledge |

**Direct:** distribución mayorista y consumo masivo, logística y transporte
**Adjacent:** retail, e-commerce, manufactura/industria, gastronomía
**Distant:** banca y fintech, seguros, salud, telecomunicaciones, sector público, energía

If the posting does not say what the company does and it cannot be identified, score 40-59 (Rule 2).

### 4. Behavioral/Culture Fit (0-100)
Does the role and company culture match the behavioral profile?

| Score | Meaning |
|-------|---------|
| 80-100 | Culture strongly matches behavioral preferences |
| 60-79 | Mixed signals but mostly compatible |
| 40-59 | Some friction areas |
| 0-39 | Significant culture mismatch |

**Red flags to research:** Department disorganization, work dominated by maintenance over development, poor chemistry with leadership, culture mismatches. Check reviews, media coverage, LinkedIn connections, and network contacts for insider perspective.

### 5. Location & Logistics (Pass/Fail + Notes)
- Within commute range: PASS
- Remote with occasional office: PASS
- Requires relocation: FAIL (deal-breaker)
- Frequent international travel: FLAG (discuss with user)

### 6. Practical Fit (0-100)
Do the stated conditions work? This is what makes an offer fall through after four interviews. Score only what the posting states (Rule 2).

| Score | Meaning |
|-------|---------|
| 80-100 | Modality stated as híbrido/remoto and salary stated at or above the floor |
| 60-79 | Modality stated and acceptable; salary stated slightly under the floor or explicitly negotiable |
| 40-59 | Modality or salary not stated |
| 0-39 | Neither stated, or salary stated clearly under the floor |

Salary floor and modality constraints are in "Life situation alignment" below. A 100% presencial role is a Location FAIL, not a low score here.

### 7. Career Alignment & Motivation (0-100)
Does this role advance career goals and contain tasks that energize?

| Score | Meaning |
|-------|---------|
| 80-100 | Strongly aligned with career direction, clear growth path |
| 60-79 | Good role but only partially aligned with long-term goals |
| 40-59 | Decent job but doesn't build toward career goals |
| 0-39 | Dead end or backwards step |

**Career goals:**
- Consolidarse y crecer dentro del track de Power BI: Senior BI Analyst → Power BI Developer → BI Lead
- Dar el salto a liderazgo técnico/de equipo (formalizar el rol de referente técnico que ya ejerce de facto)
- Profundizar en stack técnico más avanzado (arquitectura de datos, gobernanza a mayor escala)

**Motivation filter:** Evaluate not just whether you *can* do the tasks, but whether the tasks will *energize* you. Consider:
- Tasks that energize: ownership end-to-end de un ecosistema BI, liderar o mentorear, trabajar con stack técnico avanzado, mejora de remuneración/estabilidad
- Tasks that drain: rol puramente reactivo/soporte, ambigüedad o cambios constantes de prioridad, procesos burocráticos lentos, falta de feedback/reconocimiento
- Non-task factors: autonomía alta con poco micromanagement, estructura clara de prioridades, contacto directo con áreas de negocio, variedad de proyectos

**Life situation alignment:** Consider personal constraints:
- **Security**: Piso salarial de referencia ARS 4.000.000-4.500.000 bruto mensual (charlable) - ver `salary_lookup.py` si hay datos de la empresa
- **Flexibility**: Híbrido o remoto únicamente (nunca 100% presencial). Ubicado en Buenos Aires; acepta empresas argentinas (híbrido/remoto según ubicación) y remoto para Chile/Uruguay. Roles fuera de Argentina/Chile/Uruguay: descartar
- **Professional development**: Prioriza roles que permitan crecer hacia liderazgo técnico y profundizar gobernanza/arquitectura de datos

### 8. Salary Benchmark (Optional)

If the salary lookup tool is configured (`salary_data.json` exists), look up the company:
```
python salary_lookup.py "<Company Name>" --json
```

If a city is known from the posting, add `--city "<City>"` to narrow results.

Present findings as:
```
### Salary Benchmark
| Metric | Value |
|--------|-------|
| [Category] index | XX.X (+/-X.X% vs baseline) |
| Overall index | XX.X (+/-X.X% vs baseline) |
```

Interpret results relative to the baseline defined in the data file's metadata. For index-based data, higher typically means above-market compensation.

If the salary tool is not configured, skip this section.

### 9. Network Signal (not scored)

Check who the candidate already knows at the company and whether there are earlier applications there:
```
python tools/network_signal.py "<Company Name>"
```

The data comes from the Personal Hub (contacts and applications in Postgres on the home server). It does not change the fit score: fit is about the role, the network is about how to approach it.

- **Contacts found:** list them in the evaluation and recommend writing to the best-placed one before applying. Prefer a recruiter or a BI/data peer, and use the contact's "próxima acción" if it has one.
- **Earlier applications to the same company:** mention how many, when and their status, so a repeat application is a decision and not an accident.
- **Tool reports "no disponible"** (server unreachable): say so in one line and continue. Never invent a contact.

## Output Format

Present the evaluation as:

```
## Job Fit Evaluation: [Role] at [Company]

| Dimension | Score | Notes |
|-----------|-------|-------|
| Technical Skills | XX/100 | [brief note] |
| Experience Match | XX/100 | [brief note] |
| Sector Match | XX/100 | [brief note] |
| Behavioral Fit | XX/100 | [brief note] |
| Location | PASS/FAIL | [brief note] |
| Practical Fit | XX/100 | [brief note] |
| Career Alignment | XX/100 | [brief note] |

**Overall Score: XX/100** (weighted average of scored dimensions)

**No informado:** [salary / seniority / modality / sector - whatever the posting hides, or "nada"]

**Red:** [contacts at the company and earlier applications, from `tools/network_signal.py`, or "sin contactos"]

### Verdict: [Strong Fit / Good Fit / Moderate Fit / Weak Fit / Poor Fit]

### Key Strengths for This Role
- [bullet points]

### Gaps to Address
- [bullet points]

### Recommendation
[1-2 sentences: apply/skip/apply with caveats]

### Company Research Checklist
- [ ] Checked company website (mission, values, recent news)
- [ ] Checked review sites (Glassdoor, Jobindex, etc.)
- [ ] Checked LinkedIn for team size, recent hires, connections
- [ ] Checked media for restructuring, growth, or workplace issues
- [ ] Identified network contacts who may know the team/manager
```

## Weighting
- Technical Skills: 30%
- Experience Match: 20%
- Sector Match: 10%
- Practical Fit: 10%
- Behavioral Fit: 10%
- Career Alignment: 20%

(Location is pass/fail, not weighted)

## Thresholds
- **Strong Fit** (75+): Definitely apply, tailor everything
- **Good Fit** (60-74): Apply, address gaps in cover letter
- **Moderate Fit** (45-59): Consider carefully, discuss with user
- **Weak Fit** (30-44): Probably skip unless strategic reasons
- **Poor Fit** (<30): Skip

## Pre-Application: Call the Employer (Best Practice)

Before writing the application, consider whether the candidate should call the contact person listed in the posting. **Only call if there are substantive questions** - never call just to "be remembered."

### When to Suggest Calling
- The posting has unclear or ambiguous requirements
- It's unclear which competencies are essential vs. nice-to-have
- The role description is vague about day-to-day tasks
- There's a named contact person who invites questions

### Good Questions to Ask
- "What are the primary challenges in this role?"
- "How is time typically divided across the listed responsibilities?"
- "Which competencies are most critical for success in this position?"
- "What does success look like in the first 6-12 months?"

### Rules for the Call
- Prepare a 30-second "elevator pitch" about your background in case they ask
- The call's purpose is **gathering information**, not delivering a pitch
- Take notes - use what you learn to tailor the application
- Reference the conversation naturally in the cover letter ("After speaking with [name], I was especially drawn to...")
