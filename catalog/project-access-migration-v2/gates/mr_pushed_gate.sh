fail=0
tab="$(printf '\t')"
while IFS="$tab" read -r d work base; do
  [ -n "$d" ] || continue
  dirty="$(git -C "$d" status --porcelain --untracked-files=all -- . ":(exclude).agentflow" ":(exclude,glob)**/node_modules/**")" || { printf "%s 不是可用的 Git 检出目录\n" "$d"; fail=1; continue; }
  if [ -n "$dirty" ]; then printf "%s 有未提交的改动：\n%s\n" "$d" "$dirty"; fail=1; continue; fi
  refs=HEAD
  if git -C "$d" rev-parse -q --verify "refs/heads/$work" >/dev/null; then refs="HEAD refs/heads/$work"; fi
  ahead="$(git -C "$d" rev-list --count $refs --not "refs/remotes/origin/$base")" || { printf "%s 找不到目标分支 origin/%s\n" "$d" "$base"; fail=1; continue; }
  [ "$ahead" != 0 ] || continue
  branch="$(git -C "$d" branch --show-current)"
  if [ "$branch" != "$work" ]; then printf "%s 当前在 %s，不在本轮工作分支 %s\n" "$d" "${branch:-分离的 HEAD}" "$work"; fail=1; continue; fi
  head="$(git -C "$d" rev-parse HEAD)"
  pushed="$(git -C "$d" ls-remote origin "refs/heads/$work")" || { printf "%s 无法读取远端 origin\n" "$d"; fail=1; continue; }
  if [ "${pushed%%"$tab"*}" != "$head" ]; then printf "%s 的工作分支 %s 在 origin 上不是 %s，本轮提交还没推送\n" "$d" "$work" "$head"; fail=1; fi
done <<EOF
$AGENTFLOW_WORK_BRANCHES
EOF
exit "$fail"