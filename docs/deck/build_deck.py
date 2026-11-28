"""Build docs/deck/ai-native-sdlc.pptx from the outline (neutral design, live screenshots, speaker notes).

    pip install python-pptx pillow
    python docs/deck/build_deck.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "screenshots"
CROPS = HERE / "screenshots" / "cropped"
OUT = HERE / "ai-native-sdlc.pptx"

INK = RGBColor(0x1B, 0x1B, 0x1F)
MUTED = RGBColor(0x5B, 0x5B, 0x66)
BLUE = RGBColor(0x0F, 0x6C, 0xBD)
BLUE_LIGHT = RGBColor(0xE8, 0xF1, 0xFB)
GATE = RGBColor(0xCA, 0x50, 0x10)
GREEN = RGBColor(0x10, 0x7C, 0x10)
GREY = RGBColor(0xF3, 0xF5, 0xF8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Segoe UI"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


# ---------------------------------------------------------------- helpers
def text_box(slide, left, top, width, height, text, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = Inches(0.05)
    lines = text if isinstance(text, list) else [text]
    for i, line in enumerate(lines):
        para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        para.alignment = align
        run = para.add_run()
        run.text = line
        run.font.size, run.font.bold, run.font.name = Pt(size), bold, FONT
        run.font.color.rgb = color
    return box


def bullets(slide, left, top, width, height, items, size=18, gap=8):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap = True
    for i, item in enumerate(items):
        para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        para.space_after = Pt(gap)
        head, _, tail = item.partition("|")
        run = para.add_run()
        run.text = "• " + head
        run.font.size, run.font.name, run.font.color.rgb = Pt(size), FONT, INK
        run.font.bold = bool(tail)
        if tail:
            rest = para.add_run()
            rest.text = " " + tail
            rest.font.size, rest.font.name, rest.font.color.rgb = Pt(size), FONT, MUTED
    return box


def shape(slide, kind, left, top, width, height, text="", fill=BLUE, color=WHITE, size=14, bold=True, line=None):
    s = slide.shapes.add_shape(kind, Inches(left), Inches(top), Inches(width), Inches(height))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
    s.shadow.inherit = False
    frame = s.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = Inches(0.06)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, line_text in enumerate(text.split("\n") if text else []):
        para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        para.alignment = PP_ALIGN.CENTER
        run = para.add_run()
        run.text = line_text
        run.font.size, run.font.bold, run.font.name = Pt(size if i == 0 else size - 3), bold and i == 0, FONT
        run.font.color.rgb = color
    return s


def arrow(slide, x1, y1, x2, y2, color=MUTED):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    conn.line.color.rgb = color
    conn.line.width = Pt(2)
    line = conn.line._get_or_add_ln()
    tail = line.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd", {"type": "triangle"})
    line.append(tail)
    return conn


def table(slide, left, top, width, rows, col_widths, size=13, header_fill=BLUE):
    shape_ = slide.shapes.add_table(len(rows), len(rows[0]), Inches(left), Inches(top), Inches(width),
                                    Inches(0.4 * len(rows)))
    tbl = shape_.table
    for c, w in enumerate(col_widths):
        tbl.columns[c].width = Inches(w)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = value
            cell.margin_left = cell.margin_right = Inches(0.08)
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size, run.font.name = Pt(size), FONT
                    run.font.bold = r == 0
                    run.font.color.rgb = WHITE if r == 0 else INK
            cell.fill.solid()
            cell.fill.fore_color.rgb = header_fill if r == 0 else (GREY if r % 2 else WHITE)
    return tbl


def crop(name: str, box: tuple[int, int, int, int]) -> Path:
    CROPS.mkdir(parents=True, exist_ok=True)
    target = CROPS / name
    with Image.open(SHOTS / name) as img:
        img.crop(box).save(target)
    return target


def picture(slide, path: Path, left, top, width=None, height=None, caption=None):
    pic = slide.shapes.add_picture(str(path), Inches(left), Inches(top),
                                   Inches(width) if width else None, Inches(height) if height else None)
    pic.line.color.rgb = RGBColor(0xD0, 0xD7, 0xDE)
    pic.line.width = Pt(1)
    if caption:
        text_box(slide, left, top + Emu(pic.height).inches + 0.05, Emu(pic.width).inches, 0.4, caption, 11, MUTED)
    return pic


def new_slide(title: str, kicker: str | None = None, notes: str = ""):
    slide = prs.slides.add_slide(BLANK)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(0.22), Inches(0.9), Inches(0.06))
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()
    if kicker:
        text_box(slide, 0.6, 0.35, 12, 0.35, kicker.upper(), 12, BLUE, bold=True)
    text_box(slide, 0.6, 0.62, 12.1, 1.0, title, 26, INK, bold=True)
    text_box(slide, 0.6, 7.05, 12, 0.3, "AI-native SDLC starter kit · github.com/melrasheed-learning/ai-native-sdlc", 10, MUTED)
    if notes:
        slide.notes_slide.notes_text_frame.text = notes
    return slide


# ---------------------------------------------------------------- 1 title
s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
bg.fill.solid()
bg.fill.fore_color.rgb = BLUE
bg.line.fill.background()
text_box(s, 0.8, 1.8, 11.5, 1.6, "The AI-native SDLC on GitHub and Microsoft", 44, WHITE, bold=True)
text_box(s, 0.8, 3.65, 11.5, 0.8, "From any ticket to production, and back", 26, WHITE)
text_box(s, 0.8, 4.7, 11.5, 0.9, ["A starter kit that maps Anthropic's AI-native SDLC playbook to",
                                   "GitHub Copilot, GitHub Agentic Workflows and Azure"], 16, WHITE)
s.notes_slide.notes_text_frame.text = (
    "This is a working kit, not a concept. Everything you'll see runs in a real GitHub Enterprise org and an Azure "
    "subscription: a .NET claim-status service, four human gates, agents in between, and a monitor that turns "
    "production problems back into work. We'll walk the loop once, then talk controls, evidence and adoption.")

# ---------------------------------------------------------------- 2 problem
s = new_slide("Code is no longer the bottleneck; the human-speed steps around it are", "Why change the SDLC",
              "The playbook's core argument: agents collapsed build time, but planning, review and release still move at "
              "human speed, and controls designed for human-written code stop matching reality. Either the review queue "
              "grows or code ships under-reviewed; a regulated enterprise can accept neither. So we redesign the "
              "lifecycle around artifacts and gates, and keep humans accountable for judgement.")
stages = [("Plan", 2.4), ("Design", 2.1), ("Build", 0.9), ("Review / test", 2.4), ("Deploy", 2.0), ("Maintain", 1.8)]
x = 0.6
for label, w in stages:
    fill = GREEN if label == "Build" else BLUE
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 2.3, w, 0.9, label, fill, WHITE, 16)
    x += w + 0.1
text_box(s, 0.8, 3.35, 11.5, 0.5, "Agents shrink Build to hours; the stages around it keep their length.", 16, MUTED)
bullets(s, 0.8, 4.1, 11.8, 2.6, [
    "Bottleneck moves|to plan, review and deploy, which still run at human speed",
    "Controls stop matching reality|line-by-line human review can't keep up with agent output",
    "Governance cost rises|exceptions still route through weekly committees",
    "The answer|every stage commits an artifact; humans approve at gates; controls are enforced as the agent acts",
], 17)

# ---------------------------------------------------------------- 3 the loop
s = new_slide("One loop, six stages, four human gates", "The AI-native SDLC",
              "Walk the loop left to right. Each stage ends by committing an artifact the next stage reads: intent, spec, "
              "plan, code and tests, review findings, a release record, and incidents that become new intents. Humans sit "
              "at four gates; agents work between them. The rule from the playbook: the agent may act up to the "
              "production gate and cannot pass it.")
loop = [("① Plan", "intent.md"), ("② Design", "spec.md + plan.md"), ("③ Build", "diff + tests"),
        ("④ Review", "PR + findings"), ("⑤ Deploy", "release record"), ("⑥ Maintain", "incident → intent")]
gates = {0: "G1 PO", 1: "G2 PO+TL", 3: "G3 code owner", 4: "G4 release mgr"}
x0, y0, w, h, step = 0.55, 2.55, 1.7, 1.05, 2.12
for i, (label, artifact) in enumerate(loop):
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x0 + i * step, y0, w, h, f"{label}\n{artifact}", BLUE, WHITE, 15)
    if i < len(loop) - 1:
        arrow(s, x0 + i * step + w, y0 + h / 2, x0 + (i + 1) * step, y0 + h / 2)
for i, label in gates.items():
    gx = x0 + i * step + w + 0.02 if i != 4 else x0 + 4 * step + w / 2 - 0.55
    gy = y0 - 1.15 if i != 4 else y0 + h + 0.25
    shape(s, MSO_SHAPE.DIAMOND, gx - (0.0 if i != 4 else 0), gy, 1.1, 0.95, label.replace(" ", "\n", 1), GATE, WHITE, 11)
# back arrow
back = s.shapes.add_shape(MSO_SHAPE.U_TURN_ARROW, Inches(x0 + 0.4), Inches(y0 + h + 0.45), Inches(10.8), Inches(1.1))
back.rotation = 180
back.fill.solid()
back.fill.fore_color.rgb = BLUE_LIGHT
back.line.fill.background()
text_box(s, 3.0, 5.0, 7.5, 0.5, "breach in production → new intent (back to Gate 1)", 15, BLUE, True, PP_ALIGN.CENTER)
text_box(s, 0.6, 6.25, 12, 0.6, "\"The agent may act up to the production gate and cannot pass it.\"  Nothing always-on: every stage "
         "starts from a gate event, a merge, a schedule or a dispatch.", 14, MUTED)

# ---------------------------------------------------------------- 4 intake
s = new_slide("Every channel lands as one canonical intent; a product owner accepts it", "① Plan · intake",
              "Tickets arrive from wherever people already work: the issue form, Copilot or any MCP client including "
              "Microsoft 365 Copilot and Copilot Studio, @GitHub in Teams, Jira automation, Azure Boards sync with "
              "write-back, and the production monitor. A read-only agent normalises them into the intent template and "
              "keeps the original text; untrusted text never reaches an agent that can write. Gate 1 is a label. Demo: Act 1.")
for i, ch in enumerate(["Issue form", "Copilot / MCP\n(VS Code, M365, Studio)", "@GitHub in Teams", "Jira automation",
                        "Azure Boards sync\n(AB# + write-back)", "Production monitor"]):
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.6, 1.95 + i * 0.78, 2.6, 0.62, ch, BLUE_LIGHT, INK, 13, line=BLUE)
    arrow(s, 3.2, 2.26 + i * 0.78, 3.75, 4.1)
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 3.75, 3.55, 1.9, 1.1, "Intent issue\nsrc:* + external ID", BLUE, WHITE, 14)
picture(s, crop("02-intent-issue.png", (110, 120, 1180, 1000)), 6.9, 1.95, height=4.75,
        caption="Live: intent #3 filed through the form")

# ---------------------------------------------------------------- 5 design
s = new_slide("Design and plan arrive as one pull request, reviewed by the people who own them", "② Design · Gate 2",
              "When the product owner accepts, a GitHub Agentic Workflow with the organisation's skills loaded writes "
              "intent.md, spec.md and plan.md into one pull request. Skills are policy: security, data classification, "
              "API design and accessibility. Conflicts are flagged, not hidden. CODEOWNERS sends spec to product owners "
              "and plan to tech leads; /revise iterates. Demo: Act 2.")
bullets(s, 0.6, 1.95, 6.4, 4.8, [
    "Trigger|intent:accepted by a write-access user (regulated: not the requester)",
    "Engine|GitHub Agentic Workflows: read-only agent; writes only via safe outputs",
    "Policy as skills|secure-api · data-classification · api-design · accessibility",
    "Artifacts|spec with numbered requirements and Areas of concern; plan with files, order, risks, proof",
    "Gate 2|CODEOWNERS: product owners (intent, spec), tech leads (plan); /revise <feedback>",
], 16)
table(s, 7.3, 2.0, 5.4, [["docs/changes/<n>-<slug>/", "Owner (Gate 2)"],
                          ["intent.md: what and why", "product-owners"],
                          ["spec.md: requirements + design", "product-owners"],
                          ["plan.md: files, order, risks, proof", "tech-leads"]], [3.4, 2.0], 14)

# ---------------------------------------------------------------- 6 build
s = new_slide("The Copilot cloud agent builds exactly the approved plan, tests first", "③ Build",
              "Merging the design PR opens a locked build task, written by the workflow rather than an agent. The tech "
              "lead assigns it to Copilot with the implementer agent: that click is the delegation decision. Copilot "
              "works in a sandbox behind a firewall, reads AGENTS.md and the skills, writes the tests first, asks a "
              "verifier agent to check its work, and opens a draft PR. Hooks block edits to pipelines and guardrails. Demo: Act 3.")
for i, (label, sub) in enumerate([("Design PR merged", "Gate 2"), ("Locked build task", "handoff.yml"),
                                  ("Assign to Copilot", "implementer agent"), ("Tests first → code", "feedback loop"),
                                  ("Verifier pass", "fresh context"), ("Draft PR", "links plan + intent")]):
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.6 + i * 2.1, 2.1, 1.85, 1.0, f"{label}\n{sub}", BLUE if i != 2 else GATE, WHITE, 14)
    if i < 5:
        arrow(s, 0.6 + i * 2.1 + 1.85, 2.6, 0.6 + (i + 1) * 2.1, 2.6)
bullets(s, 0.6, 3.6, 12, 3.2, [
    "Institutional knowledge|AGENTS.md (under one page) + 5 skills, each with a named policy owner",
    "Guardrail hook (preToolUse)|denies edits to .github/, infra/, AGENTS.md; deploy commands; deleting tests",
    "Sandbox|ephemeral, firewall-restricted egress, own branch, cannot approve or merge",
    "Alternatives|shared Copilot Automation (private repos) or a gh-aw build workflow (fully as code)",
], 16)

# ---------------------------------------------------------------- 7 review
s = new_slide("Three review layers before a human code owner decides", "④ Test and review · Gate 3",
              "Agent PRs don't run CI until a human approves the run. Then three layers: deterministic checks, including "
              "test-integrity (an agent can't weaken the tests on the code it's fixing) and plan-conformance (the diff "
              "matches the approved plan); Copilot code review following REVIEW.md; and a compliance reviewer comparing the "
              "diff with spec and plan. The person who assigned Copilot cannot approve its PR. Demo: Act 4.")
layers = [("Deterministic checks", "build-test · test-integrity · plan-conformance · CodeQL · dependency review", GREEN),
          ("Copilot code review", "REVIEW.md: bugs / security / compliance passes, severity, nit cap", BLUE),
          ("Compliance reviewer (gh-aw)", "FR-n → implemented → tested; deviations from plan.md; COMMENT only", BLUE)]
for i, (title, sub) in enumerate([(a, b) for a, b, _ in layers]):
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.9 + i * 0.35, 2.0 + i * 1.05, 8.2 - i * 0.7, 0.9, f"{title}\n{sub}", layers[i][2], WHITE, 16)
shape(s, MSO_SHAPE.DIAMOND, 9.8, 2.35, 2.7, 2.2, "Gate 3\ncode owner ≠ requester", GATE, WHITE, 16)
arrow(s, 9.1, 3.45, 9.8, 3.45)
bullets(s, 0.9, 5.4, 11.5, 1.4, [
    "Ruleset|code-owner review · last-push approval · required checks · CodeQL gate · Copilot review on push",
    "Circuit breaker|3 failed CI rounds → needs-human; Copilot review approvals stay off",
], 15)

# ---------------------------------------------------------------- 8 deploy
s = new_slide("Blue/green on Azure: candidate at 0%, smoke-tested, released only at Gate 4", "⑤ Deploy · Gate 4",
              "No agent runs in the deploy path. One image per commit with a provenance attestation; a new Container Apps "
              "revision at zero traffic, labelled candidate and smoke-tested on its own URL; then the production "
              "environment waits for a release manager who did not trigger it. OIDC only: no stored Azure secrets. "
              "Rollback is the same traffic switch in reverse, rehearsed before the first release. Demo: Act 5.")
picture(s, crop("04-deploy-run.png", (360, 180, 1580, 860)), 0.6, 1.9, width=7.6,
        caption="Live: Deploy #1, candidate stage → Gate 4 approval → production")
bullets(s, 8.6, 1.95, 4.3, 4.9, [
    "Build once|image tagged with the SHA + SLSA provenance",
    "Candidate|new revision @0%, own URL, smoke tests",
    "Gate 4|production environment, release-managers, prevent self-review",
    "OIDC|immutable subjects per environment; no secrets",
    "Rollback|traffic back to the 'previous' revision",
], 15)

# ---------------------------------------------------------------- 9 maintain
s = new_slide("Production problems become new intents, detected deterministically", "⑥ Maintain · closing the loop",
              "A scheduled workflow reads Application Insights through a read-only identity and applies control bands with "
              "Western Electric rules; no model is involved in detection. At 3 sigma it opens an incident intent with "
              "evidence: failing route, sample URLs, exception frames, the release. The rollback rule is deterministic, "
              "and here it says no: the defect predates the release, so fix forward. A read-only agent writes the "
              "diagnosis and we're back at Gate 1. Demo: Act 6.")
picture(s, crop("03-incident-issue.png", (140, 560, 1040, 1300)), 0.6, 1.95, width=5.6,
        caption="Live: incident #6, opened by the monitor (evidence section)")
table(s, 6.5, 1.95, 6.2, [["Band", "Action (bands.yaml)"],
                          ["1σ", "log"],
                          ["2σ", "incident + read-only diagnosis"],
                          ["3σ", "incident intent; rollback only if a release broke requests an earlier one served cleanly"]], [0.8, 5.4], 14)
bullets(s, 6.5, 4.1, 6.2, 2.7, [
    "Deterministic|unit-tested detector; dedupe by fingerprint; cooldown",
    "Read-only|monitor identity can't deploy; diagnosis agent can't edit",
    "Every incident|becomes an eval once fixed",
], 15)

# ---------------------------------------------------------------- 10 pairs
s = new_slide("Every advisory control has a deterministic control behind it", "Governance",
              "Skills and instructions make violations rare; server-side controls make them close to impossible. Walk two or "
              "three rows: the plan, the tests, and the guardrails. This is the playbook's skills-versus-hooks principle, "
              "implemented with GitHub and Azure controls that agents cannot switch off.")
table(s, 0.6, 1.95, 12.1, [
    ["Policy", "Advisory (skills, instructions)", "Deterministic (enforced by GitHub/Azure)"],
    ["Implement only what was approved", "implementer agent, build task", "plan-conformance check · Gate 3"],
    ["Don't weaken tests", "AGENTS.md, test instructions", "test-integrity check · hook · CODEOWNERS"],
    ["No PII in responses or logs", "data-classification skill", "integration test · eval · Gate 3"],
    ["Secure APIs", "secure-api skill", "CodeQL ruleset gate · dependency review · push protection"],
    ["Agents don't change guardrails", "AGENTS.md", "hook · gh-aw protected files · CODEOWNERS"],
    ["Agents don't deploy", "agent instructions", "no Azure credentials · OIDC bound to environments"],
    ["Untrusted ticket text", "capture-intent skill", "read-only intake · gate before write · threat detection"],
], [3.4, 3.6, 5.1], 14)

# ---------------------------------------------------------------- 11 mapping
s = new_slide("The playbook maps one-to-one onto GitHub and Microsoft", "Playbook → GitHub",
              "For customers who've read the Anthropic playbook: every concept has a native equivalent, generally available "
              "today. The full mapping, with all 16 plays, the source-of-truth sidebar and the managed-settings example, "
              "is in docs/playbook-mapping.md.")
table(s, 0.6, 1.95, 12.1, [
    ["Playbook (Claude)", "GitHub and Microsoft"],
    ["CLAUDE.md", "AGENTS.md (cloud agent, CLI, VS Code, code review)"],
    ["Skills · subagents", "Agent Skills (.github/skills) · custom agents (.github/agents)"],
    ["Hooks · managed settings", "Copilot hooks (.github/hooks) · enterprise AI controls, firewall, policies"],
    ["claude -p · claude-code-action", "GitHub Agentic Workflows (GA) · copilot -p"],
    ["Plan mode · auto mode", "Copilot plan mode · Copilot cloud agent"],
    ["Code Review service", "Copilot code review (REVIEW.md, auto-requested by ruleset)"],
    ["Claude Tag (on call in chat)", "@GitHub in Teams/Slack · Azure SRE Agent"],
    ["Claude Security (scheduled scans)", "GitHub Advanced Security: CodeQL, Autofix, campaigns; Defender for Cloud"],
    ["claude.ai / Cowork for non-engineers", "Microsoft 365 Copilot, Copilot Studio, GitHub MCP server"],
], [4.4, 7.7], 14)

# ---------------------------------------------------------------- 12 evidence
s = new_slide("Auditors get the evidence without asking for it", "Evidence and control",
              "The repository is the audit trail. Every intent carries a journey card rebuilt from GitHub events: who asked, "
              "who accepted, the design PR and its approvers, the build PR with checks and approvers, the release and its "
              "approver. Every release produces an evidence pack mapped to common change-management controls. Mapped to, "
              "not compliant with: the customer's compliance team decides.")
bullets(s, 0.6, 1.95, 6.2, 4.9, [
    "Journey card|on every intent: G1 → design PR → build PR → release → incidents",
    "Evidence pack|per release; mapped to ISO 27001 A.8.32, DORA RTS 16–17, PCI DSS 6.2.3.1 / 6.5.1, NCA ECC 1-6",
    "Agent activity|signed, co-authored commits · audit log actor:Copilot · session logs · gh aw audit",
    "Profiles|standard or regulated (2 approvals, plan required, gated rollback)",
    "Kill switch|SDLC_ENABLED=false; drill it quarterly",
], 16)
picture(s, crop("10-app-ok.png", (340, 80, 940, 530)), 7.3, 2.0, width=5.4, caption="The demo app: claim status self-service")

# ---------------------------------------------------------------- 13 objections
s = new_slide("The questions every customer asks, answered with controls", "Customer concerns",
              "Pick the three your audience cares about most. The pattern: answer with architecture and controls, not "
              "assurances, and be candid where there are gaps, for example Copilot data residency outside the US and EU. "
              "Full answers with sources are in docs/faq.md.")
objections = [("A ticket will hijack the agent", "Read-only intake; write only after a human gate"),
              ("Auditors need SoD", "Requester can't approve; release ≠ merger"),
              ("Regulators won't allow it", "No ban found; same controls, evidence pack"),
              ("Data residency / training", "No training on Business/Enterprise; residency US+EU"),
              ("AI slop drowns reviewers", "Three review layers; small PRs; nit cap"),
              ("Agents cheat or go rogue", "test-integrity, hooks, caps, kill switch"),
              ("Costs will explode", "Per-run credit caps; budgets; cost per change"),
              ("Productivity isn't real", "Baseline, pilot, compare: scorecard"),
              ("People will deskill", "Humans own design, review, on-call"),
              ("Closed loop is reckless", "Deterministic detection; tiered autonomy")]
for i, (q, a) in enumerate(objections):
    col, row = i % 2, i // 2
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.6 + col * 6.15, 1.95 + row * 0.98, 5.95, 0.85, f"{q}\n{a}",
          BLUE_LIGHT if col == 0 else GREY, INK, 15, line=BLUE)

# ---------------------------------------------------------------- 14 ladder
s = new_slide("Adopt it in steps: one variable moves the autonomy dial", "Adoption",
              "Nobody starts with a closed loop. The ladder maps to one repository variable, SDLC_AUTONOMY, so promotion "
              "is a reviewed one-line change. Promote on evidence held for two weeks; demote immediately after an escaped "
              "defect. The six-week pilot plan is in docs/adoption.md. Off the ladder: unattended merges or production deploys.")
steps = [("L0 Assist", "IDE suggestions and chat"), ("L1 Draft", "agents draft intent, spec, plan"),
         ("L2 Delegate", "Copilot builds risk:low plans"), ("L3 Build", "Copilot builds every accepted plan"),
         ("L4 Closed loop", "monitor → incident intents, rollback rule")]
for i, (label, sub) in enumerate(steps):
    shape(s, MSO_SHAPE.RECTANGLE, 0.8 + i * 2.45, 5.3 - i * 0.7, 2.3, 0.75 + i * 0.7, f"{label}\n{sub}",
          BLUE if i else MUTED, WHITE, 15)
text_box(s, 0.8, 6.45, 11.8, 0.5, "Promote when metrics hold for two weeks · demote after any escaped defect · humans always approve production",
         14, MUTED)

# ---------------------------------------------------------------- 15 what it takes
s = new_slide("What it takes: about 45 minutes, a GitHub org and an Azure subscription", "Getting started",
              "Three scripts: provision Azure (OIDC identities, no secrets), bootstrap GitHub controls (teams, rulesets, "
              "environments, labels), and doctor to verify. Three one-time org settings. Runtime cost is about ten to "
              "fifteen dollars a month idle on Container Apps, plus AI credits for agent runs, capped per run.")
table(s, 0.6, 1.95, 7.2, [["Step", "Command"],
                          ["Create from template", "gh repo create <org>/<name> --template …"],
                          ["Azure (OIDC, no secrets)", "pwsh scripts/provision-azure.ps1"],
                          ["GitHub controls", "pwsh scripts/bootstrap.ps1 -SecondApprover <login>"],
                          ["Preflight", "pwsh scripts/doctor.ps1"],
                          ["First release", "Actions → Deploy → approve Gate 4"]], [2.6, 4.6], 13)
bullets(s, 8.2, 1.95, 4.6, 4.8, [
    "Org settings|Copilot CLI billed to org · Actions may open PRs · Copilot review approvals off",
    "Plans|Copilot Business/Enterprise; GHEC for private-repo environment reviewers",
    "Cost|≈ $10–15/month Azure idle + AI credits (capped per run)",
], 15)

# ---------------------------------------------------------------- 16 next steps
s = new_slide("Next steps", "Call to action",
              "Close with concrete next steps. Offer the live demo first, then a pilot: one service, one team, baseline "
              "the scorecard, start at L1 and promote on evidence.")
for i, (label, sub) in enumerate([("1 · See it live", "35-minute demo, all six stages"),
                                  ("2 · Pick a pilot", "one service, one team, six weeks"),
                                  ("3 · Baseline", "scorecard + DORA before agents"),
                                  ("4 · Start at L1", "promote on evidence")]):
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.6 + i * 3.1, 2.3, 2.85, 1.6, f"{label}\n{sub}", BLUE, WHITE, 18)
text_box(s, 0.6, 4.4, 12, 1.0, ["github.com/melrasheed-learning/ai-native-sdlc",
                                "docs/playbook-mapping.md · docs/faq.md · docs/adoption.md · docs/demo-script.md"], 16, MUTED)

prs.save(OUT)
print(f"wrote {OUT} ({len(prs.slides)} slides)")
