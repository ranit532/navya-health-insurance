"""Generate the architecture diagrams (PNG + SVG). Run with: make diagrams.

Colours: persistent resources (survive stop.sh) are blue; runtime resources
(created by start.sh, destroyed by stop.sh) are orange. Stage numbers match the code.
Phase 0: these show the TARGET design. They are checked against `terraform state list`
after each deployment.
"""

from __future__ import annotations

import base64
import re
from collections.abc import Callable
from pathlib import Path

from diagrams import Cluster, Diagram, Edge
from diagrams.aws.compute import ECR, Fargate, Lambda
from diagrams.aws.cost import Budgets
from diagrams.aws.database import Dynamodb, ElastiCache
from diagrams.aws.devtools import Codebuild, XRay
from diagrams.aws.general import Users
from diagrams.aws.integration import SQS, Eventbridge, EventbridgeScheduler, StepFunctions
from diagrams.aws.management import Cloudwatch
from diagrams.aws.ml import Bedrock, Textract
from diagrams.aws.network import APIGateway, CloudFront, CloudMap, Endpoint
from diagrams.aws.security import KMS, Cognito, IAMRole
from diagrams.aws.storage import S3
from diagrams.onprem.ci import GithubActions
from diagrams.onprem.iac import Terraform
from diagrams.onprem.vcs import Github

OUT = Path(__file__).parent
PERSISTENT = {"bgcolor": "#E8F1FB", "pencolor": "#2E6DB4", "fontsize": "13"}
RUNTIME = {"bgcolor": "#FFF1E0", "pencolor": "#D9822B", "fontsize": "13", "style": "dashed"}
NEUTRAL = {"bgcolor": "#F5F5F5", "pencolor": "#888888", "fontsize": "13"}
GRAPH = {"fontsize": "20", "pad": "0.6", "nodesep": "0.7", "ranksep": "1.0", "splines": "spline"}
NODE = {"fontsize": "12"}


def render(name: str, title: str, direction: str, body: Callable[[], None]) -> None:
    for fmt in ("png", "svg"):
        with Diagram(
            title,
            filename=str(OUT / name),
            outformat=fmt,
            show=False,
            direction=direction,
            graph_attr=GRAPH,
            node_attr=NODE,
        ):
            body()
    inline_svg_icons(OUT / f"{name}.svg")


def inline_svg_icons(svg: Path) -> None:
    """Graphviz links icons by absolute local path, which breaks in a browser and leaks the
    build machine's paths. Embed each icon as a data URI so the SVG stands alone."""

    def embed(m: re.Match[str]) -> str:
        data = base64.b64encode(Path(m.group(1)).read_bytes()).decode()
        return f'xlink:href="data:image/png;base64,{data}"'

    text = re.sub(r'xlink:href="(/[^"]+\.png)"', embed, svg.read_text())
    svg.write_text(text)


