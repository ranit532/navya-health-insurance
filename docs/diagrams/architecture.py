"""Navya Health Insurance: AWS reference architecture, laid out on a fixed grid.

Graphviz cannot hold a clean column layout for a hub-and-spoke system, so this
script places every icon, box and right-angled arrow itself and writes an SVG
with the official AWS icons (from the `diagrams` package) embedded. PNG export:
`node docs/diagrams/svg2png.mjs` (uses the Playwright Chromium from frontend/).

Run: make diagrams   ->  docs/diagrams/00-architecture.svg and .png
This is the TARGET design; check it against `terraform state list` after deploys.
"""

from __future__ import annotations

import base64
from html import escape
from pathlib import Path

import diagrams
from diagrams.aws.compute import ECR, Fargate, Lambda
from diagrams.aws.cost import Budgets
from diagrams.aws.database import Dynamodb, ElastiCache
from diagrams.aws.devtools import Codebuild, XRay
from diagrams.aws.general import Users
from diagrams.aws.integration import SNS, SQS, Eventbridge, EventbridgeScheduler, StepFunctions
from diagrams.aws.management import Cloudtrail, Cloudwatch, ParameterStore
from diagrams.aws.ml import Bedrock
from diagrams.aws.network import APIGateway, CloudFront, Endpoint
from diagrams.aws.security import IAM, KMS, WAF, Cognito
from diagrams.aws.storage import S3

OUT = Path(__file__).parent
W, H = 2400, 1560
ICON = 64
FONT = "Helvetica, Arial, sans-serif"
INK = "#1F2937"
MUTED = "#4B5563"
LINE = "#374151"

parts: list[str] = []


def icon_uri(cls: type) -> str:
    base = Path(diagrams.__file__).parent.parent / cls._icon_dir / cls._icon  # type: ignore[attr-defined]
    return "data:image/png;base64," + base64.b64encode(base.read_bytes()).decode()


def text(
    x: float,
    y: float,
    s: str,
    size: float = 11,
    weight: str = "normal",
    fill: str = MUTED,
    anchor: str = "middle",
) -> None:
    parts.append(
        f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>'
    )


def cluster(
    x: float, y: float, w: float, h: float, title: str, fill: str, stroke: str, dashed: bool = False
) -> None:
    dash = ' stroke-dasharray="7 5"' if dashed else ""
    parts.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="1.6"{dash}/>'
    )
    for i, line in enumerate(title.split("\n")):
        text(
            x + w / 2,
            y + 24 + i * 16,
            line,
            size=14 if i == 0 else 11.5,
            weight="bold" if i == 0 else "normal",
            fill=INK if i == 0 else MUTED,
        )


def node(cls: type, cx: float, cy: float, name: str, *desc: str, runtime: bool = False) -> None:
    parts.append(
        f'<image href="{icon_uri(cls)}" x="{cx - ICON / 2}" y="{cy - ICON / 2}" '
        f'width="{ICON}" height="{ICON}"/>'
    )
    text(cx, cy + ICON / 2 + 16, name, size=12, weight="bold", fill=INK)
    for i, d in enumerate(desc):
        text(cx, cy + ICON / 2 + 31 + i * 14, d, size=10.5)
    if runtime:
        y = cy + ICON / 2 + 31 + len(desc) * 14 + 2
        parts.append(
            f'<rect x="{cx - 30}" y="{y - 11}" width="60" height="15" rx="7" '
            f'fill="#FFF7ED" stroke="#D9822B" stroke-dasharray="3 2"/>'
        )
        text(cx, y, "runtime", size=9.5, weight="bold", fill="#B45309")


