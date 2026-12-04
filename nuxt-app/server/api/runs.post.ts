export default defineEventHandler(async (event) => {
  const b = await readBody<Partial<RunInput>>(event)
  const repo = String(b?.repo ?? '').trim()
  const axes = (Array.isArray(b?.axes) ? b.axes : []).filter(a => AXE_KEYS.includes(a))
  if (!repo || !axes.length) {
    throw createError({ statusCode: 400, statusMessage: 'Indiquez un dépôt et au moins un axe.' })
  }
  const model = /^[a-z][\w.:\/-]{0,79}$/i.test(b?.model ?? '') ? b!.model! : 'ollama/qwen3.5:4b'
  const reviewRounds = Math.min(3, Math.max(0, Math.trunc(Number(b?.reviewRounds ?? 2)) || 0))
  return createRun({ repo, axes, model, noLlm: !!b?.noLlm, maxCalls: Math.max(0, Number(b?.maxCalls) || 0), reviewRounds })
})
