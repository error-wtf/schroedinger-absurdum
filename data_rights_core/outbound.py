"""Sending through your own mailbox: drafts on disk, and SMTP with an app password that is never saved."""

import email
import email.utils
import os
import re
import smtplib
import ssl
import time
from email.message import EmailMessage

from . import addresses, errors, storage


# You do not need to pay for an email service. A free mailbox sends these letters fine.
# These are the sending servers of the common free providers; the tool picks one from your address.
FREE_MAIL = {
    'gmail.com': 'smtp.gmail.com', 'googlemail.com': 'smtp.gmail.com',
    'outlook.com': 'smtp-mail.outlook.com', 'hotmail.com': 'smtp-mail.outlook.com', 'live.com': 'smtp-mail.outlook.com',
    'yahoo.com': 'smtp.mail.yahoo.com', 'icloud.com': 'smtp.mail.me.com', 'me.com': 'smtp.mail.me.com',
    'gmx.de': 'mail.gmx.net', 'gmx.net': 'mail.gmx.net', 'gmx.at': 'mail.gmx.net', 'gmx.ch': 'mail.gmx.net',
    'web.de': 'smtp.web.de',
    'posteo.de': 'posteo.de', 'posteo.net': 'posteo.de',
    'mailbox.org': 'smtp.mailbox.org',
    't-online.de': 'securesmtp.t-online.de',
    'freenet.de': 'mx.freenet.de',
    'mail.de': 'smtp.mail.de',
}
SMTP_HELP = ('Sending from here uses your own free mailbox. Create an "app password" in your email account\'s security settings '
             '(the provider needs two-step sign-in turned on first), then run "send" and paste it when asked. It is never saved. '
             'For a provider it does not know, "send" asks for the sending server too (FDB_SMTP_HOST skips that question; add FDB_SMTP_PORT=465 if the server only takes encrypted connections there). No app password? Use the send page instead; it needs nothing.')


_DETECTED_SMTP: dict[str, str] = {}


def _autodetect_smtp_host(domain: str) -> str:
    """Auto-detect SMTP submission host for custom domains via DNS MX or smtp./mail. probes."""
    if not domain:
        return ''
    if domain in _DETECTED_SMTP:
        return _DETECTED_SMTP[domain]
    import shutil
    import socket
    import subprocess

    candidates: list[str] = []
    mx_hosts: list[str] = []
    if shutil.which('dig'):
        try:
            mx_out = subprocess.check_output(
                ['dig', '+short', 'MX', domain], stderr=subprocess.DEVNULL, text=True, timeout=4
            )
            for line in mx_out.splitlines():
                parts = line.split()
                if len(parts) == 2:
                    mx_hosts.append(parts[1].rstrip('.').lower())
        except Exception:
            pass
    elif shutil.which('nslookup'):
        try:
            mx_out = subprocess.check_output(
                ['nslookup', '-type=MX', domain], stderr=subprocess.DEVNULL, text=True, timeout=4
            )
            for line in mx_out.splitlines():
                if 'mail exchanger' in line.lower():
                    mx_hosts.append(line.split('=')[-1].strip().rstrip('.').lower())
        except Exception:
            pass

    for mx_host in mx_hosts:
        if 'google.com' in mx_host or 'googlemail.com' in mx_host:
            candidates.append('smtp.gmail.com')
        elif 'outlook.com' in mx_host:
            candidates.append('smtp.office365.com')
        elif 'hostinger.com' in mx_host:
            candidates.append('smtp.hostinger.com')
        elif 'ionos.' in mx_host or 'kundenserver.de' in mx_host:
            candidates.append('smtp.ionos.de')
        elif 'strato.' in mx_host or 'rzone.de' in mx_host:
            candidates.append('smtp.strato.de')
        elif 'your-server.de' in mx_host:
            candidates.append('mail.your-server.de')
        elif 'ovh.net' in mx_host:
            candidates.append('ssl0.ovh.net')
        elif 'zoho.eu' in mx_host:
            candidates.append('smtp.zoho.eu')
        elif 'zoho.com' in mx_host:
            candidates.append('smtp.zoho.com')
        elif 'fastmail.com' in mx_host:
            candidates.append('smtp.fastmail.com')
        elif mx_host:
            candidates.append(mx_host)

    candidates.extend([f'smtp.{domain}', f'mail.{domain}'])
    for host in dict.fromkeys(candidates):
        for port in (587, 465):
            try:
                with socket.create_connection((host, port), timeout=2):
                    _DETECTED_SMTP[domain] = host
                    return host
            except OSError:
                continue
    return ''


