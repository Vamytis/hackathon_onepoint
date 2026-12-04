export default defineEventHandler(async (event) => {
  const id = getRouterParam(event, 'id') ?? ''
  const run = isRunId(id) ? await getRun(id) : null
  if (!run) throw createError({ statusCode: 404, statusMessage: 'Audit introuvable' })
  return run
})
