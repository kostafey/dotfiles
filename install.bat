rem -------------------------------------------------------------------
rem  Claude
rem
if not exist "%USERPROFILE%\.claude\skills" mkdir "%USERPROFILE%\.claude\skills"
if not exist "%USERPROFILE%\.claude\hooks" (
   mklink /J "%USERPROFILE%\.claude\hooks" c:\dotfiles\.claude\hooks)
rem  without zig the hook runs as pi-news.py, slower
where /q zig && zig build-exe -lc -O ReleaseSafe -fstrip -femit-bin=c:\dotfiles\.claude\hooks\pi-news.exe c:\dotfiles\.claude\hooks\pi-news.zig
if not exist "%USERPROFILE%\.claude\skills\mermaid-ascii" (
   mklink /J "%USERPROFILE%\.claude\skills\mermaid-ascii" c:\dotfiles\.claude\skills\mermaid-ascii)
if not exist "%USERPROFILE%\.claude\skills\hand-drawn" (
   mklink /J "%USERPROFILE%\.claude\skills\hand-drawn" c:\dotfiles\.claude\skills\hand-drawn)
if not exist "%USERPROFILE%\.claude\skills\local-delegate" (
   mklink /J "%USERPROFILE%\.claude\skills\local-delegate" c:\dotfiles\.claude\skills\local-delegate)

rem -------------------------------------------------------------------
rem  Pi
rem
if not exist "%USERPROFILE%\.pi\agent\themes" (
   mklink /J "%USERPROFILE%\.pi\agent\themes" c:\dotfiles\.pi\agent\themes)
if not exist "%USERPROFILE%\.pi\agent\extensions" (
   mklink /J "%USERPROFILE%\.pi\agent\extensions" c:\dotfiles\.pi\agent\extensions)
if exist "%USERPROFILE%\.pi\agent\models.json" del "%USERPROFILE%\.pi\agent\models.json"
mklink /H "%USERPROFILE%\.pi\agent\models.json" c:\dotfiles\.pi\agent\models_Vulkan.json
if exist "%USERPROFILE%\.pi\agent\mcp.json" del "%USERPROFILE%\.pi\agent\mcp.json"
mklink /H "%USERPROFILE%\.pi\agent\mcp.json" c:\dotfiles\.pi\agent\mcp.json
if exist "%USERPROFILE%\.pi\agent\settings.json" del "%USERPROFILE%\.pi\agent\settings.json"
mklink /H "%USERPROFILE%\.pi\agent\settings.json" c:\dotfiles\.pi\agent\settings_Vulkan.json
if exist "%USERPROFILE%\.pi\agent\AGENTS.md" del "%USERPROFILE%\.pi\agent\AGENTS.md"
mklink /H "%USERPROFILE%\.pi\agent\AGENTS.md" c:\dotfiles\.pi\agent\AGENTS.md
if exist "%USERPROFILE%\.pi\agent\APPEND_SYSTEM.md" del "%USERPROFILE%\.pi\agent\APPEND_SYSTEM.md"
mklink /H "%USERPROFILE%\.pi\agent\APPEND_SYSTEM.md" c:\dotfiles\.pi\agent\APPEND_SYSTEM_Windows.md

