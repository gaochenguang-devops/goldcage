# Release notes

## v2.22.0 · 2026-12-22

- Use Ctrl + Tab and Ctrl + Shift + Tab to cycle windows alongside Alt + Tab. Default to Google Chrome for web links and HTML files, falling back to Chromium when needed.

## v2.21.0 · 2026-12-20

- Split an SSH tab horizontally or vertically across two sessions. Save favorite commands, revisit pane history and export scrollback on demand. Inserted commands require Enter.

## v2.20.2 · 2026-12-20

- Removed the Monitor page, process rankings and Ctrl + 9. Dashboard resource cards remain available. Ctrl + 0 still opens SSH.

## v2.20.1 · 2026-12-20

- Restore the dawn illustration on the welcome card and keep the dashboard aligned when switching themes.

## v2.20.0 · 2026-12-20

- SSH windows now follow Studio transparency and light or dark mode. Adjust glass from the server list, see the matching count and edit connections in a grouped form.

## v2.19.1 · 2026-12-20

- SSH cards keep host details on the left and seven compact actions in a single row on the right, starting with SSH, SFTP and SFTP terminal.

## v2.19.0 · 2026-12-20

- SSH, command-line SFTP and tunnels now use a dedicated GoldCage SSH window with tabs, clipboard actions, disconnect confirmation and reconnect.

## v2.18.0 · 2026-12-20

- Search saved SSH connections, add or edit them in a dialog and confirm deletions. The list refreshes automatically. Open SSH or the SFTP browser directly from each row.

## v2.17.0 · 2026-12-20

- Group servers, check SSH reachability, open terminal tabs, browse and transfer files over SFTP, and start local, remote or dynamic forwarding.

## v2.16.0 · 2026-12-20

- Press Ctrl + 0 for SSH connections. Use saved hosts, SSH aliases, password, private key, agent, jump host and SFTP terminals.

## v2.15.0 · 2026-12-20

- Preload themes, fade between modes and sync XFCE in the background. Rapid clicks keep the final choice. Eco mode, high scaling and oversized windows skip the fade.

## v2.14.0 · 2026-12-20

- Open Git Center with Ctrl + G. Clone, inspect diffs, stage files, commit, view 50 recent commits, stash and apply changes, fetch, fast-forward pull and push to origin.

## v2.13.1 · 2026-12-20

- Restore theme switching for legacy moonlit wallpaper copies in /config/Pictures when they match the bundled image exactly.

## v2.13.0 · 2026-12-19

- Light mode uses sunrise, while Dark and Compact use the moonlit wallpaper. Login restores the selected mode and preserves custom workspace images.
- Lighter overlays on the Studio window, sidebar and cards reveal more of the desktop in Light mode without changing your slider setting.

## v2.12.0 · 2026-12-19

- Choose local branches and tags in Projects. Switching checks for pending changes and untracked files. Tags open in detached HEAD mode.
- Create a separate worktree from the selected branch or tag while keeping local edits in the original folder.

## v2.11.1 · 2026-12-19

- Node.js now uses sdk/architecture/Node.js/version. Startup migrates existing versions offline, retaining the selection, rollback history and a compatibility link.

## v2.11.0 · 2026-12-19

- Manage Node.js, Go, Python, Java and Maven in one list. The duplicate system installer is gone. Existing Node.js versions remain available with rollback in the version menu.
- Install verified Maven 3.9.16 and 3.9.15 binaries, switch offline and reuse MAVEN_HOME after rebuilding.

## v2.10.0 · 2026-12-19

- Select verified Go, Python and Java JDK binaries. Reuse /config after rebuilding and switch installed versions offline.
- New Bash terminals load PATH, GOROOT and JAVA_HOME automatically. Configure GOPATH, GOPROXY, PIP_INDEX_URL and JAVA_TOOL_OPTIONS in Environment.

## v2.9.0 · 2026-12-19

- Check Go, Python 3, Java JDK and Maven versions and missing components in Toolchains. Confirm installation in a terminal and refresh. Reinstall after rebuilding the container.

