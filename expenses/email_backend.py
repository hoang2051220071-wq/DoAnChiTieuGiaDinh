"""Email HTTP API over HTTPS, useful when Render free blocks SMTP."""
import json, os, urllib.request
from django.core.mail.backends.base import BaseEmailBackend

class ResendBackend(BaseEmailBackend):
    def send_messages(self,email_messages):
        sent=0
        for message in email_messages or []:
            if not message.recipients():
                continue
            req=urllib.request.Request("https://api.resend.com/emails",
                data=json.dumps({"from":message.from_email,"to":message.recipients(),"subject":message.subject,"text":message.body}).encode(),
                headers={"Authorization":"Bearer "+os.environ["RESEND_API_KEY"],"Content-Type":"application/json","User-Agent":"SoNha/5"},method="POST")
            try:
                with urllib.request.urlopen(req,timeout=10) as r:
                    json.loads(r.read(65536))["id"]
                sent+=1
            except Exception:
                if not self.fail_silently: raise
        return sent
