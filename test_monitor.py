import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from datetime import datetime, timedelta
from io import BytesIO
from openpyxl import load_workbook
from main import KST, run
from scheduler import next_run


class MonitorTest(unittest.TestCase):
    def test_schedule(self):
        morning = datetime(2026, 7, 1, 7, tzinfo=KST)
        self.assertEqual(next_run(morning - timedelta(minutes=1)), morning)
        self.assertEqual(next_run(morning + timedelta(minutes=1)), morning.replace(hour=15))
        self.assertEqual(next_run(morning.replace(hour=16)), morning + timedelta(days=1))

    @patch.dict(os.environ, dict(NAVER_CLIENT_ID="test", NAVER_CLIENT_SECRET="test",
                                 SMTP_HOST="smtp.example.org", MAIL_ADDRESS="demo@example.org",
                                 MAIL_PASSWORD="test"))
    @patch("main.smtplib.SMTP_SSL")
    @patch("main.urlopen")
    def test_delivery(self, http, smtp):
        from email.utils import format_datetime
        article = dict(pubDate=format_datetime(datetime.now(KST)-timedelta(minutes=3)),
                       title="<b>빗물받이</b> 점검", description="하천", link="https://example.org/news")
        http.return_value.__enter__.return_value.read.return_value = json.dumps({"items":[article]})
        server = smtp.return_value.__enter__.return_value
        cwd = Path.cwd()
        with TemporaryDirectory() as folder:
            try:
                os.chdir(folder)
                run()
                http.assert_not_called()
                smtp.assert_not_called()
                self.assertTrue(Path("output/demo.eml").exists())
                server.send_message.side_effect = OSError()
                with self.assertRaises(OSError):
                    run(True, True)
                self.assertFalse(Path("output/last_run.txt").exists())
                server.send_message.side_effect = None
                run(True, True)
                self.assertTrue(Path("output/last_run.txt").exists())
                msg = server.send_message.call_args.args[0]
                attachment = next(msg.iter_attachments())
                ws = load_workbook(BytesIO(attachment.get_payload(decode=True))).active
                self.assertEqual(ws.max_row, 2)
                self.assertEqual(ws["B2"].value, "빗물받이 점검")
                self.assertEqual(ws["E2"].hyperlink.target, article["link"])
            finally:
                os.chdir(cwd)
