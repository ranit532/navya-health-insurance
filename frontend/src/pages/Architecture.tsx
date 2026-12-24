import { useState } from 'react'
import { Card, CardHeader, PageHeader } from '../components/ui'

const DIAGRAMS = [
  { file: '00-architecture', title: 'Reference architecture', text: 'Every AWS service in one view: security and operations on top, the request path from the edge through AI safety, cache and retrieval, the Bedrock models, review records and observability, plus the ingestion and auto-stop lanes and the stage order.' },
  { file: '01-aws-deployment', title: 'AWS deployment', text: 'Region, VPC, subnets and every service. Persistent resources (kept when stopped) and runtime resources (created by start.sh, destroyed by stop.sh) use different colours.' },
  { file: '02-request-flow', title: 'Request flow (stages 0a to 8b)', text: 'A request starts a run and returns a run_id. Each numbered stage writes an event the UI polls. The model only drafts; a human adjuster decides.' },
  { file: '03-document-ingestion', title: 'Document ingestion', text: 'S3 upload, EventBridge, Step Functions: validate, scan for personal data, register the version, sync the knowledge base, clear affected cache entries. Failures go to a dead-letter queue.' },
  { file: '04-start-stop-lifecycle', title: 'Start and stop lifecycle', text: 'What is created, destroyed and kept, and the auto-stop path: an EventBridge schedule triggers a CodeBuild job that destroys only the runtime stack.' },
  { file: '05-cicd', title: 'CI/CD', text: 'GitHub Actions with OIDC (no stored keys), tests, scanners and evals on every pull request. CI never applies infrastructure.' },
]

export default function Architecture() {
  const [zoom, setZoom] = useState<string | null>(null)
  return (
    <div>
      <PageHeader title="Architecture" subtitle="Generated from code (docs/diagrams/build.py, make diagrams) with AWS icons. Planned AWS design: Phases 3 and 4 deploy it." />
      <div className="grid gap-5 xl:grid-cols-2">
        {DIAGRAMS.map((d) => (
          <Card key={d.file} className="overflow-hidden">
            <CardHeader title={d.title} subtitle={d.text} />
            <button className="block w-full bg-white p-4" onClick={() => setZoom(d.file)} aria-label={`Enlarge ${d.title}`}>
              <img src={`/diagrams/${d.file}.svg`} alt={d.title} className="mx-auto max-h-96 w-full object-contain" loading="lazy" />
            </button>
          </Card>
        ))}
      </div>
      {zoom && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/70 p-4" onClick={() => setZoom(null)} role="dialog" aria-modal="true">
          <img src={`/diagrams/${zoom}.svg`} alt="" className="max-h-[92vh] max-w-full rounded-2xl bg-white p-4" />
        </div>
      )}
    </div>
  )
}
