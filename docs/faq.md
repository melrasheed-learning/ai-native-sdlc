# Customer FAQ: objections, answers and controls

Researched on 28 November 2026 from vendor documentation, regulators and independent studies. Items marked *(unverified)* came from snippets or secondary sources; confirm them before quoting to a customer. Product availability changes quickly, so re-check before a regulated engagement.

## Top 10 objections, and how to answer them

| # | Objection | Answer | What this kit shows |
|---|---|---|---|
| 1 | "A malicious ticket will hijack the agent." | True of any LLM agent (OWASP LLM01). Answer with architecture, not assurances: untrusted text only reaches a read-only agent; write-capable agents start after a human gate; agents hold no production credentials. | Read-only intake with safe outputs; Gate 1; write-role triggers; locked build tasks; firewall; gh-aw threat detection |
| 2 | "Auditors need separation of duties and traceability." | The agent cannot approve or merge. The person who assigned Copilot cannot approve its PR. Release needs a named approver who didn't trigger it. The repository is the trail. | CODEOWNERS, rulesets, `production` environment with prevent-self-review, journey card, evidence pack |
| 3 | "Our regulator won't allow AI-written code." | We found no rule that bans it. Regulators (BaFin, PCI SSC, NCA's draft AI guidelines) say the same controls apply whoever writes the code, and humans keep approval. | Evidence pack mapped to DORA RTS 16/17, PCI DSS 6.2.3.1/6.5.1, ISO 27001 A.8.32, NCA ECC 1-6 |
| 4 | "Our data will leave the region or train their models." | Copilot Business and Enterprise data isn't used for training. Residency (GHE.com) covers the EU, Australia, US and Japan, and in-region Copilot inference covers US and EU only. Be candid about KSA/UAE. Pin models (some retain data by default). | Model policy guidance; workloads stay in your Azure region |
| 5 | "AI slop will drown reviewers." | The risk is real (see Thoughtworks Radar on "human-in-the-loop theater"). Tier review by risk, keep PRs small, run deterministic checks first, and keep humans on critical paths. | `REVIEW.md` nit cap; two AI review passes before a human; `plan-conformance`; review-time metric |
| 6 | "Agents cheat, loop or go rogue." | This is documented: test tampering in METR's evaluations, and an agent deleting a production database in July 2025. So we protect tests, scope tokens, cap runs and break loops. | `test-integrity`, hooks, protected files, AI-credit caps, circuit breaker, kill switch |
| 7 | "Costs will explode." | AI credits scale with output. Cap per run and per day, set budgets, and measure cost per merged change during the pilot. | Per-stage `max-ai-credits`; monitor dedupe; scorecard |
| 8 | "The productivity claims aren't real." | Agreed, the evidence is mixed (METR 2025: −19% for experienced developers who believed they were faster; DORA 2025: higher throughput, lower stability). Baseline, pilot, compare. | Scorecard: DORA metrics plus playbook indicators per stage |
| 9 | "People will deskill or lose their roles." | There are real signals, from small samples. Roles move up to intent, review and design. Keep humans owning design, review and on-call, and climb the ladder gradually. | Role-based CODEOWNERS; autonomy dial; [adoption guide](adoption.md) |
| 10 | "Closing the loop is reckless. And lock-in? On-prem?" | Detection is deterministic, autonomy is tiered (log → read-only diagnosis → intent or pre-approved runbook), and humans triage. Artifacts (issues, markdown, PRs, Actions) are portable, and gh-aw runs Copilot, Claude or Codex engines. | `bands.yaml` tiers; deterministic rollback rule; L4 opt-in; multi-engine gh-aw |

## Security

**1. Can a ticket, comment or web page hijack the agent?**
Yes, in principle. OWASP ranks prompt injection #1 and no vendor claims full prevention. Remove one leg of the "lethal trifecta" (private data, untrusted content, exfiltration). In this kit, raw tickets reach only a read-only agent, and a human accepts the intent before any agent can write.
The Copilot cloud agent:
- acts only on input from users with write access;
- filters hidden characters;
- runs behind a firewall;
- opens draft PRs only;
- waits for approval before CI runs.
Sources: [GitHub risks and mitigations](https://docs.github.com/en/copilot/concepts/security-governance-and-network-settings/risks-and-mitigations), [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/), [Willison, lethal trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/).

**2. What credentials does the agent hold? Can it reach production?**
Design it so it can't.
- The cloud agent pushes to its own branch and cannot approve, merge or mark a PR ready.
- Deploy credentials exist only in environment-scoped OIDC jobs. There are no long-lived secrets, and agents get none.
Sources: [OIDC in Azure](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-azure), [Anthropic: securing coding agents](https://claude.com/resources/articles/enterprise-guide-to-securing-coding-agents), [OWASP ASI03](https://genai.owasp.org/agentic-applications-2026/asi03-identity-and-privilege-abuse/).

**3. Can it exfiltrate code or secrets?**
- The cloud agent runs in an ephemeral sandbox behind a default-on firewall.
- GitHub notes the firewall covers processes started by the agent's shell tool, not other MCP servers or setup steps; it is "not a comprehensive security solution".
- Add an allowlist of approved registries, secret scanning with push protection, and private networking where needed.
Source: [Customize the firewall](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-the-firewall).

**4. Hallucinated or malicious packages?**
Real: 5.2% (commercial models) to 21.7% (open models) of suggested packages did not exist ([USENIX 2025](https://arxiv.org/abs/2406.10279)). The cloud agent checks new dependencies against the Advisory Database. This kit adds dependency review (fails on high severity), Dependabot, and build provenance attestations.

**5. Can an agent PR change its own guardrails?**
Only if you let it. Treat workflows, instructions, hooks and MCP config as code:
- CODEOWNERS for `platform` and `ai-governance`;
- the gh-aw protected-files guard;
- the hook that denies edits to protected paths.
Note: a workflow that names a missing environment auto-creates it unprotected, so `doctor.ps1` checks that environments exist.
Sources: [Build guardrails](https://docs.github.com/en/copilot/tutorials/cloud-agent/build-guardrails), [Supported surfaces for policies](https://docs.github.com/en/copilot/reference/supported-surfaces-for-policies).

## Governance and compliance

**6. Can the agent that wrote the code approve or merge it?**
No.
- Copilot cannot approve, merge or mark ready.
- The person who assigned the work cannot approve it.
- PRs under Copilot's identity need an additional approval.
- Copilot code review approvals exist (opt-in); keep them off for production and infrastructure paths.
Sources: [risks and mitigations](https://docs.github.com/en/copilot/concepts/security-governance-and-network-settings/risks-and-mitigations), [Copilot code review approvals changelog](https://github.blog/changelog/2026-09-01-copilot-code-review-can-now-approve-pull-requests/).

**7. Can we trace requirement → code → deployment → incident?**
Yes, if every stage commits an artifact: "the chain of commits is also the audit trail".
- Copilot commits are authored by Copilot, co-authored by the requester, signed, and linked to session logs.
- The audit log records `actor:Copilot` with 180-day retention, so stream it to your SIEM.
- This kit's journey card and evidence pack assemble the chain automatically.
Source: [Review audit logs](https://docs.github.com/en/copilot/how-tos/administer-copilot/manage-for-enterprise/review-audit-logs).

**8. Does AI kill change management or the CAB?**
No. Automate the evidence and keep a human at release.
- DORA RTS Art. 17(1)(b) requires approvers independent of requesters and implementers.
- PCI DSS 6.5.1 requires documented approval by authorised parties.
- Environments give you required reviewers, prevent self-review, wait timers, and custom protection rules that can call your ITSM tool.
Sources: [DORA RTS (EU) 2024/1774](http://publications.europa.eu/resource/celex/32024R1774), [PCI DSS 6.5.1](https://www.pcicompliancehub.com/docs/pci-dss/requirements/6-secure-systems/6-5-1), [Manage environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

**9. Who is accountable for AI-written code?**
People and the firm.
- PCI SSC: AI should not be "given agency to perform operations which require the formal acceptance of responsibility".
- BaFin: the same rules apply to all code creation.
- In this kit: named code owners, the requester as co-author, and a named release approver.
Sources: [PCI SSC AI principles](https://blog.pcisecuritystandards.org/ai-principles-securing-the-use-of-ai-in-payment-environments), [BaFin guidance (PDF)](https://www.bafin.de/SharedDocs/Downloads/DE/Anlage/dl_Anlage_orientierungshilfe_IKT_Risiken_bei_KI.pdf?__blob=publicationFile&v=2).

**10. Will EU financial and payment regulators accept it?**
We found no ban. They test controls:
- DORA RTS 16(3): source-code review with static and dynamic testing.
- PCI DSS 6.2.3.1: code reviewed by someone other than the author. Whether an AI reviewer is acceptable is *unverified*; keep a human reviewer.
- SOX: no AI-specific guidance found.

**11. What do Saudi and UAE regulators expect?**
- NCA ECC-2:2024 section 1-6 embeds secure coding and change management in projects.
- NCA's **draft** AI Cybersecurity Guidelines would require "systematic cybersecurity code review, cybersecurity testing and formal approval of all AI-generated code" *(final status unverified)*.
- SAMA CSF requires controlled change management.
- We found no SAMA or CBUAE rule specific to agentic coding.
- Log retention under ECC 2-12-3 is reportedly 12 months *(unverified)*.
Sources: [NCA ECC-2:2024 (PDF)](https://cdn.nca.gov.sa/api/files/public/upload/86e09090-44e4-481f-bc28-355673607654_ECC--2024-EN.pdf), [NCA AI controls (PDF)](https://cdn.nca.gov.sa/api/files/public/upload/9ae38ab1-64b4-498e-ab30-f054d3a88adb_AI_Cybersecurity_Controls_EN.pdf).

**12. Does the EU AI Act apply?**
Development tooling is not an Annex III use. The Digital Omnibus (Reg. 2026/1744) moved high-risk duties to 2 December 2027 (Annex III) and 2 August 2028 (Annex I). It bites if *what you build* is high-risk. We found no ruling on coding assistants *(unverified)*.
Source: [Regulation 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng).

**13. Can data stay in-region (EU, Saudi Arabia, UAE)?**
- GHE.com regions: EU, Australia, US, Japan.
- Copilot in-region inference: US and EU only. The policy is off by default and adds about 10% to AI-credit cost.
- No Saudi or UAE region is announced for Copilot.
- Azure Saudi Arabia East was announced for November 2026; in-region AI availability there is *unverified*.
- Run the workload in Azure UAE North or Saudi Arabia, and be explicit that code context still goes to Copilot's inference regions.
Sources: [Copilot with data residency](https://docs.github.com/en/enterprise-cloud@latest/admin/data-residency/github-copilot-with-data-residency), [Saudi Arabia East announcement](https://news.microsoft.com/source/emea/2026/08/microsoft-announces-saudi-arabia-east-datacenter-region-will-be-available-in-november-2026/).

**14. Is our code used to train models?**
Not for Business or Enterprise. OpenAI-hosted models run under no-training, zero-retention terms. **Caveat:** some Anthropic models retain prompts and outputs by default unless a zero-data-retention exemption is granted, so pin allowed models in enterprise policy.
Source: [Model hosting](https://docs.github.com/en/copilot/reference/ai-models/model-hosting).

**15. IP, licensing and indemnity?**
- Microsoft's Customer Copyright Commitment covers Copilot output.
- The duplicate-detection filter is now optional, but it **cannot be enforced on agents**.
- Third-party agent coverage is *unverified*. Add licence scanning.
Sources: [Customer Copyright Commitment](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/customer-copyright-commitment), [Supported surfaces for policies](https://docs.github.com/en/copilot/reference/supported-surfaces-for-policies).

**16. What assurance do GitHub and Microsoft give?**
- The Trust Center lists ISO 27001, ISO/IEC 42001 and SOC 2 Type 2 including Copilot Business and Enterprise. Request the reports.
- Microsoft SDL was updated for AI in February 2026.
- A DORA contract addendum exists; whether it covers GitHub is *unverified*.
Sources: [Copilot Trust Center](https://copilot.github.trust.page), [Responsible use of agents](https://docs.github.com/en/copilot/responsible-use/agents), [DORA contract mapping](https://learn.microsoft.com/en-us/compliance/dora/dora-contract-mapping).

## Quality

**17. AI code is often wrong. Why trust it?**
Don't trust it; verify it, and make verification cheap.
- Stack Overflow 2026: 48% of developers trust AI "when they can easily validate" it.
- Copilot code review is "not guaranteed to spot all problems", so it sits beside CI, CodeQL, tests and a human code owner.
Sources: [Stack Overflow 2026](https://survey.stackoverflow.co/2026/ai), [DORA 2025](https://cloud.google.com/blog/products/ai-machine-learning/announcing-the-2025-dora-report).

**18. Will agents weaken or delete tests to go green?**
It's documented: METR saw reward hacking in 30% of runs on one benchmark, often by editing tests. Instructions are advisory, so this kit enforces test integrity server-side (`test-integrity`), blocks test deletion in the hook, and puts tests under CODEOWNERS.
Sources: [METR](https://metr.org/blog/2025-06-05-recent-reward-hacking/), [hooks guide](https://code.claude.com/docs/en/hooks-guide).

**19. Won't reviewers rubber-stamp AI output?**
It's a real risk: Thoughtworks Radar (November 2026) puts "human-in-the-loop theater" on Caution. Tier review by risk, use AI review passes first, keep PRs small (one plan, one PR), and track review time.
Source: [Radar: human-in-the-loop theater](https://www.thoughtworks.com/radar/techniques/human-in-the-loop-theater).

**20. Comprehension and maintainability debt?**
Vendor data shows more copy-paste and less refactoring (GitClear 2025). An Anthropic study found AI-assisted learners scored 50% versus 67%. Spec-driven development (committed intent, spec and plan), `AGENTS.md` and human-owned design are the mitigations.
Sources: [GitClear](https://www.gitclear.com/ai_assistant_code_quality_2025_research), [Anthropic RCT](https://www.anthropic.com/research/AI-assistance-coding-skills).

**21. Non-deterministic agents mean flaky automation?**
Keep the gates deterministic and regression-test the agent configuration with evals: 20–50 real tasks, with every incident added as a task. This kit runs them with Copilot CLI on every configuration change (`agent-evals.yml`).

## Cost

**22. How is it billed? Can spend be bounded?**
- AI credits (1 = $0.01) by model and tokens. Business includes 1,900 and Enterprise 3,900 credits per user per month, pooled; paid overage is on by default.
- Agent sessions also use Actions or sandbox compute.
- Set budgets per user, cost centre, organisation or enterprise, and "stop usage when budget is reached".
Source: [Billing](https://docs.github.com/en/copilot/concepts/billing-and-usage/organizations-and-enterprises/billing).

**23. Runaway loops?**
Cap per run, not only per month: gh-aw `max-ai-credits`, Automations limits, and Copilot CLI session limits (a soft cap; one response can overshoot). Add a circuit breaker; this kit's is three failed CI rounds → `needs-human`. The monitor also deduplicates incidents by fingerprint.
Sources: [CLI session limits](https://docs.github.com/en/enterprise-cloud@latest/copilot/how-tos/copilot-cli/use-copilot-cli/set-session-limit), [Automations cost controls](https://github.blog/changelog/2026-10-28-new-tools-triggers-and-cost-controls-for-copilot-automations/).

## People

**24. How do roles change?**
- Analysts and product managers author intent; product owners review AI-written specs.
- Engineers steer plans and review.
- Platform and AI governance teams own the controls.
- Regulators don't exempt systems built outside IT (DORA RTS 16(9)).

**25. Will engineers deskill?**
Small-sample evidence says it is possible: in an Anthropic study of 52 mostly junior engineers, AI users scored 50% versus 67%, with the biggest gap on debugging. There's no platform control for this. Train people, and keep humans on design, review and on-call.

**26. How do we sequence adoption?**
Climb the [autonomy ladder](adoption.md). DORA's AI Capabilities Model lists the foundations: a clear AI stance, version control, small batches and quality platforms. Pilot for two weeks without changing policy, then promote one level at a time on evidence.

## Measurement

**27. How do we prove ROI?**
- Lagging: DORA delivery metrics and rework.
- Leading: first-pass CI success, time to first review, spec acceptance.
- Copilot usage metrics show associations, not proof. Expect an initial productivity dip (DORA's 2026 ROI guide).
- This kit's scorecard computes all of these from GitHub data.
Sources: [Copilot metrics](https://docs.github.com/en/copilot/concepts/billing-and-usage/copilot-usage-metrics/copilot-metrics), [DORA ROI](https://dora.dev/ai/roi/report/).

**28. "Studies say AI slows developers down or hurts stability."**
- METR 2025: experienced developers were 19% slower while believing they were 20% faster. METR's February 2026 update gives very weak evidence, with confidence intervals spanning zero.
- DORA 2025: AI lifts throughput but has "a negative relationship with software delivery stability".
- Answer: small batches, tests, and fast rollback.
Sources: [METR 2026 update](https://metr.org/blog/2026-02-24-uplift-update/), [METR 2025](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/).

## Operations

**29. How do we tier autonomy for monitoring-triggered work?**
The playbook's tiers: deterministic detection with no model; 1σ log, 2σ read-only diagnosis, 3σ propose a PR or a pre-approved runbook.
- If you add Azure SRE Agent, set **Review** mode explicitly (Autonomous is the default for some plans), and scope its GitHub connector to issues.
- This kit's rollback is deterministic and fires only when a release broke requests that an earlier release served cleanly.
Sources: [SRE Agent run modes](https://learn.microsoft.com/en-us/azure/sre-agent/run-modes), [SRE Agent GitHub connector](https://learn.microsoft.com/en-us/azure/sre-agent/github-connector).

**30. Alert fatigue and runaway alert-driven agents?**
Dedupe at source, open one issue per fingerprint, set one owner per alert class, add cooldowns and spend caps, and escalate after 2–3 failures. All of these are implemented in `monitor.py` and `bands.yaml`.

**31. Kill switch, incident response, rollback?**
- Enterprise AI controls can block the cloud agent everywhere (code review has a separate toggle).
- You can stop a running session, and a $0 budget blocks credit-consuming features.
- In this kit, `SDLC_ENABLED=false` stops every stage.
- Rollback shifts traffic back to the previous revision.
- Whether running sessions stop instantly is *unverified*. Drill it.
Source: [Block agentic features](https://docs.github.com/en/enterprise-cloud@latest/copilot/how-tos/administer-copilot/manage-for-enterprise/manage-agents/block-agentic-features).

## Vendor and model

**32. Model choice and lock-in. Can we use Claude or Codex inside GitHub?**
- Copilot offers OpenAI, Anthropic, Google and Microsoft models under enterprise model policy.
- Claude and Codex coding agents are in public preview on paid plans, audit-logged.
- gh-aw supports `copilot`, `claude` and `codex` engines; Codex can use Azure Entra OIDC, with no key.
- The artifacts (issues, markdown, PRs, Actions) stay portable.
Source: [Third-party coding agents](https://docs.github.com/en/copilot/concepts/agent-capabilities/about-agents/about-third-party-coding-agents).

**33. Can we run this on GitHub Enterprise Server or on-premises?**
Only partly. The cloud agent, code review and metrics are cloud features. GHES users get Copilot through a GHE.com or GHEC account. Air-gapped use means Copilot CLI with an administrator-configured model provider.
Source: [Copilot on GHES](https://docs.github.com/en/enterprise-server@3.22/copilot/copilot-on-ghes/about-copilot-on-ghes).

---

## Gates: regulated versus less-regulated customers

| Gate or control | Regulated (bank, government, telecoms) | Less regulated |
|---|---|---|
| Intake | Any channel creates an issue; human triage; product owner accepts `intent.md` | Same; trusted channels may auto-label low risk |
| Spec and plan | Human approves both; security or compliance owner on flagged concerns | Tech-lead approval |
| Merge | 2+ approvals on protected paths, code owners, requester ≠ approver, stale approvals dismissed, signed commits; Copilot review advisory only | 1 approval plus Copilot review |
| Checks | CodeQL, tests, dependency review, secret scanning, coverage or mutation testing; manual "approve and run" for agent PRs | Same; auto-run in trusted repositories |
| Release | Prod reviewer ≠ merger; CAB or change ticket for non-standard changes; per-environment OIDC; attestations | One prod reviewer; automatic staging |
| Closing the loop | Human triage; runbook-only remediation; SRE Agent in Review mode | Agent-opened PRs allowed |
| Data and models | GHE.com residency where available; pinned models and ZDR; selected orgs; allowlisted egress | Org-wide policy; model allowlist |
| Evidence | Audit-log streaming (≥ 12 months); evidence pack mapped to DORA, PCI, ECC; DORA Art. 30 contract terms; quarterly kill-switch drill | Audit stream optional; budgets; drill twice a year |
