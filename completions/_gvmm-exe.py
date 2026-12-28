#compdef gvmm-exe.py

local context state state_descr line
typeset -A opt_args
local -a help cache_commands commands
help=('(-h --help)'{-h,--help}'[show help]')
cache_commands=(
  'cache-prune:remove cached montage images'
  'cache-stats:inspect the montage cache'
)
commands=(
  'gvmm:render mindmaps'
  'create-mm:create a mindmap project'
  'create-mindmap:alias for create-mm'
  'create-montage:create a montage YAML file and justfile'
  'copy-mm:copy a project bundle'
  'move-mm:move a project bundle'
  'target-make:build a project target'
  'montage:assemble images'
  'montage-title:add an image title'
  "${cache_commands[@]}"
)

_arguments -C -S \
  "${help[@]}" \
  '--pyenv-env=[select a pyenv environment]:environment:_directories -W "${PYENV_ROOT:-$HOME/.pyenv}/versions"' \
  '--pyenv-root=[set the pyenv root directory]:directory:_directories' \
  '1:command:->command' '*::argument:->arguments' && return 0

case $state in
  command)
    _describe 'command' commands
    return
    ;;
  arguments) ;;
  *) return 1 ;;
esac

local command=$words[1]
if [[ $command == montage && CURRENT -gt 2 && $words[2] == (cache-prune|cache-stats) ]]; then
  command=$words[2]
  shift words
  (( CURRENT-- ))
fi

case $command in
  gvmm)
    _arguments -S "${help[@]}" \
      '-f+[render outline files]:*:outline file:_files -g "*.otl"' \
      '-r+[set socket arguments]:*:socket argument:_files' \
      '-p[preview the rendered image]' \
      '-s+[scale the image]::percentage:' \
      '(-i)-d+[generate DOT output]::DOT file:_files -g "*.dot"' \
      '(-d)-i+[override the image filename]::image file:_files' \
      '--theme=[select the rendering theme]:theme:(default nord papercolor papercolor-dark monokai gruvbox solarized solarized-light catppuccin-latte rose-pine-dawn github-light one-light gruvbox-light dracula catppuccin-mocha tokyo-night one-dark rose-pine kanagawa everforest-dark everforest-light ayu-dark ayu-light nightfox dayfox)'
    ;;
  create-mm|create-mindmap)
    _arguments -S "${help[@]}" \
      '-s[create a single mindmap]' \
      '-m[create a montage project]' \
      '(-a --auto)'{-a,--auto}'[derive filenames from the final output]' \
      '-p+[set the outline filename]:outline file:_files -g "*.otl"' \
      '-g+[set the montage filename]:montage YAML file:_files -g "*.(yml|yaml)"' \
      '-o+[set the final montage output]:output image:_files' \
      '-w+[create a Vimwiki file]:wiki file:_files -g "*.wiki"' \
      '(-j -f)'{-j,-f}'+[set the justfile filename]:justfile:_files -g "(*.just|justfile|Justfile)"' \
      '-l+[scale the final montage]:percentage:'
    ;;
  create-montage)
    _arguments -S "${help[@]}" \
      '(-a --auto)'{-a,--auto}'[derive filenames from the final output]' \
      '(-o --output)'{-o+,--output=}'[set the final montage JPEG]:output JPEG:_files -g "*.(jpg|jpeg)"'
    ;;
  copy-mm|move-mm)
    _arguments -S "${help[@]}" \
      '(-n --dry-run)'{-n,--dry-run}'[show which files would be transferred]' \
      '1:source project file:_files -g "(*.(otl|yml|yaml|just)|[Jj]ustfile)"' \
      '2:destination directory:_directories'
    ;;
  target-make)
    _arguments \
      '1:build target:_files -g "*.(otl|yml|yaml)"' \
      '2:preview:(p)'
    ;;
  montage)
    _arguments -S "${help[@]}" \
      '-s+[scale the final montage]::percentage:' \
      '-o+[set the output image]:output image:_files' \
      '(-b --background)'{-b+,--background=}'[set the background color]:color:' \
      '(-n --no-clean)'{-n,--no-clean}'[keep temporary files]' \
      '--cache=[enable or disable caching]:cache mode:(on off)' \
      '--cache-dir=[set the cache directory]:directory:_directories' \
      '--cache-max-bytes=[set the cache size limit]:bytes:' \
      '--cache-explain[show cache hits and misses]' \
      '--cache-stats[show render counts and timing]' \
      '1:montage YAML file:{ if (( CURRENT == 2 )); then _describe "cache command" cache_commands; fi; _files -g "*.(yml|yaml)"; }'
    ;;
  montage-title)
    _arguments -S -A '-*' "${help[@]}" \
      '-t+[set the image title]::title:' \
      '-s+[select a title size]:size:(xs s m b)' \
      '-e+[insert an image between montage tiles]::image file:_files' \
      '-m+[set the number of columns]:count:' \
      '(-b --background)'{-b+,--background=}'[set the background color]:color:' \
      '*:image file:_files -g "*.(jpg|jpeg|png)"'
    ;;
  cache-stats)
    _arguments -S "${help[@]}" \
      '--cache-dir=[set the cache directory]:directory:_directories' \
      '--json[print JSON statistics]' \
      '--limit=[limit the objects and builds listed]:count:'
    ;;
  cache-prune)
    _arguments -S "${help[@]}" \
      '--cache-dir=[set the cache directory]:directory:_directories' \
      '--max-bytes=[set the target cache size]:bytes:' \
      '--older-than=[remove images unused for this many days]:days:' \
      '--all[remove all cached images]' \
      '--dry-run[preview removals]' \
      '--json[print JSON results]'
    ;;
esac
