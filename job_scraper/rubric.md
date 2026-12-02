# Rubric (scoring a job posting for candidate Alejandro Perez)

## Candidate summary
- Based in Buenos Aires, Argentina. Employed: Analista Senior de BI / Power BI Developer at Grupo El Pilar (distribución mayorista/consumo masivo) since March 2025; before that Analista Comercial using Power BI at the same group from March 2023. Earlier: data analyst (bakery, 2 months 2023), reverse-logistics coordinator (TUCSON 2021-2023), admin/customer service at Stanley Black & Decker (2013-2019). Education: secondary only (Bachiller). No university degree.
- Languages: Español nativo; Inglés BÁSICO (technical reading only).

## Scoring rules (override any optimistic reading)
Rule 1 Evidence tiers: a skill counts only per its tier.
- Producción (full credit): Power BI Desktop & Service, DAX, Power Query (M), semantic modelling / Star Schema, dynamic RLS, Power BI Service admin & governance, Tabular Editor, BRAVO (VertiPaq), Git/CI-CD for Power BI, Figma (dashboard prototyping), n8n (reporting automation), Excel, Google Sheets, BigQuery & REST APIs as data sources via Power Query, SimpliRoute, WMS.
- Proyecto personal (max half credit, say so): Linux, Docker/Portainer, PostgreSQL, Obsidian, Notion.
- Sin evidencia (NO match, list as gap): Microsoft Fabric (intro badge only), SQL as main working language, Python, Tableau, Looker, other BI platforms, Azure/GCP data services, Databricks, dbt, Spark. Anything not listed = sin evidencia. Never upgrade a tier.
Rule 2: if the posting does not state salary, seniority/years, or work modality, score that component LOW and record it in not_stated. Never assume the favourable case.

## Dimensions (0-100 each)
1 technical (30%): 80-100 core reqs are primary skills; 60-79 most match, 1-2 learnable gaps; 40-59 partial, significant upskilling; 0-39 fundamental mismatch. Strong: Power BI, DAX, Star Schema, RLS, Power Query, PBI Service governance, Tabular Editor. Moderate: BigQuery, Git CI/CD, n8n, Figma, Excel/Sheets, APIs. Weak: advanced English, Tableau/Looker, Python/SQL beyond Power Query, people management.
2 experience (20%): match on function, not title. Strong: Senior BI Analyst / Power BI Developer / BI Lead with end-to-end ownership. Moderate: Data/BI Analyst with less scope. Seniority check: real timeline = BI senior since Mar 2025, Power BI in an analysis role since Mar 2023 (~3.5 years Power BI total). If posting asks clearly more years/level than that (e.g. 5+ years, formal team management, Associate Director) score <60. If posting states neither years nor level, cap at 59. A degree requirement the candidate lacks is a gap.
3 sector (10%): Direct: wholesale distribution/consumer goods, logistics/transport (80-100). Adjacent: retail, e-commerce, manufacturing/industry, food service (60-79). Distant: banking/fintech, insurance, health, telecom, public sector, energy (40-59, or 0-39 if posting requires domain knowledge). Unknown industry: 40-59 and add "sector" to not_stated. Consulting firms: score by the client domain if stated, else 40-59.
4 behavioral (10%): thrives with high autonomy, little micromanagement, clear priorities, direct contact with business stakeholders, project variety, end-to-end ownership. Drains: purely reactive/support role, constant priority changes, slow bureaucracy. 80-100 strong match ... 0-39 mismatch.
5 practical (10%): 80-100 modality stated as hybrid/remote AND salary stated >= floor (ARS 4.0-4.5M gross/month, or equivalent); 60-79 modality stated & acceptable, salary slightly under floor or explicitly negotiable; 40-59 modality OR salary not stated; 0-39 neither stated, or salary clearly under floor.
6 career (20%): goals = grow in Power BI track toward BI Lead, formalize technical leadership, deeper data architecture/governance. 80-100 strongly aligned w/ growth path; 60-79 good but partial; 40-59 decent but doesn't build toward goals; 0-39 dead end/backwards step.

## location_verdict
Candidate accepts: Argentina hybrid or remote (lives in Buenos Aires; Greater BA hybrid is fine). Any OTHER country ONLY if the role is fully remote. Never 100% on-site.
- PASS: AR remote/hybrid within Greater BA; any other country (CL, UY, US, ES, etc.) when the posting states fully remote.
- FAIL: 100% on-site anywhere; any role located outside Argentina that is hybrid or on-site (requires relocation); outside Argentina with modality not stated is FLAG, not PASS.
- FLAG: modality not stated (say so), or heavy travel.
- FLAG: remote but tied to a far time zone (e.g. "remote within CET", "US hours", "PT/ET hours") — say which.
- FLAG: the posting only describes the company's teams in general as remote/hybrid but does not state this role's modality.

## language_gate
Declared: Español (Nativo), Inglés (Básico). Only job-condition requirements count (not the language the ad is written in).
- FAIL: requires a language not declared (e.g. Portuguese required). A bare line under requirements such as "Idioma: Portugués" or "Idioma Portugués" COUNTS as a requirement, even without a level. Check the whole posting, including short requirement lists, before choosing PASS.
- FLAG: requires English above basic ("advanced", "fluent", "B2+", "intermediate-advanced", daily communication with English-speaking teams). Quote requirement in language_note with "declared: Inglés básico".
- PASS: no English requirement, or only "basic/reading" English, or English is only "nice to have" (mention it in gaps).
