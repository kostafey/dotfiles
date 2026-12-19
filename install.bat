rem -------------------------------------------------------------------
rem  Claude
rem
if not exist c:\dotfiles\.claude\skills\mermaid-ascii (
   mklink /J C:\Users\konstantin.sedykh\.claude\skills\mermaid-ascii c:\dotfiles\.claude\skills\mermaid-ascii)
if not exist c:\dotfiles\.claude\skills\hand-drawn (
   mklink /J C:\Users\konstantin.sedykh\.claude\skills\hand-drawn c:\dotfiles\.claude\skills\hand-drawn)
if not exist c:\dotfiles\.claude\skills\local-delegate (
   mklink /J C:\Users\konstantin.sedykh\.claude\skills\local-delegate c:\dotfiles\.claude\skills\local-delegate)

rem -------------------------------------------------------------------
rem  Pi
rem
if not exist C:\Users\konstantin.sedykh\.pi\agent\themes (
   mklink /J C:\Users\konstantin.sedykh\.pi\agent\themes c:\dotfiles\.pi\agent\themes)
if not exist C:\Users\konstantin.sedykh\.pi\agent\extensions (
   mklink /J C:\Users\konstantin.sedykh\.pi\agent\extensions c:\dotfiles\.pi\agent\extensions)
if exist C:\Users\konstantin.sedykh\.pi\agent\models.json del C:\Users\konstantin.sedykh\.pi\agent\models.json
mklink /H C:\Users\konstantin.sedykh\.pi\agent\models.json c:\dotfiles\.pi\agent\models_Vulkan.json
if exist C:\Users\konstantin.sedykh\.pi\agent\mcp.json del C:\Users\konstantin.sedykh\.pi\agent\mcp.json
mklink /H C:\Users\konstantin.sedykh\.pi\agent\mcp.json c:\dotfiles\.pi\agent\mcp.json
if exist C:\Users\konstantin.sedykh\.pi\agent\settings.json del C:\Users\konstantin.sedykh\.pi\agent\settings.json
mklink /H C:\Users\konstantin.sedykh\.pi\agent\settings.json c:\dotfiles\.pi\agent\settings_Vulkan.json
if exist C:\Users\konstantin.sedykh\.pi\agent\AGENTS.md del C:\Users\konstantin.sedykh\.pi\agent\AGENTS.md
mklink /H C:\Users\konstantin.sedykh\.pi\agent\AGENTS.md c:\dotfiles\.pi\agent\AGENTS.md
if exist C:\Users\konstantin.sedykh\.pi\agent\APPEND_SYSTEM.md del C:\Users\konstantin.sedykh\.pi\agent\APPEND_SYSTEM.md
mklink /H C:\Users\konstantin.sedykh\.pi\agent\APPEND_SYSTEM.md c:\dotfiles\.pi\agent\APPEND_SYSTEM_Windows.md

