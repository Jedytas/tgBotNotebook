#!/bin/bash
set -e

ENV_PATH="/home/user1/app/.env"

BOT_TOKEN=$(yc lockbox payload get --id e6qjvt0h31kblbgcjb17 \
  --format json | jq -r '.entries[] | select(.key=="BOT_TOKEN") | .text_value')

DATABASE_URL=$(yc lockbox payload get --id e6qkiag9vhplpgn6usgf \
  --format json | jq -r '.entries[] | select(.key=="DATABASE_URL") | .text_value')

cat > "$ENV_PATH" <<EOF
BOT_TOKEN=${BOT_TOKEN}
DATABASE_URL=${DATABASE_URL}
YANDEX_FOLDER_ID=b1gu1t893nhogu0np5cl
EOF
