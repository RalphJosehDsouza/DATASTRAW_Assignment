import os
import sys

from django.core.management import execute_from_command_line

if __name__ == "__main__":
    is_test = sys.argv[1:2] == ["test"]
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "roster.test_settings" if is_test else "roster.settings")
    execute_from_command_line(sys.argv)