def smtp_host(profile):
    domain = addresses.email_domain(profile['email'])
    return os.environ.get('FDB_SMTP_HOST') or FREE_MAIL.get(domain) or _autodetect_smtp_host(domain)


# Your own provider refusing to send more is not a dead broker address (issue 139). Posteo answers a new account's 51st
# email in an hour with "521 Spamschutz: Der Versand ist auf 50 E-Mails pro Stunde begrenzt" at the recipient, the same
# step at which a server says an address does not exist. A temporary refusal (4xx) or one that speaks of a limit stops the
# run with nothing marked; what went out before it is recorded, and the rest go on the next run.
LIMIT_WORDS = r'limit|begrenzt|quota|\brate\b|too many|exceed|try again later|temporar|throttl'


class SendingLimit(smtplib.SMTPResponseException):
    """The provider refused to send this email now; it says nothing about the broker's address."""


def sending_limit(answer):
    code, text = answer if isinstance(answer, tuple) and len(answer) == 2 else (0, b'')
    text = text.decode('utf-8', 'replace') if isinstance(text, bytes) else str(text)
    return 400 <= (code or 0) < 500 or bool(re.search(LIMIT_WORDS, text, re.I))


def limited(problem):
    """Whether an error from the mail server is the provider's sending limit."""
    if isinstance(problem, smtplib.SMTPRecipientsRefused):
        return bool(problem.recipients) and all(sending_limit(answer) for answer in problem.recipients.values())
    return isinstance(problem, smtplib.SMTPResponseException) and sending_limit((problem.smtp_code, problem.smtp_error))


def check_sign_in(profile):
    """Outlook.com, Hotmail and Live take only Microsoft's own sign-in (Modern Auth, OAuth2), never a password or an app
    password: https://support.microsoft.com/office/d088b986-291d-42b8-9564-9c414e2aa040 (issue 52). Say so before
    asking for a password the mailbox refuses whatever it is."""
    if smtp_host(profile) == FREE_MAIL['outlook.com']:
        raise errors.Oops('Outlook.com, Hotmail and Live mailboxes take only Microsoft\'s own sign-in, not a password or app password, '
                   'so this tool cannot send or read mail there. Use the send page instead; it needs nothing.')


def make_email(profile, to, subject, body, cte=None):
    message = EmailMessage()
    message['From'], message['To'], message['Subject'] = profile['email'], to, subject
    message.set_content(body, cte=cte)
    return message


def write_draft(profile, to, subject, body, ref, label):
    # A draft is written as plain text, with none of the quoted-printable "=" line breaks that some mail programs
    # misread, showing "eras=re" for "erasure" (issue 53). Mail the tool sends itself is still encoded for the wire.
    storage.outbox(ref + '-' + label + '.eml').write_bytes(bytes(make_email(profile, to, subject, body, '8bit')))
    return str(storage.outbox(ref + '-' + label + '.eml'))


