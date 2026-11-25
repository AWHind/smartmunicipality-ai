export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string
  title: string
  description?: string
  actions?: React.ReactNode
}) {
  return (
    <div className="mb-2 flex flex-col gap-5 border-b border-border/75 pb-7 md:flex-row md:items-end md:justify-between">
      <div className="flex min-w-0 flex-col gap-2.5">
        {eyebrow && (
          <p className="inline-flex items-center gap-2 font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-primary">
            <span className="size-1.5 rounded-full bg-warning" aria-hidden="true" />
            {eyebrow}
          </p>
        )}
        <h1 className="text-balance text-[1.75rem] font-semibold tracking-[-0.04em] text-foreground sm:text-3xl md:text-[2.1rem]">{title}</h1>
        {description && <p className="max-w-2xl text-pretty text-sm leading-6 text-muted-foreground sm:text-base">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}
