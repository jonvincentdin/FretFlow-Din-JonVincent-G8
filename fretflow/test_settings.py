"""Use isolated settings for the in-memory test database."""

import os

os.environ['DJANGO_TESTING'] = '1'
from .settings import *  # noqa: F403
