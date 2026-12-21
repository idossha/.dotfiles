import { expect, test } from 'claude-code/testing'

const SOURCE = 'Hi Dana,\n\nThe figures are ready.\n\nBest,\nIdo'

test('a draft is drawn whole and copies its exact source', async ($, on) => {
  let copied = ''
  on('ui.copy', (_, e) => { copied = e.text; return { value: { isCopied: true } } })
  on('ui.toast', () => ({ value: undefined }))
  const ui = await $.ui.mount({
    plugin: 'draft-block', component: 'CodeBlock', requestId: 'c1', surface: 'terminal',
    props: { language: 'draft', source: SOURCE, isClosed: true },
  })
  expect((await ui.find({ type: 'Text' }))?.text).toBe(SOURCE)
  await ui.press({ key: 'copy' })
  expect(copied).toBe(SOURCE)
  await ui.unmount()
})
