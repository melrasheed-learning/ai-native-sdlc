# Cowork prompt: build the Microsoft-branded deck

Use this with **Microsoft 365 Copilot Cowork** and the `microsoft-brand-deck` skill (it is in your Cowork skills folder). Attach the PNGs from [`screenshots/`](screenshots), plus [`outline.md`](outline.md), [`../faq.md`](../faq.md) and [`../playbook-mapping.md`](../playbook-mapping.md).

---

**Prompt**

> Use the **microsoft-brand-deck** skill to build a 16-slide, Microsoft-branded customer deck titled "The AI-native SDLC on GitHub and Microsoft: from any ticket to production, and back". It's for general enterprise engineering leaders, platform and security teams, and auditors.
>
> Follow the attached `outline.md` slide by slide: titles, key messages, and the screenshot named on each slide. Rules:
> - **One message per slide**, stated as the title (a sentence, not a label). At most four bullets of 12 words or fewer.
> - Slide 3 (the loop): draw it as a circular flow of six stages, Plan → Design → Build → Test/Review → Deploy → Maintain, back to Plan. Show the four human gates as diamonds between stages: G1 after Plan, G2 after Design, G3 after Review, G4 before production. Label each stage with the artifact it commits (intent.md, spec.md, plan.md, diff + tests, PR + findings, release, incident).
> - Slide 7 (review): three stacked layers (deterministic checks; Copilot code review; compliance reviewer), then a human code owner as the gate.
> - Slide 10: a two-column table, "Advisory (skills, instructions)" against "Deterministic (enforced by GitHub/Azure)", with seven rows taken from the governance doc.
> - Slide 11: the vocabulary table from `playbook-mapping.md` (Claude term → GitHub/Microsoft term), at most 10 rows.
> - Slide 13: the "Top 10 objections" from `faq.md`. Use a 2×5 grid of objection → one-line answer.
> - Slide 14: the L0–L4 ladder as steps, each showing what the agent may do and the promotion criterion.
> - Put the screenshots on slides 4, 8 and 9 with a thin border and a one-line caption. Crop to the relevant region (for the incident, the Evidence section and the rollback line).
> - Speaker notes on every slide, 60–90 words: what to say, and the one proof point to show in the live demo (`docs/demo-script.md` act numbers).
> - Use precise, verifiable claims only. Mark preview features as "Preview" (Copilot Evals, Agent 365 audit streaming). Don't claim regulatory compliance; say the evidence is *mapped to* controls.
> - Close with next steps: run the demo, choose a pilot service, baseline the scorecard, start at autonomy L1.
>
> Run the brand QA script from the skill before you finish, and fix every issue it reports.

---

**Key numbers and facts to keep accurate**
- 4 human gates; 6 stages; 16 playbook plays mapped; 7 custom agents; 5 skills with policy owners.
- Azure runtime cost about $10–15 a month at idle (Container Apps, ACR Basic, Log Analytics); agents bill in AI credits (1 credit = $0.01), with per-run caps.
- GitHub Agentic Workflows: GA (28 October 2026). `@GitHub` in Teams: GA (6 November 2026). Copilot Evals: public preview (17 November 2026).
- Copilot data residency: US and EU inference only. Say so plainly for Gulf customers.