## v2.8.0 · 2026-12-19

### System monitor

- Press Ctrl + 9 for CPU, memory and home filesystem trends with peaks over the last 60 samples.
- Sort the top eight processes by CPU or resident memory. Command-line arguments are not collected.
- Pause and resume sampling. Process scans stop when you leave the monitor or minimize Studio. Unlimited memory shows usage without a percentage.

## v2.7.0 · 2026-12-19

### Node.js toolchains

- Press Ctrl + 8 to install Node.js 24.24.0 or 22.24.0 with npm and npx in your home directory.
- Studio checks the pinned SHA-256 and validates Node before switching. Low space, a checksum mismatch or conflicting commands leave the active version unchanged.
- Switch installed versions offline, roll back or open a terminal in the selected project. Keep the home volume when rebuilding.

## v2.6.1 · 2026-12-19

### Claude Desktop and Claude Code

- View and open the desktop app separately from the Claude Code CLI.
- Startup repairs root ownership of the user cache directory without changing its contents. The installer checks target directories before downloading.

## v2.6.0 · 2026-12-19

### AI tools

- Press Ctrl + 7 to check local Codex and Claude Code versions, executable paths and status. Checks use a temporary home and do not inspect sign-in state.
- Launch either CLI in your selected project or worktree. The terminal stays open after exit so you can read errors.
- Missing Claude Code? Select Set up and confirm in the terminal before downloading.

## v2.5.1 · 2026-12-19

### Desktop transparency and language
- See the desktop and windows behind Studio with XFWM compositing. The maximum setting keeps a small contrast tint. Without compositing, Studio uses an opaque background.
- Switch between English and Chinese on the toolbar. Studio remembers the language and preserves your page and project.
- Scrolling on the desktop no longer changes workspaces. Normal icon captions stay distinct from selected icons in both themes.

## v2.5.0 · 2026-12-19

### Glass transparency and dashboard layout

- In Settings, adjust surface transparency from solid to clear. Text and icons stay opaque. Reset glass restores the original 50% setting.
- Expand Dashboard layout to show, hide or reorder five sections. Keep at least one visible. Hidden resource trends stop sampling.
- Changes save automatically. Reset layout restores the original sections without changing glass or app order.

## v2.4.2 · 2026-12-19

### English interface and refreshed icons
- Studio now uses English throughout the dashboard, settings, projects, services, updates and release notes.
- Navigation and folder shortcuts use distinct symbolic icons. App icons are larger and easier to spot.
- Removed the bandwidth display and its network sampling. CPU, memory and storage trends remain available.

## v2.4.1 · 2026-12-19

### Frosted glass
- Both themes use translucent surfaces and soft lighting without capturing other windows. Press Ctrl + D to switch themes.

## v2.4.0 · 2026-12-19

### Projects and Git status
- Switch between the current project and two favorites or recent folders. Hover for full paths.
- View local upstream differences without fetching. Remove stale favorites and switch between worktrees.
- Fixed incorrect status counts for renamed files.

## v2.3.0 · 2026-12-18

### Studio 3.5
- Open search, theme controls and release notes from the toolbar.
- View up to 48 resource samples, launch tools in recent projects and preview up to three local ports.

## v2.2.0 · 2026-12-18

### Light and dark themes
- Switch themes with Ctrl + D. Studio remembers your choice and preserves custom terminal colors.

## v2.1.1 · 2026-12-18

### Dropdown fix
- Project, worktree and protocol menus stay open after a click. Press Escape to cancel.

## v2.1.0 · 2026-12-18

### Release notes and worktrees
- Read release notes offline with Ctrl + 6.
- Create and switch Git worktrees while keeping local changes in the original folder.

## v2.0.0 · 2026-12-18

### Studio 3.0
- Added sidebar navigation, project and service summaries, and command search with Ctrl + K.

## v1.1.0 · 2026-12-18

### Desktop and developer tools
- Added desktop connectivity checks, a native launcher and isolated development previews.
