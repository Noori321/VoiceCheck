import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'local-research-development-key-only')
DEBUG = os.environ.get('DJANGO_DEBUG', '1') == '1'
ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost,testserver').split(',')
ROOT_URLCONF = 'webapp.urls'
INSTALLED_APPS = ['django.contrib.staticfiles', 'detector']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'django.middleware.common.CommonMiddleware',
              'django.middleware.csrf.CsrfViewMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [],
              'APP_DIRS': True, 'OPTIONS': {'context_processors': ['django.template.context_processors.request']}}]
STATIC_URL = 'static/'
WSGI_APPLICATION = 'webapp.wsgi.application'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
ENGLISH_CHECKPOINTS = BASE_DIR / 'artifacts/runs/20261205_101420_772501/checkpoints'
DEFAULT_MODEL_DIR = (ENGLISH_CHECKPOINTS if (ENGLISH_CHECKPOINTS / 'transfer.pt').is_file()
                     else BASE_DIR / 'artifacts/checkpoints')
MODEL_DIR = Path(os.environ.get('VOICE_CHECKPOINT_DIR', str(DEFAULT_MODEL_DIR)))
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 11 * 1024 * 1024
SECURE_CONTENT_TYPE_NOSNIFF = True