def arrow(
    pts: list[tuple[float, float]],
    label: str = "",
    seg: int = 0,
    dashed: bool = False,
    color: str = LINE,
    width: float = 1.5,
    head: bool = True,
    halo: bool = False,
    lpos: float = 0.5,
    loff: tuple[float, float] = (0, -6),
) -> None:
    d = "M " + " L ".join(f"{x} {y}" for x, y in pts)
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    marker = f' marker-end="url(#h-{color.strip("#")})"' if head else ""
    if halo:
        parts.append(f'<path d="{d}" fill="none" stroke="white" stroke-width="{width + 6}"/>')
    parts.append(
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{dash}{marker}/>'
    )
    if label:
        (x1, y1), (x2, y2) = pts[seg], pts[seg + 1]
        lx, ly = x1 + (x2 - x1) * lpos + loff[0], y1 + (y2 - y1) * lpos + loff[1]
        wpx = 6.2 * len(label) + 8
        parts.append(
            f'<rect x="{lx - wpx / 2}" y="{ly - 11}" width="{wpx}" height="15" rx="3" '
            f'fill="white" opacity="0.92"/>'
        )
        text(lx, ly, label, size=10.5, weight="bold", fill=color if color != LINE else "#111827")


def stage_box(x: float, y: float, w: float, label: str, fill: str) -> None:
    parts.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="40" rx="7" fill="{fill}" '
        f'stroke="#6B7280" stroke-width="1.1"/>'
    )
    text(x + w / 2, y + 25, label, size=12, weight="bold", fill=INK)


