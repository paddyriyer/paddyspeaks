"""The résumé, written once.

`python3 scripts/resume/build.py` renders it to the downloadable files:
  Paddy_Iyer_Resume.{html,pdf,docx}           — the concise two-page résumé
  Paddy_Iyer_Resume_Detailed.{html,pdf,docx}  — the same plus the `detail` bullets

Rules (docs/RESUME.md):
  - Claims come from Paddy's own résumés; nothing is invented or inflated.
  - No internal program or system names from any employer (confidentiality).
  - No dollar estimates of other people's time; spend we actually incurred is fine.
  - Site counts ({interview.questions} …) come from data/site-registry.json, never typed.
  - `detail=True` items appear only in the Detailed version.
"""

NAME = "Paddy Iyer"
HEADLINE = "Senior Data Architect | Ads Platforms, Privacy & Warehouse Modernization"
CONTACT = [
    ("San Francisco Bay Area", None),
    ("paddy.iyer@gmail.com", "mailto:paddy.iyer@gmail.com"),
    ("linkedin.com/in/paddyiyer", "https://linkedin.com/in/paddyiyer"),
    ("paddyspeaks.com", "https://paddyspeaks.com"),
    ("github.com/paddyriyer", "https://github.com/paddyriyer"),
]

SUMMARY = (
    "Senior data architect specializing in advertising data platforms, privacy and consent, "
    "and warehouse modernization. Trusted with migrations in revenue-critical paths (legacy "
    "warehouse cutovers, Hive to Spark/Presto moves, consent filtering) where validation and "
    "careful rollout matter more than speed. Combines architecture, pipeline engineering, "
    "performance tuning and production ownership with pragmatic, cost-disciplined AI-assisted delivery."
)

SKILLS = [
    ("Focus", "Warehouse modernization, privacy and consent filtering, data governance and lineage, "
              "data quality and validation, performance tuning, production incident response"),
    ("Tools", "SQL, Python, Scala, Spark, Presto, Hive, Airflow-style orchestration, Databricks, "
              "Snowflake, Redshift, AWS, Azure, GCP; AI-assisted engineering (LLM agents, Claude Code)"),
]

# Each bullet: (text, detail_only). **bold** marks the figure a reader should see first.
ROLES = [
    {
        "org": "Meta", "title": "Data Engineering Consultant, Ads Privacy & Data Platforms",
        "dates": "Apr 2024 – Present",
        "bullets": [
            # Paddy's wording, 2026-12-11. Detail-only (True) items appear in the Detailed version.
            ("Own downstream cutovers from a legacy ads warehouse to managed privacy-filtered tables for "
             "revenue-critical workloads: drive pipeline-owner approvals, clear data-access blockers, and "
             "validate each cutover so reporting stays intact. Architecture call: one filtered table in the "
             "source namespace sharing source files instead of per-namespace copies, keeping filtering with "
             "the owning team.", False),
            ("Finished warehouse consolidation from **80% to 100%** by unblocking the final revenue-critical "
             "workloads; cut manual cross-namespace imports **90%+** (about 157 to 14 per day), removing toil "
             "that blocked creating pipelines in any namespace.", False),
            ("Cleared **100% of high-risk assets** in scope, helping unblock an ads privacy launch. After "
             "finding deploy-time gates were blind to runtime enforcement, built a pre-deploy check that "
             "screened **191 pending changes** and stopped **54 at-risk cutovers**.", False),
            ("Collapsed a whole failure class into an offline-checkable rule: **81% of migrations** needed a "
             "namespace change, not the rename the tooling assumed.", True),
            ("Hold solo throughput of **1,000+ landed changes** (scope of 3–4 engineers) with reusable "
             "AI-assisted workflows: remediation runs **3–5× faster**, ramp takes about **2 days instead of "
             "2 weeks**, and validation tooling is reused by other engineers.", False),
            ("Lead AI-augmented delivery for migration work: act as power user and testing partner for an "
             "internal AI remediation agent, with feedback cited as instrumental in improving the agent; "
             "generate migration changes with AI-assisted codemods that downstream owners review and approve, "
             "backed by automated validation and generated configuration so every change carries evidence "
             "in its test plan.", False),
            ("Cut LLM input tokens about 60% with cacheable prompt prefixes and by routing simple transforms "
             "to local engines, holding cost per change flat as volume grew, at under $1K total LLM spend.", True),
            ("Designed differential-privacy operators for privacy-safe aggregate analytics.", True),
            ("Own production response for privacy-critical pipelines, including multiple **high-severity "
             "incidents**, coordinating fixes across **6+ teams**. Retained six years then rehired for this "
             "work; repeatedly cited for unblocking downstream teams.", False),
            ("Part of the remediation team recognized five times in one quarter for two phased SLA "
             "programs, one delivered ahead of a code freeze.", True),
        ],
    },
    {
        "org": "VMware", "title": "Lead Data Architect, Partner Data Platform",
        "dates": "Jan 2022 – Jan 2024",
        "bullets": [
            ("Architected a partner data platform that unified **10+ fragmented sources** into one governed "
             "analytics layer; built a data catalog and governance model that cut reliance on "
             "undocumented knowledge by **60%**.", False),
            ("Implemented classification, lineage and policy enforcement to make the platform audit-ready; "
             "improved Spark processing performance by **40%+**.", False),
            ("Built an early LLM-assisted engineering tool that cut query development time by **~30%**; "
             "aligned **five or more teams** and helped grow the platform team from **three to eight "
             "engineers**.", False),
        ],
    },
    {
        "org": "Facebook (now Meta)", "title": "Data Engineer (Consultant)",
        "dates": "Oct 2015 – Dec 2021",
        "bullets": [
            ("Led the Hive to Spark and Presto migration of **89 production pipelines in 11 months**. "
             "Architecture call: benchmarked instead of assuming (on one workload Spark failed 40 times and "
             "ran over 50 minutes where Presto finished in under 30), extended a shared funnel framework "
             "to Spark, and built validation tooling other engineers reused.", False),
            ("Cut a critical ads reporting pipeline from **5 hours to under 1 hour** through parallelization, "
             "recovering the daily batch window for a revenue-reporting dependency; cut data scanned on a "
             "validation job to about **one-thirtieth** by narrowing partition reads.", False),
            ("Brought a pipeline running at 10× its CPU budget back within quota through query "
             "optimization, unblocking a stalled finance reporting flow; ended recurring out-of-memory "
             "failures on high-volume conversion tables with timestamp-partitioned parallel loads.", True),
            ("Built and fixed pipelines across ads measurement, payments, advertiser journeys, and "
             "marketplace seller and category datasets, preserving analytical history under retention "
             "limits.", False),
            ("Owned on-call for critical pipelines through **~200 incidents** (recurrent memory failures, "
             "late or blocked deliveries) with root-cause fixes, plus **~60 storage cleanups** and **~50 "
             "privacy remediations**.", False),
            ("Ran a Hive-to-Vertica dual-load for interactive reporting with schema and type parity, gating "
             "consumers on full-partition signals to prevent partial reads.", True),
            ("Mentored engineers through migrations; peer-recognized across both Meta engagements "
             "(**53 commendations from 45 engineers**) for debugging and restoring broken data for "
             "blocked teams.", False),
        ],
    },
]

