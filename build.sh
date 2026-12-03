#!/usr/bin/env bash
# Script de compilación y migración para despliegue en Render.com
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate --no-input