def build() -> str:
    parts.clear()
    colors = ["374151", "D9822B", "B91C1C", "2563EB", "6B7280"]
    defs = "".join(
        f'<marker id="h-{c}" viewBox="0 0 10 10" refX="9" refY="5" '
        f'markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#{c}"/></marker>'
        for c in colors
    )
    parts.append(f'<rect width="{W}" height="{H}" fill="white"/>')
    text(
        W / 2,
        44,
        "Navya Health Insurance: claims intake and coverage platform on AWS",
        size=24,
        weight="bold",
        fill=INK,
    )
    text(
        W / 2,
        68,
        "Region ap-south-1 (Mumbai) · Amazon Bedrock India inference profiles (in.*) · "
        "solid border = persistent stack, dashed border = runtime stack (start.sh / stop.sh)",
        size=12.5,
    )

    # ---- top bar: security, identity and operations
    cluster(40, 88, 2320, 150, "Security, identity and operations", "#F3F4F6", "#9CA3AF")
    top = [
        (IAM, "AWS IAM", "least-privilege roles", "GitHub OIDC, no keys"),
        (KMS, "AWS KMS", "encrypts data, logs", "and Terraform state"),
        (ParameterStore, "SSM Parameter Store", "configuration", "no secrets in code"),
        (Cloudtrail, "AWS CloudTrail", "management events", ""),
        (WAF, "AWS WAF", "on CloudFront", "(prod profile)"),
        (Budgets, "AWS Budgets", "alerts at 50 / 80 / 100%", "of 50 USD a month"),
    ]
    for i, (cls, name, d1, d2) in enumerate(top):
        node(cls, 180 + i * 330, 152, name, d1, *([d2] if d2 else []))
    node(SNS, 2260, 152, "Amazon SNS", "alert email")
    arrow([(1862, 152), (2222, 152)], "budget alerts", dashed=True)

    # ---- columns
    cy0, ch = 262, 790
    cluster(40, cy0, 440, ch, "Users and edge\ninternet-facing", "#FDF2E9", "#E8A87C")
    cluster(
        510,
        cy0,
        300,
        ch,
        "Application\nprivate subnets, no public IP",
        "#E8F0FB",
        "#5B8DD6",
        dashed=True,
    )
    cluster(
        840, cy0, 270, ch, "AI safety · stage 1\nguardrails and tokeniser", "#E9F7F2", "#4FB394"
    )
    cluster(
        1140,
        cy0,
        270,
        ch,
        "Cache and retrieval · stages 2, 3\ndate-filtered RAG",
        "#E9F7F2",
        "#4FB394",
    )
    cluster(
        1440, cy0, 300, ch, "Models · stage 5\nAmazon Bedrock, in.* profiles", "#FEF6DC", "#E3B93C"
    )
    cluster(
        1770,
        cy0,
        290,
        ch,
        "Review and records · stages 8, 7, 8b\nhuman decides",
        "#F3EEFB",
        "#9A7FD1",
    )
    cluster(2090, cy0, 270, ch, "Observability · stage 6\nOpenTelemetry", "#F3F4F6", "#9CA3AF")

    # edge column
    node(Users, 110, 560, "Users", "customers, adjusters,", "admins")
    node(S3, 400, 360, "Amazon S3", "React web bucket (OAC)")
    node(CloudFront, 250, 470, "Amazon CloudFront", "web app, security headers")
    node(APIGateway, 400, 600, "API Gateway", "HTTP API, JWT authorizer,", "throttling")
    node(Cognito, 250, 780, "Amazon Cognito", "PKCE login, MFA for staff")
    arrow([(110, 528), (110, 470), (218, 470)], "HTTPS", seg=1, lpos=0.45)
    arrow([(110, 662), (110, 780), (218, 780)], "sign in", seg=1, lpos=0.5)
    arrow([(250, 438), (250, 360), (368, 360)], "static files", seg=1, lpos=0.5)
    arrow([(282, 478), (342, 478), (342, 592), (368, 592)], "/api", seg=1, lpos=0.5, loff=(0, 0))
    arrow(
        [(368, 612), (308, 612), (308, 780), (282, 780)],
        "verify JWT",
        seg=1,
        lpos=0.62,
        dashed=True,
        loff=(0, 0),
    )

    # application column
    node(ECR, 660, 360, "Amazon ECR", "API container image")
    node(
        Fargate,
        660,
        600,
        "Amazon ECS on Fargate",
        "FastAPI pipeline, stages 0b-8b,",
        "model gateway (stage 4)",
        runtime=True,
    )
    node(
        Endpoint,
        660,
        860,
        "VPC endpoints",
        "private AWS access,",
        "no internet egress",
        runtime=True,
    )
    arrow([(660, 418), (660, 566)], "image", lpos=0.45, loff=(0, 0))
    arrow([(432, 600), (626, 600)], "VPC link", lpos=0.55)
    arrow([(660, 708), (660, 826)], "AWS calls", lpos=0.5, loff=(0, 0))

    # bus: every pipeline call leaves through the VPC endpoints
    bus_y = 1088
    arrow([(660, 978), (660, bus_y), (2120, bus_y)], head=False, width=2.2, color="#2563EB")
    text(
        1635,
        bus_y + 18,
        "private calls from the pipeline through VPC endpoints",
        size=11,
        weight="bold",
        fill="#2563EB",
    )

    def spine(x: float, targets: list[tuple[float, float, str]]) -> None:
        top_y = min(t[1] for t in targets)
        arrow([(x, bus_y), (x, top_y)], head=False, width=2.2, color="#2563EB")
        for tx, ty, lab in targets:
            arrow([(x, ty), (tx - ICON / 2 - 4, ty)], lab, color="#2563EB", lpos=0.5)

    # AI safety
    node(
        Bedrock,
        1010,
        420,
        "Bedrock Guardrails",
        "ApplyGuardrail on input,",
        "documents, retrieved text",
        "and output (stage 8)",
    )
    node(
        Dynamodb,
        1010,
        720,
        "DynamoDB token vault",
        "Aadhaar, PAN, policy no.",
        "KMS-encrypted, TTL",
    )
    spine(870, [(1010, 420, "1, 8"), (1010, 720, "tokens")])

    # cache and retrieval
    node(
        ElastiCache,
        1310,
        420,
        "ElastiCache Serverless",
        "Valkey vector search,",
        "threshold 0.95",
        runtime=True,
    )
    node(
        Bedrock,
        1310,
        720,
        "Bedrock Knowledge Base",
        "S3 Vectors, Titan v2 embeddings,",
        "effective_from <= loss < to",
    )
    spine(1170, [(1310, 420, "2"), (1310, 720, "3")])

    # models
    node(Bedrock, 1610, 400, "Claude Sonnet 5", "primary: triage, answers")
    node(Bedrock, 1610, 620, "Claude Sonnet 5.6", "challenger, judge")
    node(Bedrock, 1610, 840, "Claude Haiku 5.5", "extraction, repair")
    spine(1470, [(1610, 400, "5"), (1610, 840, "5")])
    arrow(
        [(1642, 400), (1705, 400), (1705, 620), (1646, 620)],
        "fallback",
        seg=1,
        dashed=True,
        loff=(0, 0),
    )

    # records
    node(Dynamodb, 1940, 400, "DynamoDB", "runs and stage events")
    node(Dynamodb, 1940, 620, "DynamoDB", "adjuster queue,", "hash-chained audit log")
    node(S3, 1940, 860, "Amazon S3", "claim documents,", "quarantine prefix")
    spine(1800, [(1940, 400, "events"), (1940, 620, "8b"), (1940, 860, "uploads")])

    # observability
    node(XRay, 2250, 420, "AWS X-Ray", "one span per stage")
    node(Cloudwatch, 2250, 720, "Amazon CloudWatch", "logs, metrics, alarms")
    spine(2120, [(2250, 420, "traces"), (2250, 720, "logs")])
    arrow(
        [(2282, 712), (2335, 712), (2335, 160), (2294, 160)],
        "alarms",
        seg=1,
        dashed=True,
        lpos=0.55,
        loff=(0, 0),
    )

    # ---- lower lanes
    lane_y, lane_h = 1118, 250
    cluster(40, lane_y, 770, lane_h, "Cost control · auto-stop", "#F3F4F6", "#9CA3AF")
    node(EventbridgeScheduler, 200, 1225, "EventBridge Scheduler", "session expiry and 23:00 IST")
    node(Codebuild, 560, 1225, "AWS CodeBuild", "destroys the runtime", "stack only, emails result")
    arrow([(232, 1225), (526, 1225)], "trigger")
    arrow(
        [(560, 1191), (560, 1052)],
        "destroy runtime stack",
        color="#D9822B",
        width=2.4,
        lpos=0.78,
        loff=(-90, 4),
    )

    cluster(
        840,
        lane_y,
        1520,
        lane_h,
        "Document ingestion · persistent stack\nworks while the runtime is stopped",
        "#F3F4F6",
        "#9CA3AF",
    )
    node(S3, 960, 1240, "Amazon S3", "policy wordings upload")
    node(Eventbridge, 1130, 1240, "Amazon EventBridge", "object created")
    node(
        StepFunctions,
        1310,
        1240,
        "AWS Step Functions",
        "validate, scan, version,",
        "clear affected cache",
    )
    node(Lambda, 1610, 1240, "AWS Lambda", "ingestion steps,", "PII scan, registry")
    node(SQS, 1940, 1240, "Amazon SQS", "dead-letter queue")
    arrow([(992, 1240), (1096, 1240)])
    arrow([(1162, 1240), (1276, 1240)])
    arrow([(1342, 1240), (1576, 1240)], "invoke")
    arrow([(1642, 1240), (1906, 1240)], "on failure", dashed=True, color="#B91C1C")
    arrow([(1310, 1206), (1310, 808)], "start KB sync", halo=True, lpos=0.62, loff=(0, 0))

    # ---- request lane
    ry = 1400
    cluster(40, ry - 14, 2320, 82, "", "#FFFFFF", "#9CA3AF", dashed=True)
    stages = [
        ("0a  Login", "#FDE7D6"),
        ("0b  Access", "#FDE7D6"),
        ("1  Guardrails", "#D7F0E6"),
        ("2  Cache", "#D7F0E6"),
        ("3  RAG", "#D7F0E6"),
        ("4  Gateway", "#DCE8FB"),
        ("5  LLM", "#FCEFC3"),
        ("8  Validate", "#E6DDF7"),
        ("7  Evaluate", "#E6DDF7"),
        ("8b  Adjuster", "#E6DDF7"),
        ("6  Trace", "#E5E7EB"),
    ]
    bw, gap = 160, (2300 - 11 * 160) / 10
    for i, (lab, fill) in enumerate(stages):
        x = 50 + i * (bw + gap)
        stage_box(x, ry + 6, bw, lab, fill)
        if i:
            arrow([(x - gap + 2, ry + 26), (x - 3, ry + 26)])
    text(
        W / 2,
        ry + 94,
        "Request flow in run order: POST /runs returns a run_id at once, each stage writes an "
        "event, the web app polls GET /runs/{id}. The model only drafts; a human adjuster decides.",
        size=12.5,
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}"><defs>{defs}</defs>' + "".join(parts) + "</svg>"
    )


if __name__ == "__main__":
    (OUT / "00-architecture.svg").write_text(build())
    print("wrote 00-architecture.svg (run svg2png.mjs for the PNG)")
