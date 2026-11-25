'use client'

import { RefreshCw, Server } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useApiStatus, useModelMetadata } from '@/hooks/use-api-status'
import { getApiBaseUrl } from '@/lib/api/client'

const STATE_LABEL = {
  not_configured: 'Not configured',
  checking: 'Checking…',
  online: 'Online · model loaded',
  degraded: 'Online · model NOT loaded',
  offline: 'Unreachable',
} as const

/** Live state of the FastAPI backend (/health and /model/metadata). */
export function ApiConnectionCard() {
  const { state, health, error, refresh } = useApiStatus()
  const { data: model, mutate } = useModelMetadata()
  const base = getApiBaseUrl()

  const rows: [string, string][] = [
    ['API URL', base || 'NEXT_PUBLIC_API_BASE_URL is not set'],
    ['API version', health?.version ?? '–'],
    ['Execution provider', health?.execution_provider ?? '–'],
    ['Served model', model ? `${model.name} · ${model.version}` : '–'],
    ['Architecture', model ? `${model.architecture ?? '–'} · ${model.variant} · opset ${model.opset ?? '–'}` : '–'],
    ['Classes', model ? model.classes.join(', ') : '–'],
    ['Input size', model ? `${model.input_size}×${model.input_size}` : '–'],
    [
      'Validation mIoU (fg)',
      model?.metrics?.val_miou_fg !== undefined ? model.metrics.val_miou_fg.toFixed(4) : '–',
    ],
    ['ONNX SHA256', model ? `${model.onnx_sha256.slice(0, 16)}…` : '–'],
  ]

  return (
    <Card data-testid="api-connection-card">
      <CardHeader className="flex-row items-start gap-4">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-secondary text-brand-dark">
          <Server aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <CardTitle>Inference API</CardTitle>
          <CardDescription>
            FastAPI service running the ONNX segmentation model. Every analysis in this app is a real call to it.
          </CardDescription>
          <div className="flex items-center gap-2 pt-2">
            <Badge variant={state === 'online' ? 'secondary' : 'outline'}>{STATE_LABEL[state]}</Badge>
            {base && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  void refresh()
                  void mutate()
                }}
              >
                <RefreshCw data-icon="inline-start" aria-hidden />
                Refresh
              </Button>
            )}
          </div>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {state === 'offline' && error && <p className="text-sm text-destructive">{error.message}</p>}
        {state === 'degraded' && health?.load_error && (
          <p className="text-sm text-destructive">Load error: {health.load_error}</p>
        )}
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-sm">
          {rows.map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="text-muted-foreground">{k}</dt>
              <dd className="min-w-0 truncate font-mono text-xs leading-5" title={v}>
                {v}
              </dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  )
}
