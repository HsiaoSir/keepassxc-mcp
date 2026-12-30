from typing import Annotated, Literal

from pydantic import Field

Ref = Annotated[str, Field(description="ref from a result, or Group/Title")]
Refs = Annotated[list[str], Field(description="refs from results, or Group/Title")]
Limit = Annotated[int, Field(description="Most results to return")]

Query = Annotated[str, Field(description="Words or phrase; empty lists everything")]
InGroup = Annotated[str | None, Field(description="Only in this group path and below")]
Tag = Annotated[str | None, Field(description="Only with exactly this tag")]
Regex = Annotated[bool, Field(description="Treat query as a regular expression")]
Reveal = Annotated[bool, Field(description="Show secret values; needs the user's permission")]
SecretField = Annotated[str | None, Field(
    description="password (default), username, url, notes, otp (otpauth URI), totp (current code) or attribute name")]

Host = Annotated[str, Field(description="Host name, IP address, website or ssh alias")]
Site = Annotated[str | None, Field(description="One of the returned sites")]
Days = Annotated[int, Field(description="Report entries expiring within this many days")]
Hygiene = Annotated[bool, Field(description="Also list entries without notes, tags or URL")]

NewPath = Annotated[str, Field(description="Group/Sub/Title; missing groups are created")]
Title = Annotated[str | None, Field(description="New title")]
Username = Annotated[str | None, Field(description="User name")]
Password = Annotated[str | None, Field(description="Password; prefer generate for a new one")]
Generate = Annotated[int | None, Field(description="Set a random password of this length")]
Url = Annotated[str | None, Field(description="Website or address, e.g. ssh://user@host")]
Notes = Annotated[str | None, Field(description="Notes; visible in searches, never for secrets")]
Tags = Annotated[list[str] | str | None, Field(description="All tags of the entry")]
AddTags = Annotated[list[str] | str | None, Field(description="Tags to add")]
RemoveTags = Annotated[list[str] | str | None, Field(description="Tags to remove")]
Attributes = Annotated[dict[str, str] | None, Field(description="Custom fields by name")]
Protected = Annotated[list[str] | None, Field(description="Names of attributes that hold secrets")]
Unprotected = Annotated[list[str] | None, Field(description="Names of attributes to stop hiding")]
DeleteAttributes = Annotated[list[str] | None, Field(description="Names of attributes to delete")]
Otp = Annotated[str | None, Field(description="otpauth:// URI or base32 secret")]
MoveTo = Annotated[str | None, Field(description="Group path to move into")]
Permanent = Annotated[bool, Field(description="Remove for good instead of recycling")]
Groups = Annotated[bool, Field(description="refs name groups, not entries")]

SourceFile = Annotated[str, Field(description="Absolute path of the file to attach")]
AttachmentName = Annotated[str | None, Field(description="Attachment name; default: the file name")]
Replace = Annotated[bool, Field(description="Replace an attachment of the same name")]
Destination = Annotated[str, Field(description="Absolute path of a file or folder")]
ChosenAttachment = Annotated[str | None, Field(description="Attachment name; optional if there is only one")]
Overwrite = Annotated[bool, Field(description="Replace an existing file")]

KeyAttachment = Annotated[str | None, Field(description="Attachment that holds the key; default: the only key")]
KeyAttribute = Annotated[str | None, Field(description="Attribute that holds the key instead")]
Lifetime = Annotated[int, Field(description="Seconds until the agent forgets the key")]
Confirm = Annotated[bool, Field(description="Ask the user at each use of the key")]

Output = Annotated[str, Field(description="Absolute path of the file to write")]
TemplateFile = Annotated[str | None, Field(description="Absolute path of the template")]
TemplateText = Annotated[str | None, Field(description="Template text, instead of template_path")]
Format = Annotated[Literal["raw", "shell", "dotenv"] | None, Field(
    description="shell: for source in sh, bash, zsh; dotenv: for dotenv libraries; raw: values as they are")]

Spec = Annotated[str, Field(description="Absolute path of the JSON spec")]
DryRun = Annotated[bool, Field(description="Only check the locators")]
Paths = Annotated[list[str], Field(description="Absolute paths of files or folders")]
Recursive = Annotated[bool, Field(description="Include subfolders")]
MinLength = Annotated[int, Field(description="Ignore shorter values")]
OnlyProblems = Annotated[bool, Field(description="Only unvaulted, partial and broken-ref files")]
