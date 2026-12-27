#!/bin/sh
set -eu
users=/data/users.acl
password=$(cat /secrets/admin-password)
touch "$users"
{
  printf 'user default on #%s ~* &* +@all\n' "$(printf %s "$password" | sha256sum | cut -d' ' -f1)"
  sed '/^user default /d' "$users"
} > "$users.new"
sync
mv "$users.new" "$users"

export REDISCLI_AUTH="$password"
save_users() {
  saved=
  while sleep 5; do
    now=$(redis-cli ACL LIST | sort) || continue
    [ "$now" = "$saved" ] && continue
    [ "$(redis-cli ACL SAVE)" = OK ] && saved=$now || echo "cannot save the users" >&2
  done
}
save_users &
unset REDISCLI_AUTH
exec docker-entrypoint.sh redis-server /secrets/redis.conf
