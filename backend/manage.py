import os
import sys

from django.core.management import execute_from_command_line


if __name__ == "__main__":
    default_settings = (
        "config.settings.test" if sys.argv[1:2] == ["test"] else "config.settings.development"
    )
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", default_settings)
    execute_from_command_line(sys.argv)