def smtp_send(profile, items, password=None, sent=lambda item, bounced=False: None):
    """Send through your own mailbox. The password is read from the environment or asked for, and never saved.
    The connection is encrypted and the server's identity is checked before the password is given.
    `sent` is called after each email the server accepts, so a failure half way never causes a second copy,
    and with bounced=True for one whose address the server says does not exist; the rest still go."""
    if not smtp_host(profile):
        raise errors.Oops('This tool does not know the sending server for ' + (addresses.email_domain(profile['email']) or 'your address') + '. Your provider\'s help pages list it (search its name and "SMTP server"). '
                   'Type it when "send" asks, or set FDB_SMTP_HOST to it. No server or app password? Use the send page instead; it needs nothing.')
    check_sign_in(profile)
    raw_port = os.environ.get('FDB_SMTP_PORT') or '587'
    try:
        port = int(raw_port)
    except ValueError:
        raise errors.Oops('FDB_SMTP_PORT must be a port number between 1 and 65535.') from None
    if not 1 <= port <= 65535:
        raise errors.Oops('FDB_SMTP_PORT must be a port number between 1 and 65535.')
    host = smtp_host(profile)
    context, implicit = ssl.create_default_context(), port == 465 or os.environ.get('FDB_SMTP_SSL') == '1'  # 465 is encrypted from the first byte (SMTPS); 587 upgrades with STARTTLS
    def _connect():
        import base64
        srv = (smtplib.SMTP_SSL(host, port, local_hostname='localhost', timeout=60, context=context) if implicit
               else smtplib.SMTP(host, port, local_hostname='localhost', timeout=60))
        if not implicit:
            srv.starttls(context=context)
        user = os.environ.get('FDB_SMTP_USER') or profile['email']
        pw = password or os.environ.get('FDB_SMTP_PASS') or ''
        try:
            srv.login(user, pw)
        except UnicodeEncodeError:
            token = base64.b64encode(f'\0{user}\0{pw}'.encode('utf-8')).decode('ascii')
            code, resp = srv.docmd('AUTH', 'PLAIN ' + token)
            if code != 235:
                raise smtplib.SMTPAuthenticationError(code, resp)
        return srv

    server = _connect()
    try:
        for number, item in enumerate(items):
            if number:
                time.sleep(2)  # no need to look like the spammers we are writing to
                if number % 15 == 0:
                    try:
                        server.quit()
                    except Exception:
                        pass
                    server = _connect()
            message = make_email({**profile, 'email': item.get('sender') or profile['email']}, item['to'], item['subject'], item['body'])
            if message['From'] != profile['email']:
                message['Bcc'] = profile['email']  # sent from a per-broker address: your own copy, since SMTP mail is not filed in Sent
            # A mail app adds these to a draft; sent from here they are ours to add. Without them mail is spam or refused.
            # The Message-ID uses the sender's own domain, so the computer's name is never given.
            message['Date'], message['Message-ID'] = email.utils.formatdate(), email.utils.make_msgid(domain=message['From'].rsplit('@', 1)[-1])
            try:
                refused = server.send_message(message) or {}  # with a Bcc, a dead broker address no longer refuses the whole message
            except smtplib.SMTPServerDisconnected:
                try:
                    server.quit()
                except Exception:
                    pass
                server = _connect()
                refused = server.send_message(message) or {}
            except smtplib.SMTPRecipientsRefused as problem:
                refused = problem.recipients or {item['to']: None}
            except smtplib.SMTPResponseException as problem:
                err_bytes = problem.smtp_error if isinstance(problem.smtp_error, bytes) else str(problem.smtp_error).encode('utf-8', 'replace')
                if b'session' in err_bytes.lower():
                    try:
                        server.quit()
                    except Exception:
                        pass
                    server = _connect()
                    refused = server.send_message(message) or {}
                else:
                    raise
            if item['to'] in refused:
                if sending_limit(refused[item['to']]):
                    code, text = refused[item['to']]
                    raise SendingLimit(code, text)
                sent(item, bounced=True)
            else:
                sent(dict(item, message_id=message['Message-ID']))  # a true bounce carries this ID back; see inbound.believed_bounce
    finally:
        try:
            server.quit()
        except Exception:
            pass


def explain(problem):
    if isinstance(problem, smtplib.SMTPAuthenticationError):
        return 'Your email provider refused that password. It wants an app password, not your normal one. ' + SMTP_HELP
    if limited(problem):
        said = problem.smtp_error if isinstance(problem, smtplib.SMTPResponseException) else next(iter(problem.recipients.values()))[1]
        said = ' '.join((said.decode('utf-8', 'replace') if isinstance(said, bytes) else str(said)).split())[:300]
        return ('Your email provider stopped sending: it limits how many emails you may send, and said "' + said + '". That email did not go out, '
                'and nothing after it was tried. A new account is often held to a few dozen an hour and a few hundred a day for its first week. '
                'Wait an hour, or until tomorrow if it speaks of a day, before sending more.')
    return 'That did not work: ' + str(problem)