EARLIER = [
    ("LinkedIn", "Data Engineer (Consultant, concurrent engagement)", "Dec 2017 – Apr 2018",
     "Encrypted sensitive customer data and retired legacy sources for GDPR compliance."),
    ("GREE International", "Data Engineer", "2014 – 2015",
     "PII masking, the Vertica-to-Redshift migration, and optimization across **1,000+ tables**."),
    ("Chegg", "Data Architect", "Oct 2013 – Apr 2014",
     "Designed analytics architecture for a growing education platform."),
    ("Model N", "Technical Director", "2011 – 2013",
     "Led life sciences BI, cloud migration and ETL modularization work."),
    ("CallidusCloud", "Architect", "2005 – 2011",
     "Designed incentive compensation analytics on BusinessObjects XI."),
    ("Hewlett-Packard", "Data Warehouse Architect", "2001 – 2005",
     "Built an enterprise warehouse and **eight data marts**; cut ETL runtime from **18 to 3 hours**."),
    ("Xoriant and Department of Electronics, India", "Data Architect / Senior Engineer", "1990 – 2001",
     "Built enterprise data and systems engineering solutions."),
]

# {stat:…} tokens are filled from data/site-registry.json by build.py.
INDEPENDENT = [
    ("Interview Studio", "Built a free, browser-based practice platform for data and AI engineers with "
     "**{stat:interview.data_model_scenarios} data-modeling deep dives** and "
     "**{stat:interview.questions_floor}+ practice questions**, with no backend or sign-up."),
    ("PaddySpeaks", "Publishes long-form writing on data architecture, AI agents and engineering practice "
     "({stat:articles.total} articles)."),
]

EDUCATION = [
    ("Data Engineering Certificate", "University of California, Santa Cruz (2013–2014)"),
    ("B.S., Electrical Engineering", "Sardar Patel College of Engineering"),
    ("Diploma, Electronics & Communications", "Technical Board, Tamil Nadu"),
]

# Detailed version only.
CERTIFICATIONS = ["VMware SaaS Essentials", "Hadoop Fundamentals", "NoSQL Databases",
                  "NoSQL for SQL Professionals"]
PUBLICATIONS = ["Cloud Computing", "All About Big Data", "Future Trends in BI"]
