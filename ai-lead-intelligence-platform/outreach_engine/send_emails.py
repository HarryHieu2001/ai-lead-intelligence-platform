import smtplib
import time
import os
import csv
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# Config 
CSV_FILE      = r"D:\Working\custom_email_html\testing.csv"      
HTML_FOLDER   = r"D:\Working\custom_email_html\html_email_test"     
EMAIL_SUBJECT = "Partnership Opportunity"
DELAY_BETWEEN_EMAILS = 5         
SMTP_SERVER   = "smtp.gmail.com"
SMTP_PORT     = 587


def load_csv(filepath: str) -> list[dict]:
    """Load email data from CSV file."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"CSV file not found: {filepath}")

    with open(filepath, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)  
        rows = []
        for row in reader:
            cleaned_row = {}
            for k, v in row.items():
                key = k.strip() if k else ""
                value = v.strip() if v else ""
                cleaned_row[key] = value
            rows.append(cleaned_row)
    print(f"Loaded {len(rows)} rows from {filepath}\n")

    if rows:
        print("Detected columns:")
        print(list(rows[0].keys()))
    return rows

    # Strip whitespace from all keys and values
    cleaned = [{k.strip(): v.strip() for k, v in row.items()} for row in rows]
    print(f"Loaded {len(cleaned)} rows from {filepath}\n")
    return cleaned


def load_html(filename: str) -> str | None:
    """Load HTML content from file."""
    path = os.path.join(HTML_FOLDER, filename)
    if not os.path.exists(path):
        print(f"HTML file not found: {path}")
        return None
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def send_email(sender_email: str, password: str, receiver_email: str, subject: str, html_content: str) -> bool:
    """Send a single HTML email. Returns True on success."""
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = sender_email
    msg["To"]      = receiver_email
    msg.attach(MIMEText(html_content, "html"))

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(sender_email, password)
            server.sendmail(sender_email, receiver_email, msg.as_string())
        return True
    except smtplib.SMTPAuthenticationError:
        print(f"Auth failed for {sender_email} and check App Password")
    except smtplib.SMTPRecipientsRefused:
        print(f"Recipient refused: {receiver_email}")
    except smtplib.SMTPException as e:
        print(f"SMTP error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")
    return False


def main():
    rows    = load_csv(CSV_FILE)
    total   = len(rows)
    success = 0
    failed  = []

    print(f"Starting email automation {total} emails to send\n")

    for i, row in enumerate(rows, 1):
        sender_email   = row.get("sender_email", "")
        password       = row.get("sender_password", "")
        receiver_name  = row.get("receiver_name", "")
        receiver_email = row.get("receive_email", "")
        html_file      = row.get("html_email", "")
        company_name   = row.get("company_name","")

        print(f"[{i:>2}/{total}] → {receiver_name} <{receiver_email}>  ({html_file})")

        if not all([sender_email, password, receiver_email, html_file]):
            print(f"Skipping missing required fields")
            failed.append((receiver_email or f"row {i}", "Missing fields"))
            continue

        html_content = load_html(html_file)
        if html_content is None:
            failed.append((receiver_email, "HTML file missing"))
            continue
        subject = f"Quarry-Direct Stone Supply from Vietnam for {company_name}"

        ok = send_email(sender_email, password, receiver_email, subject, html_content)
        if ok:
            print(f"Sent")
            success += 1
        else:
            failed.append((receiver_email, "Send failed"))

        if i < total:
            time.sleep(DELAY_BETWEEN_EMAILS)

    # Summary
    print(f"\n{'─'*50}")
    print(f"Done.  {success}/{total} emails sent successfully.")
    if failed:
        print(f"\nFailed ({len(failed)}):")
        for email, reason in failed:
            print(f"{email} and {reason}")


if __name__ == "__main__":
    main()