def deployment() -> None:
    users = Users("Claimant / adjuster /\nadmin (browser)")
    with Cluster("AWS account, region ap-south-1 (Mumbai)", graph_attr=NEUTRAL):
        with Cluster("Persistent: edge + identity", graph_attr=PERSISTENT):
            cf = CloudFront("CloudFront\n(+WAF in prod)")
            web = S3("S3 React app\n(OAC)")
            cognito = Cognito("Cognito\n(no self sign-up)")
            api = APIGateway("HTTP API\nJWT authorizer")
        with (
            Cluster("VPC, 1 AZ in dev, private subnets only", graph_attr=NEUTRAL),
            Cluster("Runtime (start.sh creates, stop.sh destroys)", graph_attr=RUNTIME),
        ):
            link = CloudMap("VPC link +\nCloud Map")
            ecs = Fargate("ECS Fargate\nFastAPI")
            cache = ElastiCache("ElastiCache\nServerless Valkey")
            vpce = Endpoint("Interface\nendpoints")
        with Cluster("Persistent: AI (Bedrock)", graph_attr=PERSISTENT):
            guard = Bedrock("Guardrails")
            kb = Bedrock("Knowledge Base\nS3 Vectors")
            llm = Bedrock("LLM\nin.* profiles")
        with Cluster("Persistent: data + ingestion", graph_attr=PERSISTENT):
            ddb = Dynamodb("DynamoDB\nruns, tokens, audit")
            docs = S3("S3 documents\n(quarantine/clean)")
            ingest = StepFunctions("Ingestion\nStep Functions")
            kms = KMS("KMS\n(all data stores)")
        with Cluster("Persistent: ops + cost", graph_attr=PERSISTENT):
            ecr = ECR("ECR")
            obs = Cloudwatch("CloudWatch\nlogs, alarms")
            sched = EventbridgeScheduler("Scheduler\nexpiry + nightly")
            autostop = Codebuild("Auto-stop\nCodeBuild")
            budget = Budgets("Budget\n50/80/100%")

    users >> cf >> web
    users >> Edge(label="login (PKCE)") >> cognito
    users >> Edge(label="HTTPS + JWT") >> api >> link >> ecs
    ecs >> cache
    ecs >> vpce
    vpce >> Edge(style="dashed") >> [guard, kb, llm]
    ecs >> Edge(label="gateway\nendpoint") >> ddb
    docs >> ingest >> Edge(label="sync") >> kb
    ecr >> Edge(style="dotted") >> ecs
    ecs >> Edge(style="dotted") >> obs
    sched >> autostop
    autostop >> Edge(color="#D9822B", style="bold") >> link
    budget >> Edge(style="dotted") >> obs
    kms >> Edge(style="invis") >> ddb


def request_flow() -> None:
    user = Users("User")
    s0a = APIGateway("0a Edge + login\nHTTP API, Cognito JWT")
    s0b = Fargate("0b Session + access\ntenant/role from token")
    s1 = Bedrock("1 Input guardrails\n+ PII tokeniser")
    s2 = ElastiCache("2 Semantic cache\n(general Qs only)")
    s3 = Bedrock("3 RAG\nKB, date-of-loss filter")
    s4 = Fargate("4 Model gateway\nretry, breaker, budget")
    s5 = Bedrock("5 LLM\nin.anthropic.*")
    s8 = Fargate("8 Output validation\nschema, repair x1, citations")
    s8b = Dynamodb("8b Human review\nqueue + audit log")
    events = Dynamodb("Run events\n(masked)")
    s6 = XRay("6 Observability\nOTel, X-Ray")
    s7 = GithubActions("7 Evaluation\npromptfoo, Ragas")

    user >> Edge(label="POST /runs") >> s0a >> s0b >> s1 >> s2
    s2 >> Edge(label="miss") >> s3 >> s4 >> s5 >> s8 >> s8b
    s2 >> Edge(label="hit", style="dashed") >> s8
    s8b >> Edge(label="GET /runs/{id} (poll)", style="dashed") >> user
    for stage in (s1, s3, s5, s8):
        stage >> Edge(style="dotted", color="#888888") >> events
    events >> Edge(style="dotted") >> s6
    s7 >> Edge(style="dotted", label="gates prompts") >> s5


def ingestion() -> None:
    src = Users("seed-data.sh /\nupload")
    with Cluster("Persistent stack", graph_attr=PERSISTENT):
        raw = S3("S3 documents\nquarantine/")
        eb = Eventbridge("EventBridge\nObject Created")
        with Cluster("Step Functions: ingest", graph_attr=NEUTRAL):
            v = Lambda("1 validate\ntype + size")
            pii = Lambda("2 scan for\npersonal data")
            reg = Dynamodb("3 register\nversion")
            sync = Bedrock("4 start KB\nsync")
            clear = Lambda("5 clear cache\n(if running)")
        dlq = SQS("Dead-letter\nqueue")
        kb = Bedrock("Knowledge Base\nS3 Vectors\ntitan-embed-v2")
        recon = EventbridgeScheduler("Nightly\nreconcile")
        parse = Textract("Document parsing\n(BDA or Textract)")
    src >> raw >> eb >> v >> pii >> reg >> sync >> clear
    v >> parse
    sync >> kb
    [v, pii, sync] >> Edge(style="dashed", color="firebrick", label="on failure") >> dlq
    recon >> Edge(style="dotted", label="S3 vs registry") >> reg


