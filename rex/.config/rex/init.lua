-- Migrated from ~/.tmux.conf (prefix ctrl+a) and ~/.config/ghostty/config.

-- Prefix pass-through (~/.tmux.conf:19)
rex.bind("ctrl+a>ctrl+a", "pane.send_key", { key = "ctrl+a" })

-- Pane focus, vim keys (~/.tmux.conf:57-60)
rex.bind("ctrl+a>h", "pane.focus", { direction = "left" })
rex.bind("ctrl+a>j", "pane.focus", { direction = "down" })
rex.bind("ctrl+a>k", "pane.focus", { direction = "up" })
rex.bind("ctrl+a>l", "pane.focus", { direction = "right" })

-- Pane resize (~/.tmux.conf:63-66, bind -r). ctrl+a then shift+h/j/k/l resizes
-- and stays in repeat mode, so more shift+h/j/k/l presses keep resizing without
-- the prefix. Rex modes have no timeout like tmux's: enter or escape leaves.
rex.action{
  name = "resize_repeat",
  title = "Resize Pane and Repeat",
  args = { direction = "string" },
  run = function(ctx, args)
    rex.client.queue("pane.resize", { amount = 5, direction = args.direction })
    rex.client.queue("client.mode.enter", { name = "repeat" })
  end,
}

rex.mode("repeat", { exclusive = true })
for key, direction in pairs({ h = "left", j = "down", k = "up", l = "right" }) do
  rex.bind("ctrl+a>shift+" .. key, "resize_repeat", { direction = direction })
  rex.bind("repeat/shift+" .. key, "pane.resize", { amount = 5, direction = direction })
end
rex.bind("ctrl+a>ctrl+r", "client.mode.enter", { name = "repeat" })
rex.bind("repeat/enter", "client.mode.exit")
rex.bind("repeat/escape", "client.mode.exit")

-- Reload config (~/.tmux.conf:69)
rex.bind("ctrl+a>r", "client.config.reload")

-- Splits (~/.tmux.conf:72-73)
rex.bind("ctrl+a>-", "pane.split", { direction = "down" })
rex.bind("ctrl+a>shift+\\", "pane.split", { direction = "right" })

-- Multi-project workflow: one session per project, tabs for long-running work.
-- Sessions (tmux: prefix s, prefix ( and ) )
rex.bind("ctrl+a>s", "session.switch")
rex.bind("ctrl+a>shift+9", "session.previous")
rex.bind("ctrl+a>shift+0", "session.next")

-- Tabs (tmux windows: prefix c, n, p, 1-9)
rex.bind("ctrl+a>c", "client.tab.new")
rex.bind("ctrl+a>n", "client.tab.next")
rex.bind("ctrl+a>p", "client.tab.previous")
for i = 1, 9 do
  rex.bind("ctrl+a>" .. i, "client.tab.goto", { index = i })
end

-- Zoom (tmux: prefix z)
rex.bind("ctrl+a>z", "pane.zoom")

-- Agent inbox: which agent is blocked or done, across all sessions
rex.bind("ctrl+a>a", "client.sidebar.activity.toggle")
