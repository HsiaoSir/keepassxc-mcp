import re

from pykeepass.entry import Entry

KEEAGENT = "KeeAgent.settings"


def keeagent_settings(attachment: str, lifetime: int = 3600, add_at_open: bool = False,
                      confirm: bool = False) -> bytes:
    def b(x: object) -> str:
        return "true" if x else "false"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<EntrySettings xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <AllowUseOfSshKey>true</AllowUseOfSshKey>
  <AddAtDatabaseOpen>{b(add_at_open)}</AddAtDatabaseOpen>
  <RemoveAtDatabaseClose>true</RemoveAtDatabaseClose>
  <UseConfirmConstraintWhenAdding>{b(confirm)}</UseConfirmConstraintWhenAdding>
  <UseLifetimeConstraintWhenAdding>{b(lifetime)}</UseLifetimeConstraintWhenAdding>
  <LifetimeConstraintDuration>{int(lifetime)}</LifetimeConstraintDuration>
  <Location>
    <SelectedType>attachment</SelectedType>
    <AttachmentName>{attachment}</AttachmentName>
    <SaveAttachmentToTempFile>false</SaveAttachmentToTempFile>
    <FileName />
  </Location>
</EntrySettings>
""".encode()


def keeagent_attachment(e: Entry) -> str | None:
    for a in e.attachments:
        if a.filename == KEEAGENT:
            m = re.search(rb"<AttachmentName>([^<]+)</AttachmentName>", a.data or b"")
            if m:
                return m.group(1).decode()
    return None
