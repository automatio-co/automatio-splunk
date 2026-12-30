"""ucc-gen calls this after it has written the add-on."""
from pathlib import Path


def cleanup_output_files(output_path, ta_name):
    # The action waits for the answer, 55 minutes at most. Splunk stops an alert action after 5 minutes otherwise.
    conf = Path(output_path, ta_name, "default", "alert_actions.conf")
    conf.write_text(conf.read_text().rstrip() + "\nmaxtime = 60m\n")
