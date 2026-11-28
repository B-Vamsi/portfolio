"""Set a private owner password without changing database or SMTP settings."""
from pathlib import Path
from getpass import getpass
from dotenv import set_key

path = Path(__file__).resolve().parent / '.env'
if not path.is_file():
    raise SystemExit('Restore your existing backend/.env first (database and SMTP settings).')
while True:
    password = getpass('New owner password (12+ characters): ')
    if len(password) < 12 or password != password.strip() or password.startswith('REPLACE_') or '\n' in password or '\r' in password:
        print('Use 12+ characters, no leading/trailing spaces, and no placeholder.')
        continue
    if password != getpass('Confirm password: '):
        print('Passwords do not match. Try again.')
        continue
    break
success, _, _ = set_key(str(path), 'ADMIN_PASSWORD', password, quote_mode='always')
if not success:
    raise SystemExit('Could not save password.')
print('Owner password saved. Restart Flask. If an ADMIN_PASSWORD environment variable is set in your terminal, remove it first.')
