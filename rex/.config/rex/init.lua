-- Migrated from ~/.tmux.conf (prefix ctrl+a) and ~/.config/ghostty/config.

-- Prefix pass-through (~/.tmux.conf:19)
rex.bind("ctrl+a>ctrl+a", "pane.send_key", { key = "ctrl+a" })

-- Pane focus, vim keys (~/.tmux.conf:57-60)
rex.bind("ctrl+a>h", "pane.focus", { direction = "left" })
rex.bind("ctrl+a>j", "pane.focus", { direction = "down" })
rex.bind("ctrl+a>k", "pane.focus", { direction = "up" })
rex.bind("ctrl+a>l", "pane.focus", { direction = "right" })

-- Pane resize (~/.tmux.conf:63-66, bind -r)
rex.bind("ctrl+a>shift+h", "pane.resize", { amount = 5, direction = "left" })
rex.bind("ctrl+a>shift+j", "pane.resize", { amount = 5, direction = "down" })
rex.bind("ctrl+a>shift+k", "pane.resize", { amount = 5, direction = "up" })
rex.bind("ctrl+a>shift+l", "pane.resize", { amount = 5, direction = "right" })

-- Repeat mode: ctrl+a then ctrl+r enters, enter or escape leaves
rex.mode("repeat", { exclusive = true })
rex.bind("ctrl+a>ctrl+r", "client.mode.enter", { name = "repeat" })
rex.bind("repeat/enter", "client.mode.exit")
rex.bind("repeat/escape", "client.mode.exit")
rex.bind("repeat/shift+h", "pane.resize", { amount = 5, direction = "left" })
rex.bind("repeat/shift+j", "pane.resize", { amount = 5, direction = "down" })
rex.bind("repeat/shift+k", "pane.resize", { amount = 5, direction = "up" })
rex.bind("repeat/shift+l", "pane.resize", { amount = 5, direction = "right" })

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
