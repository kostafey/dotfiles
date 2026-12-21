# Prerequisites:
# * git
# * feh

# Optional:
# * gnome-nettool
# * miredo
# * goldendict
# * udiskie
# * glances [gl] - system monitoring tool written in Python

# ------------------------------------------------------------
# claudecode
mkdir -p ~/.claude/themes ~/.claude/skills
ln -sf /data/dotfiles/.claude/themes/organic-green.json ~/.claude/themes/organic-green.json
ln -sfn /data/dotfiles/.claude/hooks ~/.claude/hooks
# without zig the hook runs as pi-news.py, slower
! command -v zig >/dev/null || zig build-exe -lc -O ReleaseSafe -fstrip \
    -femit-bin=/data/dotfiles/.claude/hooks/pi-news /data/dotfiles/.claude/hooks/pi-news.zig
ln -sfn /data/dotfiles/.claude/skills/local-delegate ~/.claude/skills/local-delegate
ln -sfn /data/dotfiles/.claude/skills/mermaid-ascii ~/.claude/skills/mermaid-ascii
ln -sfn /data/dotfiles/.claude/skills/hand-drawn ~/.claude/skills/hand-drawn
for f in CLAUDE.md settings.json statusline.js; do
    ln -sf /data/dotfiles/.claude/$f ~/.claude/$f
done

#opencode
mkdir -p ~/.config/opencode/themes
ln -sf /data/dotfiles/.config/opencode/themes/organic-green.json ~/.config/opencode/themes/organic-green.json
ln -sf /data/dotfiles/.config/opencode/opencode.jsonc ~/.config/opencode/opencode.jsonc

# pi: links to whole directories, since Pi watches themes to hot-reload them
# and loads every extension it finds
mkdir -p ~/.pi/agent
ln -sfn /data/dotfiles/.pi/agent/themes ~/.pi/agent/themes
ln -sfn /data/dotfiles/.pi/agent/extensions ~/.pi/agent/extensions
for f in settings.json models.json mcp.json AGENTS.md; do
    ln -sf /data/dotfiles/.pi/agent/$f ~/.pi/agent/$f
done

# mucommander
# sudo apt-get install wmctrl
ln -sf /data/dotfiles/.config/mucommander/action_keymap.xml ~/.config/mucommander/action_keymap.xml
ln -sf /data/dotfiles/.config/mucommander/commands.xml ~/.config/mucommander/commands.xml

# emacs
sudo ln -sf /data/dotfiles/xorg/switch-to-emacsclient /bin/switch-to-emacsclient
sudo chmod +x /bin/switch-to-emacsclient

# vscode
ln -sf ~/dotfiles/.config/Code/User/keybindings.json ~/.config/Code/User/keybindings.json
ln -sf ~/dotfiles/.config/Code/User/settings.json ~/.config/Code/User/settings.json
ln -sf /data/dotfiles/.config/joyride/scripts ~/.config/joyride/scripts
ln -sf /data/dotfiles/.config/clj-kondo/config.edn ~/.config/clj-kondo/config.edn

# nvim
ln -sf /data/dotfiles/.config/nvim ~/.config/nvim

ln -sf ~/dotfiles/.vscode/extensions/organic-green ~/.vscode/extensions/organic-green

# intellij idea
ln -sf ~/dotfiles/.IdeaIC2017.2/config/keymaps/"Default for XWin copy.xml" \
   ~/.IdeaIC2017.2/config/keymaps/"Default for XWin copy.xml"

# alacritty
mkdir ~/.config/alacritty
ln -sf /data/dotfiles/.config/alacritty/alacritty.toml ~/.config/alacritty/alacritty.toml
ln -sf /data/dotfiles/.tmux.conf ~/.tmux.conf

# ------------------------------------------------------------
# sbcl
# sbcl --eval '(progn (ql:quickload :prove) (quit))'
ln -sf ~/dotfiles/.sbclrc ~/.sbclrc

# ------------------------------------------------------------
# stumpwm
ln -sf ~/dotfiles/.stumpwmrc ~/.stumpwmrc

mkdir -p ~/.stumpwm.d/modules/
cd ~/.stumpwm.d/modules/
git clone https://github.com/stumpwm/stumpwm-contrib.git

