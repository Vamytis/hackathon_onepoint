export default defineEventHandler(async (event) => {
  const id = getRouterParam(event, 'id') ?? ''
  const md = isRunId(id) ? await readMarkdown(id) : null
  if (!md) throw createError({ statusCode: 404, statusMessage: 'Rapport introuvable' })
  setHeader(event, 'Content-Type', 'text/markdown; charset=utf-8')
  setHeader(event, 'Content-Disposition', `attachment; filename="rapport-${md.name}.md"`)
  return md.text
})
