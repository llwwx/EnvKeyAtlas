"""Example source for static inspection."""

import os as runtime
from os import environ as env
from os import getenv as read

region = runtime.getenv("REGION")
mode = read("MODE", "dev")
endpoint = env["ENDPOINT"]