def lifecycle() -> None:
    dev = Users("You")
    with Cluster("Persistent (kept)", graph_attr=PERSISTENT):
        state = S3("Runtime TF bundle\n+ vars in S3")
        sched = EventbridgeScheduler("Expiry schedule\n+ 23:00 IST nightly")
        cb = Codebuild("Auto-stop job\n(runtime-only IAM)")
        data = Dynamodb("Data, KB, users,\nURL: untouched")
        mail = Cloudwatch("Email on\nsuccess/failure")
    with Cluster("Runtime (created / destroyed)", graph_attr=RUNTIME):
        ecs = Fargate("ECS service")
        cache = ElastiCache("Valkey cache")
        vpce = Endpoint("Endpoints,\nVPC link")
    start = Terraform("start.sh\nplan, confirm, apply")
    stop = Terraform("stop.sh\ndestroy runtime,\nverify via describe")
    dev >> Edge(label="1 approve") >> start
    start >> Edge(label="2 upload bundle +\nset expiry FIRST") >> state
    start >> Edge(label="2") >> sched
    start >> Edge(label="3 apply") >> [ecs, cache, vpce]
    dev >> Edge(label="approve") >> stop >> Edge(color="#D9822B", label="destroy") >> ecs
    sched >> Edge(label="if forgotten") >> cb >> Edge(color="#D9822B", label="destroy") >> cache
    cb >> mail
    data - Edge(style="invis") - state


def cicd() -> None:
    dev = Users("Developer")
    gh = Github("GitHub repo\n(main protected)")
    local_tf = Terraform("Local terraform apply\n(saved plan, after\nAPPLY APPROVED)")
    with Cluster("GitHub Actions (actions pinned by SHA)", graph_attr=NEUTRAL):
        pr = GithubActions("Pull request\nlint, test, scan,\nplan (read-only)")
        evals = GithubActions("Evals\n(prompt/RAG/model\nchanges)")
        deploy = GithubActions("Deploy app\n(env 'dev',\nneeds approval)")
    with Cluster("AWS bootstrap stack", graph_attr=PERSISTENT):
        plan_role = IAMRole("gha-plan role\n(read-only,\nno data reads)")
        deploy_role = IAMRole("gha-deploy role\n(ECR push, web\npublish only)")
        tfstate = S3("Terraform state\n(versioned)")
        kms = KMS("KMS key\n(state)")
    with Cluster("AWS persistent stack (Phase 3)", graph_attr=PERSISTENT):
        ecr = ECR("ECR")
        web = S3("React bucket\n+ CloudFront")
    dev >> Edge(label="push feat/*") >> gh
    gh >> pr
    gh >> evals
    gh >> Edge(label="after merge") >> deploy
    pr >> Edge(label="OIDC, no keys") >> plan_role >> Edge(label="read") >> tfstate
    deploy >> Edge(label="OIDC") >> deploy_role >> [ecr, web]
    dev >> Edge(style="dashed", label="infra changes") >> local_tf >> tfstate
    tfstate - Edge(style="dotted") - kms


DEPLOY_TITLE = (
    "AWS deployment: blue = persistent, orange = runtime;\n"
    "bold orange arrow = auto-stop destroys runtime"
)

DIAGRAMS: list[tuple[str, str, str, Callable[[], None]]] = [
    ("01-aws-deployment", DEPLOY_TITLE, "LR", deployment),
    ("02-request-flow", "Request flow, stages 0a to 8b", "LR", request_flow),
    ("03-document-ingestion", "Document ingestion", "LR", ingestion),
    ("04-start-stop-lifecycle", "Start / stop lifecycle and auto-stop", "LR", lifecycle),
    ("05-cicd", "CI/CD with GitHub OIDC", "LR", cicd),
]

if __name__ == "__main__":
    for name, title, direction, body in DIAGRAMS:
        render(name, title, direction, body)
        print(f"wrote {name}.png / .svg")
