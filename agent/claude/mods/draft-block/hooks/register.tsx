import type { Register } from 'claude-code'

// A ```draft fence is text the person will paste elsewhere: coloured, no gutter.
export const register: Register = on => {
  on('ui.render', { component: 'CodeBlock', props: { language: 'draft' } }, ($, e, next) => {
    if (!e.props.isClosed) return next(e)
    const { Box, Text, Button } = $.ui.resolve(e)
    const { source } = e.props

    return (
      <Box flexDirection="column">
        <Text color="suggestion">{source}</Text>
        <Button
          key="copy"
          dimColor
          onPress={async press => {
            const done = await $.ui.copy({ text: source, surface: press.surface })
            $.ui.toast(done.isCopied ? 'Draft copied' : 'Could not copy the draft')
          }}
        >
          copy draft
        </Button>
      </Box>
    )
  })
}
