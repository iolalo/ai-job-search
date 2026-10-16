# Search Queries for Job Scraper

<!-- SETUP: Customize these queries based on your skills, target roles, and location -->

## Search Sites

Primary:
- **linkedin.com/jobs** - LinkedIn job listings (filter: Argentina / Buenos Aires, also Chile / Uruguay for remote)

No local job board CLI is configured yet (the framework ships Danish portals - Jobindex, Jobbank, Jobdanmark, Jobnet - which don't apply here). When ready, scaffold an Argentina/LATAM board (e.g. Computrabajo, Bumeran, ZonaJobs) with `/add-portal`.

Secondary (company career pages via Google):
- Direct Google searches with `site:` filters for known target companies

## Query Categories

Queries are grouped by priority. Each query should be combined with location terms where the site supports it.

### Priority 1: Senior BI Analyst / Power BI Developer / BI Lead

These match Alejandro's strongest and most desired career direction.

```
site:linkedin.com/jobs "Senior BI Analyst" Argentina
site:linkedin.com/jobs "Power BI Developer" Argentina
site:linkedin.com/jobs "BI Lead" Argentina
site:linkedin.com/jobs "Analista BI" OR "Analista de Business Intelligence" Buenos Aires
```

### Priority 2: Power BI domain expertise

These match Alejandro's domain expertise (DAX, modelado, gobernanza).

```
site:linkedin.com/jobs "Power BI" DAX Argentina
site:linkedin.com/jobs "Power BI" "Star Schema" OR "modelado semántico" Argentina
site:linkedin.com/jobs "Power BI" gobernanza Buenos Aires
site:linkedin.com/jobs "Power BI" remoto Argentina OR Chile OR Uruguay
```

### Priority 3: Adjacent roles

Adjacent roles Alejandro could pivot into without leaving the Power BI track.

```
site:linkedin.com/jobs "Data Analyst" "Power BI" Argentina
site:linkedin.com/jobs "BI Consultant" Power BI Argentina
```

### Priority 4: Broader Business Intelligence

Wider net for general BI/data roles that still center on Power BI.

```
site:linkedin.com/jobs "Business Intelligence" Power BI Argentina
site:linkedin.com/jobs "Business Intelligence" remoto LATAM
```

## Location Filter

When evaluating results, apply these tiers:
- **Ideal**: Buenos Aires (híbrido o remoto)
- **Acceptable**: Cualquier ciudad de Argentina si la modalidad es remota; Chile o Uruguay si la modalidad es remota
- **Borderline**: Empresa argentina fuera de Buenos Aires que ofrece solo híbrido (evaluar caso a caso, factibilidad de traslado)
- **Too far / reject**: Roles 100% presenciales, o cualquier ubicación fuera de Argentina, Chile o Uruguay (deal-breaker confirmado)

## Date Filter

Only include jobs posted within the last 14 days, or with an application deadline that has not yet passed. If a posting date cannot be determined, include it but flag as "date unknown".

## Adapting Queries

If the user specifies a focus area, select queries from the matching category and also generate 2-3 custom queries for that focus. For example:
- "/scrape [focus_area]" -> relevant category queries + custom focus-specific queries
