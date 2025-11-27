#!/bin/bash
set -e

/usr/local/bin/update_env.sh

cd /home/user1/app

source /home/user1/app/venv/bin/activate
python /home/user1/app/bot.py

rm -f /home/user1/app/.env