# ------------------------------------------------------------
# fonts
# Neither is packaged in Void:
# * JetBrains Mono Medium, the default font of Emacs.
# curl -L -o /tmp/JetBrainsMono.zip https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip
# unzip -j /tmp/JetBrainsMono.zip 'fonts/ttf/JetBrainsMono-*.ttf' -d ~/.fonts
# * JuliaMono Medium, for "⏵", "⏸" and braille, which JetBrains Mono lacks,
#   in Emacs (basic-look-and-feel.el in .emacs.d).  60-juliamono.conf, linked
#   below, offers it for those alone; it takes effect when ~/.fonts is
#   scanned, so run fc-cache -f once both are in place.
# curl -L https://github.com/cormullion/juliamono/releases/latest/download/JuliaMono-ttf.tar.gz | tar -xz -C ~/.fonts JuliaMono-Medium.ttf
# fc-cache -f ~/.fonts
mkdir -p ~/.config/fontconfig/conf.d
ln -sf /data/dotfiles/.config/fontconfig/conf.d/60-juliamono.conf ~/.config/fontconfig/conf.d/60-juliamono.conf
#
# cd ~/.fonts
# sudo mkfontscale
# sudo mkfontdir
# xset +fp ~/.fonts
# xset fp rehash
# fc-cache -fv
ln -sf ~/dotfiles/.fonts.conf ~/.fonts.conf

# ------------------------------------------------------------
# conky
# sudo apt-get install conky
# sudo apt-get install curl lm-sensors hddtemp
ln -sf ~/dotfiles/.conkyrc ~/.conkyrc

# ------------------------------------------------------------
# sbt
ln -sf ~/dotfiles/.sbt/0.13/global.sbt ~/.sbt/0.13/global.sbt
mkdir -p ~/.sbt/0.13/plugins
ln -sf ~/dotfiles/.sbt/0.13/plugins/plugins.sbt ~/.sbt/0.13/plugins/plugins.sbt

ln -sf ~/dotfiles/.sbt/1.0/global.sbt ~/.sbt/1.0/global.sbt
mkdir -p ~/.sbt/1.0/plugins
ln -sf ~/dotfiles/.sbt/1.0/plugins/plugins.sbt ~/.sbt/1.0/plugins/plugins.sbt

# ------------------------------------------------------------
# lein
ln -sf ~/dotfiles/.lein/profiles.clj ~/.lein/profiles.clj

# ------------------------------------------------------------
# maven
ln -sf ~/dotfiles/.m2/settings.xml ~/.m2/settings.xml

# ------------------------------------------------------------
# git
# sudo apt-get install git
# git config --global user.name "kostafey"
# git config --global user.email kostafey@gmail.com
ln -sf ~/dotfiles/.gitconfig ~/.gitconfig

# ------------------------------------------------------------
# urxvt
ln -sf ~/dotfiles/.Xresources ~/.Xresources
xrdb -merge ~/.Xresources
ln -sf ~/dotfiles/.urxvt ~/
ln -sf ~/dotfiles/.bashrc ~/.bashrc

# ------------------------------------------------------------
# java
# jdir=~/data/soft/java/jdk1.8.0_131/
# sudo update-alternatives --install /usr/bin/java java $jdir/bin/java 1
# sudo update-alternatives --install /usr/bin/javac javac $jdir/bin/javac 1
# sudo update-alternatives --install /usr/bin/javaws javaws $jdir/bin/javaws 1
# sudo update-alternatives --config java
# sudo update-alternatives --config javac
# sudo update-alternatives --config javaws

# ------------------------------------------------------------
# xkb

# ln -sf ~/dotfiles/.xkb ~/.xkb
ln -sf ~/dotfiles/.xxkbrc ~/.xxkbrc

function get_distro_name () {
    cat /etc/*-release | grep NAME | sed -n 2p | sed 's/"/\n/g' | sed -n 2p
}

# xsessionrc
if get_distro_name == "Debian GNU/Linux"
then
    ln -sf ~/dotfiles/.xsessionrc ~/.xsessionrc
fi
# ------------------------------------------------------------
# lein
ln -sf ~/dotfiles/.lein/profiles.clj ~/.lein/profiles.clj
